"""tests/test_extract.py — unit tests for extract.py using fake LLM replies (no API calls)."""
import pytest

import extract as extract_module
from extract import ExtractionResult, LLMReply, extract, main
from prompts import TOOL_NAME

AD_TEXT = "We require full Australian work rights for this role."


@pytest.fixture
def valid_data():
    """Provide a valid JobValidator payload matching AD_TEXT."""
    return {
        "job_title": "Graduate Machine Learning Engineer",
        "organization": "Canva",
        "role_category": "ml_ai",
        "work_rights": "full_work_rights",
        "work_rights_quote": AD_TEXT,
    }


def make_reply(
    tool_input: dict | None = None,
    tool_use_id: str | None = None,
    stop_reason: str = "tool_use",
    input_tokens: int = 100,
    output_tokens: int = 50,
    raw_content: list | None = None,
) -> LLMReply:
    """Build a fake LLMReply for tests."""
    if raw_content is None:
        if tool_input is not None:
            raw_content = [
                {
                    "type": "tool_use",
                    "id": tool_use_id,
                    "name": TOOL_NAME,
                    "input": tool_input,
                }
            ]
        else:
            raw_content = []
    return LLMReply(
        tool_input=tool_input,
        tool_use_id=tool_use_id,
        stop_reason=stop_reason,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        raw_content=raw_content,
    )


def make_fake_llm(replies: list[LLMReply]):
    """Return a fake call_llm callable and a list capturing message snapshots per call."""
    calls: list[list[dict]] = []
    reply_iter = iter(replies)

    def fake_call(messages: list[dict]) -> LLMReply:
        calls.append(list(messages))
        return next(reply_iter)

    return fake_call, calls


def assert_roles_alternate(calls: list[list[dict]]) -> None:
    """Verify every request sent to the LLM starts with 'user' and strictly alternates roles."""
    for call_messages in calls:
        roles = [msg["role"] for msg in call_messages]
        expected = ["user" if i % 2 == 0 else "assistant" for i in range(len(roles))]
        assert roles == expected


def test_valid_first_time(valid_data):
    """Valid tool output on the first attempt returns status='ok' in 1 attempt."""
    fake_llm, calls = make_fake_llm([make_reply(valid_data, tool_use_id="toolu_1")])

    result = extract("ad01", AD_TEXT, call_llm=fake_llm)

    assert result.status == "ok"
    assert result.attempts == 1
    assert result.needs_review is False
    assert result.errors == []
    assert result.job is not None
    assert result.input_tokens == 100
    assert result.output_tokens == 50
    assert len(calls) == 1
    assert_roles_alternate(calls)


def test_invalid_then_valid(valid_data):
    """Validation error on attempt 1 retries with a tool_result and succeeds on attempt 2."""
    invalid_data = {**valid_data, "closing_date": "next Friday"}
    fake_llm, calls = make_fake_llm(
        [
            make_reply(invalid_data, tool_use_id="toolu_1"),
            make_reply(valid_data, tool_use_id="toolu_2"),
        ]
    )

    result = extract("ad02", AD_TEXT, call_llm=fake_llm)

    assert result.status == "ok"
    assert result.attempts == 2
    assert result.needs_review is False
    assert len(result.errors) == 1
    assert result.job is not None
    assert result.input_tokens == 200
    assert result.output_tokens == 100
    assert len(calls) == 2
    assert_roles_alternate(calls)
    retry_block = calls[1][-1]["content"][0]
    assert retry_block["type"] == "tool_result"
    assert retry_block["tool_use_id"] == "toolu_1"
    assert retry_block["is_error"] is True


def test_cut_off_on_first_try(valid_data):
    """Output truncated at max_tokens on the first try fails immediately without retrying."""
    fake_llm, calls = make_fake_llm(
        [make_reply(valid_data, tool_use_id="toolu_1", stop_reason="max_tokens")]
    )

    result = extract("ad03", AD_TEXT, call_llm=fake_llm)

    assert result.status == "failed"
    assert result.attempts == 1
    assert result.job is None
    assert result.needs_review is True
    assert len(result.errors) == 1
    assert "MAX_TOKENS" in result.errors[0]
    assert result.input_tokens == 100
    assert result.output_tokens == 50
    assert len(calls) == 1
    assert_roles_alternate(calls)


def test_invalid_then_cut_off(valid_data):
    """Invalid attempt 1 followed by max_tokens truncation on attempt 2 fails in 2 attempts."""
    invalid_data = {**valid_data, "closing_date": "next Friday"}
    fake_llm, calls = make_fake_llm(
        [
            make_reply(invalid_data, tool_use_id="toolu_1"),
            make_reply(None, tool_use_id=None, stop_reason="max_tokens", raw_content=[]),
        ]
    )

    result = extract("ad04", AD_TEXT, call_llm=fake_llm)

    assert result.status == "failed"
    assert result.attempts == 2
    assert result.job is None
    assert result.needs_review is True
    assert len(result.errors) == 3
    assert "MAX_TOKENS" in result.errors[1]
    assert result.input_tokens == 200
    assert result.output_tokens == 100
    assert len(calls) == 2
    assert_roles_alternate(calls)


def test_no_tool_called_then_valid(valid_data):
    """Missing tool_use on attempt 1 sends a plain-text reminder and succeeds on attempt 2."""
    fake_llm, calls = make_fake_llm(
        [
            make_reply(
                None,
                tool_use_id=None,
                stop_reason="end_turn",
                raw_content=[{"type": "text", "text": "Here are the extracted details."}],
            ),
            make_reply(valid_data, tool_use_id="toolu_2"),
        ]
    )

    result = extract("ad05", AD_TEXT, call_llm=fake_llm)

    assert result.status == "ok"
    assert result.attempts == 2
    assert result.needs_review is False
    assert len(result.errors) == 1
    assert "no tool call" in result.errors[0]
    assert result.job is not None
    assert result.input_tokens == 200
    assert result.output_tokens == 100
    assert len(calls) == 2
    assert_roles_alternate(calls)
    assert isinstance(calls[1][-1]["content"], str)


