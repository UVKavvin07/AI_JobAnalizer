"""prompts.py — the fixed parts of every request to the LLM.

Rules for this file:
- Only DEFINITIONS: constants and small helper functions.
- No API calls and no client here. Code at the top level runs on every import,
  so `from prompts import JOB_TOOL` must never trigger a (paid) request.
- Field-level rules live in schema.py (Field descriptions), not here.
  This file holds only the rules that apply to the whole task.
"""
from schema import JobValidator
import json

# ---------------------------------------------------------------------------
# 1. Tool name
# ---------------------------------------------------------------------------
# TODO: one string constant, e.g. "record_job".
# Why a constant: it is used in TWO places (JOB_TOOL["name"] and tool_choice in extract.py).
#   If they ever differ, the API rejects the request.
TOOL_NAME = "Job_Extractor"


# ---------------------------------------------------------------------------
# 2. Tool definition
# ---------------------------------------------------------------------------
# TODO: a dict with exactly three keys:
#   "name"          → TOOL_NAME
#   "description"   → one sentence: what calling this tool means
#                     (record the structured details of ONE job ad)
#   "input_schema"  → generated from JobValidator (single source of truth)
# Who reads it: the MODEL. It sees every field name, type, allowed value and description.
JOB_TOOL = {
    "name": TOOL_NAME,
    "description": "Record the structured details extracted from one job ad.",
    "input_schema": JobValidator.model_json_schema(),
}




# ---------------------------------------------------------------------------
# 3. System prompt
# ---------------------------------------------------------------------------
# TODO: a multi-line string with the task-wide rules only:
#   - what the model's job is (extract structured info from job ads)
#   - use only what the ad states; no guessing, no outside knowledge about the company
#   - job-board text (headers, status lines) is part of the ad
#   - not stated → null or the field's default
#   - quoted text is copied word for word
#   - always respond by calling the tool (name it via TOOL_NAME)
# Do NOT repeat field definitions from schema.py here.
SYSTEM_PROMPT = f"""Your job is to extract information from the job postings and provide it in a structured format defined in the schema.
                Do not make any assumptions. Strictly use only the information contained in the ads. Do not use any outside knowledge.
                Use null or not stated/field defaults for unknown values. For quoted text fields, copy the exact words from the text. Do not change or invent or paraphrase anything.
                Job-board text (headers, status lines) is part of the ad
                Always respond by calling the {TOOL_NAME}"""



# ---------------------------------------------------------------------------
# 4. User message builder
# ---------------------------------------------------------------------------
def build_user_message(ad_text: str) -> str:
    """Wrap the raw ad text so the model knows exactly where the ad starts and ends.

    TODO:
    - put ad_text between <ad> and </ad> tags, each tag on its own line
    - do NOT clean or change ad_text (the quote check compares against the original)
    """
    return "<ad>\n" + ad_text + "\n</ad>"


# ---------------------------------------------------------------------------
# Optional: inspect what the model will see (runs only with `python prompts.py`)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # TODO: pretty-print JOB_TOOL (json.dumps with indent) and SYSTEM_PROMPT,
    #       then read them as if you were the model.
    print(json.dumps(JOB_TOOL, indent=2, ensure_ascii=False))
    print(SYSTEM_PROMPT)




