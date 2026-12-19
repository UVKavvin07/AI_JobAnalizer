messages = [{"role": "user", "content": build_user_message(ad_text)}]
errors: list[str] = []
input_tokens = 0
output_tokens = 0
last_input: dict | None = None

for attempt in range(1, max_retries + 2):
    reply = call_llm(messages)
    input_tokens += reply.input_tokens
    output_tokens += reply.output_tokens

    if reply.stop_reason == "max_tokens":
        errors.append("response stopped with stop_reason='max_tokens'")
    elif reply.tool_input is None:
        errors.append("response did not contain a tool_use block")
    else:
        last_input = reply.tool_input
        try:
            job = validate(reply.tool_input, ad_text)
            return ExtractionResult(
                ad_id=ad_id,
                status="ok",
                job=job,
                needs_review=False,
                errors=[],
                attempts=attempt,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
        except ValidationError as error:
            errors.append(str(error))

    if attempt <= max_retries and reply.tool_use_id is not None:
        messages.extend(build_retry_messages(reply, errors[-1]))

return fallback(
    ad_id,
    last_input,
    ad_text,
    errors,
    max_retries + 1,
    input_tokens,
    output_tokens,
)