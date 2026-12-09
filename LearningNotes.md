# Pydantic for LLM output — gotchas and lessons (Dec 2026)

## Pydantic syntax
1. `name: TYPE = DEFAULT`. `role: str = Literal[...]` puts the Literal in the default slot, so the field accepts any string and nothing is checked.
2. Import `Literal` from `typing`. Pydantic doesn't export it, so the import fails.
3. No default, or `Field(...)`, means required. Putting `...` on every field makes all of them required.
4. `str | None` without `= None` means required but nullable: the key must be present. `= None` is what makes it optional.
5. Use `default_factory=list` for list defaults. Plain Python shares one list across calls; Pydantic copies mutable defaults so `= []` is safe there, but the factory is the safe habit everywhere, and it's the only way to compute a default when the object is created (e.g. `datetime.now`).
7. `@field_validator` needs `@classmethod`. `@model_validator(mode="after")` must `return self`.

## LLM-specific traps
8. Defaults only apply to MISSING keys. If the LLM sends an explicit `null`, the default doesn't kick in, so convert `None` to the default in a `mode="before"` validator.
9. `before` runs on raw input before the type check; `after` runs on already-typed values. An after-validator never runs if the type check fails, so input repairs must go in `before`.
10. By default, unknown keys are silently ignored. Example: the `work_right_quote` vs `work_rights_quote` typo threw the quote away with no error. Fix: `ConfigDict(extra="forbid")`.
11. A string of spaces passes `min_length=1`. Fix: `str_strip_whitespace=True`.
12. LLMs send `""` to mean "not found". Decide on purpose whether to reject it or convert it to `None`.
13. Use real types: a `str` closing date let "next Friday" through, while `datetime.date` rejects it.
14. Use `model_validate_json` when the input is a string and `model_validate` when it's a dict (e.g. tool-use input).
15. When parsing free text, strip the ```json code fences first.
16. Pydantic quietly converts types by default ("5" becomes 5). `strict=True` turns that off. Choose on purpose.

## Schema design
18. Single source of truth: generate the prompt's schema with `Model.model_json_schema()`, so the LLM and the validator always read the same definition.
19. Validators don't appear in the JSON Schema, so the LLM can't see them. Put the rules in field descriptions too: prevent the failure, then detect whatever gets through.
20. `description=` is the prompt for that field. Write it as instructions, with an example.
22. `default_factory` defaults don't appear in the generated schema.
23. Exact-quote check: pass the ad text through `context=` and verify the quote is a substring, which catches hallucinated quotes.

## Reliability
24. Write validator error messages for the LLM to read. They become the retry prompt.
25. A hard error needs a fallback for when the last retry fails (e.g. `not_stated` + `needs_review=True`), otherwise one bad ad crashes the pipeline.
26. Structured outputs / tool use enforce the shape; your validators enforce the rules. Validate anyway.
27. Log the validation failure rate (an eval metric), and turn every edge case into a test (the eval set).

## Meta
- When explaining a design choice: name the principle, say what breaks without it, then give a concrete example.



# Difference between job = JobValidator(**test_data) and job = JobValidator.model_validate(test_data, context={"ad_text": "text"})

## The constructor: JobValidator(**test_data)

The ** in front of test_data unpacks the dictionary into separate keyword arguments. If test_data is {"job_title": "ML Engineer", "organization": "Canva"}, Python turns the call into JobValidator(job_title="ML Engineer", organization="Canva"). The class then receives each value as a named argument.

## model_validate: JobValidator.model_validate(test_data, context={...})

This method takes the whole dictionary as one argument, with no unpacking. Because the data comes in as a single parameter, the method has room for separate options, and context is one of them. Pydantic keeps the context apart from the data and hands it to any validator that asks for it through info.context.

## Which one to use

Use model_validate in your project. LLM output reaches you as a dictionary, from tool use, or as a string, through model_validate_json. You'll need the context for the quote check every time. The constructor is fine when you build an object by hand in ordinary code and need no extra information, but that isn't your situation here.