"""extract.py — turn one job ad into a validated JobValidator, or a flagged fallback.

Flow for one ad:
    build messages → call LLM → validate (with ad text as context)
        ├─ valid → status "ok"
        └─ invalid → send the error back as a tool_result → retry
    after the last retry → safe-state fallback → re-validate
        ├─ valid → status "fallback", needs_review=True
        └─ invalid → status "failed", job=None

Usage:
    python extract.py data/ads/ad01.txt
"""
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Literal

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

from prompts import JOB_TOOL, SYSTEM_PROMPT, TOOL_NAME, build_user_message
from schema import JobValidator


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
MODEL = "claude-haiku-5-5"
MAX_TOKENS = 1024       # a full tool call is ~400 output tokens; hitting this limit means something is wrong
# temperature is not set: it was removed in API version 2026-10-21, so outputs are not deterministic
MAX_RETRIES = 2         # CONTENT retries: re-ask the model after a validation failure (each one is a paid call)
API_MAX_RETRIES = 3     # TRANSPORT retries: the SDK resends the same request on 429/5xx/timeouts, with backoff
OUTPUT_DIR = "outputs"

# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------
load_dotenv()
client = anthropic.Anthropic(max_retries=API_MAX_RETRIES)


# ---------------------------------------------------------------------------
# What one LLM call returns (a small object, so tests can fake it easily)
# ---------------------------------------------------------------------------
@dataclass
class LLMReply:
    # TODO: fields
    tool_input:    dict | None   # — the extracted data (None if no tool_use block)
    tool_use_id:   str | None    # — needed to send a tool_result on retry
    stop_reason:   str           # — watch for "max_tokens"
    input_tokens:  int
    output_tokens: int
    raw_content:   list[Any]     # — response.content, appended to messages on retry

# ---------------------------------------------------------------------------
# The result for one ad (what gets printed and saved)
# ---------------------------------------------------------------------------
class ExtractionResult(BaseModel):
    # TODO: fields
    #   ad_id:          str
    #   status:         "ok" | "fallback" | "failed"
    #   job:            JobValidator | None
    #   needs_review:   bool (default False)
    #   errors:         list[str] (default empty — use default_factory)
    #   attempts:       int
    #   input_tokens:   int (total across all attempts)
    #   output_tokens:  int (total across all attempts)
    ad_id: str
    status: Literal["ok", "fallback", "failed"]
    job: JobValidator | None
    needs_review: bool = False
    errors: list[str] = Field(default_factory=list)
    attempts: int
    input_tokens: int
    output_tokens: int


# ---------------------------------------------------------------------------
# 1. One API call
# ---------------------------------------------------------------------------
def call_claude(messages: list[dict]) -> LLMReply:
    """Send the conversation so far; return the parts of the response we need.

    TODO:
    - client.messages.create(...) with model, max_tokens, temperature,
      system=SYSTEM_PROMPT, tools=[JOB_TOOL],
      tool_choice forcing TOOL_NAME, messages=messages
    - find the block with type "tool_use" in response.content (may be missing)
    - build and return an LLMReply (tokens come from response.usage)
    """
    response = client.messages.create(
        model = MODEL,
        max_tokens= MAX_TOKENS,
        tools=[JOB_TOOL],
        system=SYSTEM_PROMPT,
        messages=messages,
        tool_choice={"type":"tool", "name": TOOL_NAME},
    )
    tool_input = None
    tool_use_id = None
    raw_content = list(response.content)

    for block in response.content:
        if getattr(block, "type", None) == "tool_use":
            tool_input = getattr(block, "input", None)
            tool_use_id = getattr(block, "id", None)
            break

    return LLMReply(
        tool_input=tool_input,
        tool_use_id=tool_use_id,
        stop_reason=response.stop_reason,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        raw_content=raw_content,
    )