def test_no_tool_called_empty_content_then_valid(valid_data):
    """Empty reply with no tool call skips the assistant turn and retries with a reminder."""
    fake_llm, calls = make_fake_llm(
        [
            make_reply(None, tool_use_id=None, stop_reason="end_turn", raw_content=[]),
            make_reply(valid_data, tool_use_id="toolu_2"),
        ]
    )

    result = extract("ad05b", AD_TEXT, call_llm=fake_llm)

    assert result.status == "ok"
    assert result.attempts == 2
    assert result.needs_review is False
    assert len(result.errors) == 1
    assert "no tool call" in result.errors[0]
    assert result.job is not None
    assert result.input_tokens == 200
    assert result.output_tokens == 100
    assert len(calls) == 2
    assert [msg["role"] for msg in calls[0]] == ["user"]
    # The API merges consecutive user turns into one and rejects empty assistant turns.
    assert [msg["role"] for msg in calls[1]] == ["user", "user"]
    assert isinstance(calls[1][-1]["content"], str)


def test_bad_work_rights_quote_three_times_falls_back(valid_data):
    """Three hallucinated work_rights quotes trigger the safe-state fallback."""
    bad_quote = {**valid_data, "work_rights_quote": "This quote does not appear in the ad."}
    fake_llm, calls = make_fake_llm(
        [
            make_reply(dict(bad_quote), tool_use_id="toolu_1"),
            make_reply(dict(bad_quote), tool_use_id="toolu_2"),
            make_reply(dict(bad_quote), tool_use_id="toolu_3"),
        ]
    )

    result = extract("ad06", AD_TEXT, call_llm=fake_llm)

    assert result.status == "fallback"
    assert result.attempts == 3
    assert result.needs_review is True
    assert result.job is not None
    assert result.job.work_rights == "not_stated"
    assert result.job.work_rights_quote is None
    assert len(result.errors) == 4
    assert result.errors[-1] == "fallback: work_rights reset to not_stated"
    assert result.input_tokens == 300
    assert result.output_tokens == 150
    assert len(calls) == 3
    assert_roles_alternate(calls)


def test_bad_other_field_three_times_fails(valid_data):
    """Three failures on a non-work-rights field fail even after the safe-state fallback."""
    bad_date = {**valid_data, "closing_date": "next Friday"}
    fake_llm, calls = make_fake_llm(
        [
            make_reply(dict(bad_date), tool_use_id="toolu_1"),
            make_reply(dict(bad_date), tool_use_id="toolu_2"),
            make_reply(dict(bad_date), tool_use_id="toolu_3"),
        ]
    )

    result = extract("ad07", AD_TEXT, call_llm=fake_llm)

    assert result.status == "failed"
    assert result.attempts == 3
    assert result.needs_review is True
    assert result.job is None
    assert len(result.errors) == 4
    assert result.input_tokens == 300
    assert result.output_tokens == 150
    assert len(calls) == 3
    assert_roles_alternate(calls)


def test_main_wrong_arg_count_prints_usage_and_returns_2(capsys):
    """main() prints usage and returns 2 when not given exactly one argument."""
    code = main([])
    out = capsys.readouterr().out

    assert code == 2
    assert "Usage:" in out


def test_main_ok_prints_summary_and_saved_path(tmp_path, monkeypatch, capsys):
    """main() reads the ad, prints a short summary and saved path, and returns 0 on ok."""
    ad_file = tmp_path / "ad99.txt"
    ad_file.write_text(AD_TEXT, encoding="utf-8")
    saved_file = tmp_path / "out" / "ad99.json"

    fake_result = ExtractionResult(
        ad_id="ad99",
        status="ok",
        job=None,
        needs_review=False,
        errors=[],
        attempts=1,
        input_tokens=120,
        output_tokens=45,
    )

    monkeypatch.setattr(extract_module, "extract", lambda ad_id, ad_text: fake_result)
    monkeypatch.setattr(extract_module, "save_result", lambda result: saved_file)

    code = main([str(ad_file)])
    out = capsys.readouterr().out

    assert code == 0
    assert "status=ok" in out
    assert "attempts=1" in out
    assert "120" in out and "45" in out
    assert str(saved_file) in out
    assert "Errors:" not in out


def test_main_non_ok_prints_errors_and_returns_1(tmp_path, monkeypatch, capsys):
    """main() prints errors and returns 1 when status is not 'ok'."""
    ad_file = tmp_path / "ad98.txt"
    ad_file.write_text(AD_TEXT, encoding="utf-8")
    saved_file = tmp_path / "out" / "ad98.json"

    fake_result = ExtractionResult(
        ad_id="ad98",
        status="failed",
        job=None,
        needs_review=True,
        errors=["bad output"],
        attempts=2,
        input_tokens=200,
        output_tokens=80,
    )

    monkeypatch.setattr(extract_module, "extract", lambda ad_id, ad_text: fake_result)
    monkeypatch.setattr(extract_module, "save_result", lambda result: saved_file)

    code = main([str(ad_file)])
    out = capsys.readouterr().out

    assert code == 1
    assert "status=failed" in out
    assert "attempts=2" in out
    assert "Errors:" in out
    assert "bad output" in out
    assert str(saved_file) in out
