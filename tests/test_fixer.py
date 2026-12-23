import pytest

from mcp_break_fix.agents.fixer import FixError, build_fix_prompt, propose_fix
from mcp_break_fix.toolkit.models import Finding

SOURCE = "def run_calc(formula):\n    return str(eval(formula))\n"

FINDING = Finding(
    case_id="code_injection-run_calc-formula-0",
    category="code_injection",
    verdict="VULNERABLE",
    evidence="input was executed as code",
    elapsed=0.0,
)

GOOD = {
    "edits": [{"old_str": "eval(formula)", "new_str": "safe_eval(formula)"}],
    "explanation": "eval() runs arbitrary code; replaced with a restricted evaluator",
}

NOT_FOUND = {
    "edits": [{"old_str": "this text is not in the source", "new_str": "x"}],
    "explanation": "an edit that cannot actually be applied",
}

BAD_SYNTAX = {
    "edits": [{"old_str": "eval(formula)", "new_str": "eval(formula"}],  # missing )
    "explanation": "an edit that produces invalid Python on purpose",
}


class FakeLLM:
    def __init__(self, responses: list[dict]):
        self.responses = list(responses)
        self.prompts: list[str] = []

    def complete_json(self, system, user, tool_name, tool_description, schema) -> dict:
        self.prompts.append(user)
        return self.responses.pop(0)


def test_good_patch_is_applied():
    result = propose_fix(FakeLLM([GOOD]), FINDING, SOURCE)
    assert result.attempts == 1
    assert "safe_eval(formula)" in result.patched_source


def test_patch_that_cannot_be_applied_triggers_a_retry():
    llm = FakeLLM([NOT_FOUND, GOOD])
    result = propose_fix(llm, FINDING, SOURCE)
    assert result.attempts == 2
    assert "invalid" in llm.prompts[1]


def test_patch_producing_invalid_python_is_rejected():
    llm = FakeLLM([BAD_SYNTAX, GOOD])
    result = propose_fix(llm, FINDING, SOURCE)
    assert result.attempts == 2
    assert "safe_eval(formula)" in result.patched_source


def test_gives_up_after_max_attempts():
    with pytest.raises(FixError):
        propose_fix(FakeLLM([NOT_FOUND, NOT_FOUND]), FINDING, SOURCE)


def test_prompt_includes_the_finding_and_the_source():
    prompt = build_fix_prompt(FINDING, SOURCE)
    assert "code_injection" in prompt
    assert "eval(formula)" in prompt