# ---------------------------------------------------------------------------
# 2. Validation
# ---------------------------------------------------------------------------
def validate(tool_input: dict, ad_text: str) -> JobValidator:
    """Validate the model's output against the schema.

    TODO:
    - JobValidator.model_validate(...) — tool input is a DICT, not a JSON string
    - pass the ad text as context (otherwise the quote check silently does nothing)
    - let ValidationError propagate; the caller decides what to do
    """
    return JobValidator.model_validate(tool_input, context={"ad_text":ad_text})
   


# ---------------------------------------------------------------------------
# 3. Retry message
# ---------------------------------------------------------------------------
def build_retry_messages(reply: LLMReply, error_text: str) -> list[dict]:
    """The two messages to append after a failed attempt.

    TODO: return a list of two dicts:
    1. role "assistant", content = reply.raw_content (the model's own failed call)
    2. role "user", content = a list with ONE tool_result block:
         type "tool_result", tool_use_id = reply.tool_use_id,
         content = the error text + an instruction to call TOOL_NAME again,
         is_error = True
    API rule: after a tool_use, the next user message MUST contain the matching tool_result.
    """
    retry_content = (
        f"{error_text}\n\n"
        f"Please correct the error and call the {TOOL_NAME} tool again."
    )
    return [{"role":"assistant", "content": reply.raw_content},{"role": "user", "content": [{"type": "tool_result", "tool_use_id": reply.tool_use_id, "content": retry_content, "is_error":True}]}]


def build_no_tool_retry_messages(reply: LLMReply) -> list[dict]:
    """The messages to append when the model answered without calling the tool.

    There is no tool_use, so there is no tool_use_id and a tool_result is not allowed.
    Instead: the model's own reply as an assistant turn, then a plain-text reminder.
    If the reply was empty, an empty assistant turn would be rejected by the API,
    so only the reminder is sent.
    """
    reminder = {
        "role": "user",
        "content": f"You did not call the tool. Respond only by calling the {TOOL_NAME} tool.",
    }
    if not reply.raw_content:
        return [reminder]
    return [{"role": "assistant", "content": reply.raw_content}, reminder]


