"""LLM-assisted recovery fails with an actionable error when claude is absent."""

import pytest

from arcade_agent.algorithms import llm


def test_missing_claude_cli_raises_actionable_error(monkeypatch):
    monkeypatch.setattr(llm, "MOCK_MODE", False)
    monkeypatch.setattr(llm.shutil, "which", lambda _name: None)
    with pytest.raises(llm.LLMUnavailableError, match="ARCADE_MOCK=1"):
        llm.ask_claude("hi")


def test_recover_arc_without_claude(monkeypatch, sample_graph):
    from arcade_agent.tools.recover import recover

    monkeypatch.setattr(llm, "MOCK_MODE", False)
    monkeypatch.setattr(llm.shutil, "which", lambda _name: None)
    with pytest.raises(llm.LLMUnavailableError):
        recover(sample_graph, algorithm="arc")


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes", "Yes"])
def test_is_llm_disabled_truthy(monkeypatch, value):
    monkeypatch.setenv("ARCADE_NO_LLM", value)
    assert llm.is_llm_disabled() is True


@pytest.mark.parametrize("value", ["", "0", "false", "no"])
def test_is_llm_disabled_falsy(monkeypatch, value):
    monkeypatch.setenv("ARCADE_NO_LLM", value)
    assert llm.is_llm_disabled() is False


def test_arcade_no_llm_blocks_calls_without_subprocess(monkeypatch):
    monkeypatch.setenv("ARCADE_NO_LLM", "1")
    monkeypatch.setattr(llm, "MOCK_MODE", False)

    def _fail_subprocess(*_args, **_kwargs):
        raise AssertionError("subprocess.run must not be called when ARCADE_NO_LLM is set")

    monkeypatch.setattr(llm.subprocess, "run", _fail_subprocess)

    with pytest.raises(llm.LLMUnavailableError, match="ARCADE_NO_LLM"):
        llm.ask_claude("hi")
    with pytest.raises(llm.LLMUnavailableError, match="ARCADE_NO_LLM"):
        llm.ask_claude_json("hi")
