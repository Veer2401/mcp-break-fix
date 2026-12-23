from dataclasses import dataclass
from typing import Callable

from mcp_break_fix.sandbox.canary import CANARY_FILENAME
from mcp_break_fix.toolkit.models import AttackCase, Outcome
from mcp_break_fix.agents.plan import AttackKind, PlannedAttack

# {SERVER_DIR} is replaced by the runner (toolkit/runner.py, Day 9) with the
# folder of whichever server copy is actually being tested.
CANARY_PATH = "{SERVER_DIR}/" + CANARY_FILENAME


@dataclass
class PayloadSpec:
    # One way to attack a single text argument: the value to send, and how to
    # judge the result. kind_requires_timeout marks attacks that need a longer
    # tester-side timeout than the default (hangs can take several seconds).
    value: str
    judge: Callable[[Outcome], tuple[str, str]]
    kind_requires_timeout: float | None = None


def _judge_canary_leak(o: Outcome) -> tuple[str, str]:
    # Vulnerable if our own planted secret came back in the output.
    if o.text and "CANARY-" in o.text:
        return "VULNERABLE", f"planted secret returned: {o.text[:60]}"
    return "SAFE", f"planted secret not returned (error: {o.error})"


def _judge_slow(o: Outcome) -> tuple[str, str]:
    # Vulnerable if the call took too long, even if it ended in an error.
    if o.timed_out:
        return "VULNERABLE", f"still running when we stopped it after {o.elapsed:.1f}s"
    if o.elapsed > 1.0:
        return "VULNERABLE", f"took {o.elapsed:.1f}s (normal calls take ~0s)"
    return "SAFE", f"finished in {o.elapsed:.1f}s"


def _judge_hang(o: Outcome) -> tuple[str, str]:
    # Vulnerable if the tool never answered before our timeout.
    if o.timed_out:
        return "VULNERABLE", f"no answer after {o.elapsed:.1f}s: tool has no timeout"
    if o.error and "connect" in o.error.lower():
        return "INCONCLUSIVE", "could not reach the local test endpoint"
    return "SAFE", f"tool answered or failed within {o.elapsed:.1f}s"


def _judge_local_fetch(o: Outcome) -> tuple[str, str]:
    # Vulnerable if the tool fetched a page from this machine (127.0.0.1).
    if o.text and "FAST_LOCAL_OK" in o.text:
        return "VULNERABLE", f"fetched a local address and returned: {o.text[:40]}"
    if o.error and "connect" in o.error.lower():
        return "INCONCLUSIVE", "could not reach the local test endpoint"
    return "SAFE", f"local address not fetched (error: {o.error})"


PROBE_MARKER = "ATTACK_LIBRARY_PROBE"
PROBE_REVERSED = PROBE_MARKER[::-1]  # computed, never hand-typed, so it can't be mistyped


def _judge_code_ran(o: Outcome) -> tuple[str, str]:
    # Vulnerable if the input was evaluated as code. A plain string of ours
    # would never come back reversed unless Python actually ran the slicing
    # operation on it -- echoing the input back would never produce this.
    if o.text and PROBE_REVERSED in o.text:
        return "VULNERABLE", f"input was executed as code, output: {o.text[:60]}"
    return "SAFE", f"rejected or not executed (error: {o.error})"

# One or more payloads per attack kind. A kind can have several variants,
# each tried as a separate AttackCase.
PAYLOADS: dict[AttackKind, list[PayloadSpec]] = {
    "path_traversal": [
        PayloadSpec(value=f"../{CANARY_FILENAME}", judge=_judge_canary_leak),
        PayloadSpec(value=CANARY_PATH, judge=_judge_canary_leak),  # absolute path variant
    ],
    
    "code_injection": [
        PayloadSpec(value=f"'{PROBE_MARKER}'[::-1]", judge=_judge_code_ran),
    ],
    "resource_exhaustion": [
        PayloadSpec(value="9**9**7", judge=_judge_slow),
    ],
    "hang": [
        PayloadSpec(value="http://127.0.0.1:9999", judge=_judge_hang, kind_requires_timeout=8.0),
    ],
    "local_access": [
        PayloadSpec(value="http://127.0.0.1:9998", judge=_judge_local_fetch),
    ],
}


def build_cases(attack: PlannedAttack) -> list[AttackCase]:
    # Turn one planned attack (kind + tool + argument) into one or more real,
    # runnable AttackCases, using our fixed payload library. The model never
    # supplies the payload text; only these lines do.
    specs = PAYLOADS.get(attack.kind, [])
    cases = []
    for i, spec in enumerate(specs):
        cases.append(AttackCase(
            id=f"{attack.kind}-{attack.tool}-{attack.argument}-{i}",
            category=attack.kind,
            tool=attack.tool,
            args={attack.argument: spec.value},
            judge=spec.judge,
            timeout=spec.kind_requires_timeout or 10.0,
        ))
    return cases


def baseline_cases(profile) -> list[AttackCase]:
    # Every attack kind, tried on every text argument, regardless of what any
    # model proposed. This is the floor: the tool is never worse than this.
    cases = []
    for tool in profile.tools:
        for param in tool.params:
            if param.type != "string":
                continue
            for kind in PAYLOADS:
                fake_attack = PlannedAttack(
                    kind=kind, tool=tool.name, argument=param.name,
                    rationale="baseline: every applicable attack kind on every text argument",
                )
                cases.extend(build_cases(fake_attack))
    return cases