# ---------------------------------------------------------------------------
# 4. Safe-state fallback
# ---------------------------------------------------------------------------
def fallback(ad_id: str, last_input: dict | None, ad_text: str, errors: list[str],
             attempts: int, input_tokens: int, output_tokens: int) -> ExtractionResult:
    """Called after every retry has failed.

    TODO:
    - if there is no last_input at all → status "failed"
    - otherwise copy last_input and set the safe values:
        work_rights → "not_stated", work_rights_quote → None
    - validate the patched copy AGAIN (the original failure may be in another field)
        - passes → status "fallback", needs_review=True
        - fails  → status "failed", job=None, needs_review=True, add this error too
    - always carry over errors, attempts and token totals
    """
    if last_input is None:
        return ExtractionResult(
            ad_id=ad_id,
            status="failed",
            job=None,
            needs_review=True,
            errors=errors,
            attempts=attempts,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    patched_input = dict(last_input)
    patched_input["work_rights"] = "not_stated"
    patched_input["work_rights_quote"] = None

    try:
        job = validate(patched_input, ad_text)
    except ValidationError as error:
        fallback_errors = list(errors)
        fallback_errors.append(str(error))
        return ExtractionResult(
            ad_id=ad_id,
            status="failed",
            job=None,
            needs_review=True,
            errors=fallback_errors,
            attempts=attempts,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    return ExtractionResult(
        ad_id=ad_id,
        status="fallback",
        job=job,
        needs_review=True,
        errors=errors,
        attempts=attempts,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


# ---------------------------------------------------------------------------
# 5. The main function: one ad in, one result out
# ---------------------------------------------------------------------------
def extract(ad_id: str, ad_text: str,
            call_llm: Callable[[list[dict]], LLMReply] = call_claude,
            max_retries: int = MAX_RETRIES) -> ExtractionResult:
    """Extract one ad. `call_llm` can be replaced by a fake in tests (no API cost).

    TODO, in order:
    1. messages = [one user message built with build_user_message(ad_text)]
    2. set up: errors list, token counters, last_input
    3. loop for 1 + max_retries attempts:
       a. reply = call_llm(messages); add its tokens to the totals
       b. if stop_reason is "max_tokens" or there is no tool_input:
            record an error, and decide how to continue (a retry message needs a tool_use_id)
       c. remember reply.tool_input as last_input
       d. try validate(...)
            success → return ExtractionResult(status="ok", ...)
            ValidationError → record str(error); extend messages with build_retry_messages(...)
    4. after the loop → return fallback(...)
    """
    messages = [{"role":"user", "content": build_user_message(ad_text)}]
    errors = []
    input_tokens = 0
    op_tokens = 0
    last_input = None

    attempts_made = 0

    for attempt in range(1 + max_retries):
        attempts_made = attempt + 1
        reply = call_llm(messages)
        input_tokens = input_tokens + reply.input_tokens
        op_tokens = op_tokens + reply.output_tokens

        # Case A: output cut off. Fail fast instead of retrying:
        # - the output length comes from the ad, so a retry would most likely be cut off again,
        #   and each retry is a full paid call (~5k input tokens);
        # - normal outputs are ~400 tokens, so reaching MAX_TOKENS is unusual and should be
        #   surfaced for a human to look at, not retried quietly;
        # - the truncated tool input is never trusted: we break before it becomes last_input.
        if reply.stop_reason == "max_tokens":
            errors.append(
                f"attempt {attempts_made}: output truncated at MAX_TOKENS={MAX_TOKENS}; "
                "not retried (raise MAX_TOKENS or check the ad)"
            )
            break

        # Case B: answered without calling the tool (rare with a forced tool_choice).
        # No tool_use_id, so remind the model in plain text instead of a tool_result.
        if reply.tool_input is None:
            errors.append(f"attempt {attempts_made}: no tool call (stop_reason={reply.stop_reason})")
            if attempt < max_retries:
                messages.extend(build_no_tool_retry_messages(reply))
            continue

        last_input = reply.tool_input
        try:
            job = validate(reply.tool_input, ad_text)
            return ExtractionResult(
                ad_id=ad_id,
                status="ok",
                job=job,
                needs_review=False,
                errors=errors,
                attempts=attempt + 1,
                input_tokens=input_tokens,
                output_tokens=op_tokens,
            )
        except ValidationError as error:
            errors.append(str(error))
            if attempt < max_retries and reply.tool_use_id is not None:
                messages.extend(build_retry_messages(reply, str(error)))    
    return fallback(
        ad_id=ad_id,
        last_input=last_input,
        ad_text=ad_text,
        errors=errors,
        attempts=attempts_made,  # the real count: the loop can stop early on max_tokens
        input_tokens=input_tokens,
        output_tokens=op_tokens,
    )

# ---------------------------------------------------------------------------
# 6. Saving
# ---------------------------------------------------------------------------
def save_result(result: ExtractionResult, output_dir: Path = OUTPUT_DIR) -> Path:
    """Write the result to outputs/<ad_id>.json and return the path.

    TODO:
    - create the folder if needed
    - write result.model_dump_json(indent=2) with utf-8 encoding
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_path = output_path / f"{result.ad_id}.json"
    file_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return file_path


# ---------------------------------------------------------------------------
# 7. Command line
# ---------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    """python extract.py data/ads/ad01.txt

    TODO:
    - check exactly one argument was given; print usage and return 2 if not
    - read the ad file (utf-8); ad_id = the file name without extension
    - result = extract(ad_id, ad_text)
    - print a short summary: status, attempts, tokens, errors (if any)
    - save_result(result) and print where it was saved
    - return 0 if status is "ok", 1 otherwise
    """
    if len(argv) == 1:
        with open(argv[0], "r", encoding = "utf-8") as f:
            ad_text = f.read()
            ad_id = Path(argv[0]).stem
            result = extract(ad_id,ad_text)
            save_result(result)
            print(result)
            if result.status == "ok":
                return 0
            else:
                return 1
    else:
        return 2
    

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
