# filepath: backend/app/graph/nodes/debater.py
"""
PlaceMate — Debater Node (Phase 6: DebaterService)
===================================================

WHY THIS FILE EXISTS:
    The Debater is the "adversarial" agent — it challenges the
    candidate's solution after code execution.  It delegates challenge
    generation to ``DebaterService`` (deterministic mock fallback today,
    or LLM when configured).

DETERMINISTIC VS GENERATED
──────────────────────────
Control-flow state remains 100% deterministic in code:
    • ``optimization_probe_done = True`` whenever ``status == "passed"`` (D3)
    • ``follow_up_count`` increment
    • ``current_question_type = QuestionType.FOLLOW_UP.value``
    • ``is_follow_up_pass_through = True``
    • ``llm_calls`` increment

DATA FLOW:
    Reads:  execution_result, code_submission, code_language, follow_up_count,
            candidate_answer, target_company, target_role, current_problem_id,
            interview_mode, difficulty, llm_calls
    Writes: complexity_analysis, follow_up_count, current_question,
            current_question_type, is_follow_up_pass_through,
            optimization_probe_done (if passed), llm_calls, messages
"""

from __future__ import annotations

from langchain_core.messages import AIMessage

from app.core.enums import Difficulty, InterviewMode, QuestionType
from app.services.debater_service import (
    DebaterRequest,
    FallbackChallenge,
    get_debater_service,
)


def _build_fallback_challenge(execution_result: dict | None) -> FallbackChallenge:
    """Deterministic Phase-1 challenge + complexity analysis."""
    status = execution_result.get("status") if execution_result else None
    error = (execution_result or {}).get("error") or "unknown error"

    if status == "passed":
        if execution_result is not None and execution_result.get("perf_ok") is False:
            return FallbackChallenge(
                challenge=(
                    "Your solution passes every test case, but it is too slow on "
                    "the largest inputs. It appears to be O(N²) due to nested "
                    "loops.\n\n"
                    "💡 Can you think of a way to solve this in O(N) time? "
                    "Hint: consider what data structure could help you look up "
                    "values in constant time.\n\n"
                    "Please revise your solution and resubmit."
                ),
                analysis=(
                    "Correct but over the perf budget. Detected O(N²) pattern; "
                    "likely needs hash map optimization."
                ),
            )
        return FallbackChallenge(
            challenge=(
                "Your solution is correct and within the performance budget. "
                "Before we move on, let's probe the design:\n"
                "- What is the time complexity, and why?\n"
                "- What is the space complexity?\n"
                "- Which input shape is the worst case for your approach?"
            ),
            analysis="Correct and performant. Complexity probe requested.",
        )
    if status == "failed":
        return FallbackChallenge(
            challenge=(
                f"Your code produced an incorrect result: {error}\n\n"
                "Let's step back. Can you walk me through your approach "
                "before we look at the code?\n"
                "- What data structure are you using?\n"
                "- What's your algorithm's basic idea?\n"
                "- What edge cases should we handle?\n\n"
                "Take a moment to think, then you can either explain "
                "your approach or resubmit corrected code."
            ),
            analysis=f"Wrong answer: {error}. Candidate needs to revisit the approach.",
        )
    if status == "compile_error":
        return FallbackChallenge(
            challenge=(
                f"Your code did not compile: {error}\n\n"
                "Let's fix the syntax first. Check the reported line, then "
                "resubmit. If the message is unclear, walk me through the code "
                "line by line."
            ),
            analysis=f"Compile error: {error}.",
        )
    if status == "runtime_error":
        return FallbackChallenge(
            challenge=(
                f"Your code hit a runtime error: {error}\n\n"
                "That means the program started but stopped unexpectedly. "
                "Which input triggers it, and what assumption does your code "
                "make that might not hold?\n\n"
                "Please fix it and resubmit."
            ),
            analysis=f"Runtime error: {error}. Candidate needs to debug.",
        )
    if status == "time_limit_exceeded":
        return FallbackChallenge(
            challenge=(
                "Your solution exceeded the time limit on the larger test cases. "
                "That usually means the algorithm is O(N²) or worse.\n\n"
                "💡 Can you think of a way to solve this in O(N) time? "
                "What data structure would let you avoid the nested loop?\n\n"
                "Please revise your solution and resubmit."
            ),
            analysis="Time limit exceeded. Likely O(N²) or worse; needs optimization.",
        )
    if status == "memory_limit_exceeded":
        return FallbackChallenge(
            challenge=(
                "Your solution exceeded the memory limit. It is using more space "
                "than the problem allows.\n\n"
                "- Which data structures hold the most data?\n"
                "- Can you process the input in a single pass instead of storing it?\n\n"
                "Please revise your solution and resubmit."
            ),
            analysis="Memory limit exceeded. Candidate needs to reduce space usage.",
        )
    return FallbackChallenge(
        challenge=(
            "Interesting approach! Let me push you a bit further:\n"
            "- What's the space complexity of your solution?\n"
            "- What happens with duplicate values?\n"
            "- Is your solution stable / deterministic?\n\n"
            "Please explain your reasoning."
        ),
        analysis="Generic follow-up on solution quality.",
    )


def _mode(state: dict) -> InterviewMode:
    value = state.get("interview_mode", InterviewMode.STANDARD.value)
    if isinstance(value, InterviewMode):
        return value
    try:
        return InterviewMode(value)
    except ValueError:
        return InterviewMode.STANDARD


def _difficulty(state: dict) -> Difficulty:
    value = state.get("difficulty", Difficulty.MEDIUM.value)
    if isinstance(value, Difficulty):
        return value
    try:
        return Difficulty(value)
    except ValueError:
        return Difficulty.MEDIUM


def debater_node(state: dict) -> dict:
    """Challenge the candidate's submitted code via ``DebaterService``."""
    execution_result: dict | None = state.get("execution_result")
    follow_up_count: int = state.get("follow_up_count") or 0
    status = (execution_result.get("status") if execution_result else None) or "unknown"
    error = (execution_result or {}).get("error") or ""
    perf_ok = execution_result.get("perf_ok") if execution_result else None
    passed_tests = execution_result.get("passed_count") if execution_result else None
    total_tests = execution_result.get("total_count") if execution_result else None

    fallback = _build_fallback_challenge(execution_result)
    request = DebaterRequest(
        mode=_mode(state),
        difficulty=_difficulty(state),
        execution_status=status,
        fallback=fallback,
        code_submission=state.get("code_submission") or "",
        code_language=state.get("code_language") or "python",
        execution_error=error,
        perf_ok=perf_ok,
        passed_tests=passed_tests,
        total_tests=total_tests,
        follow_up_count=follow_up_count,
        candidate_answer=state.get("candidate_answer") or "",
        company=state.get("target_company") or "",
        role=state.get("target_role") or "",
        problem_id=state.get("current_problem_id"),
        llm_calls_so_far=state.get("llm_calls") or 0,
    )
    result = get_debater_service().get_challenge(request)

    ai_message = AIMessage(content=f"[Debater] {result.challenge}")

    delta: dict = {
        "complexity_analysis": result.complexity_analysis,
        "follow_up_count": follow_up_count + 1,
        "current_question": result.challenge,
        "current_question_type": QuestionType.FOLLOW_UP.value,
        "is_follow_up_pass_through": True,
        "llm_calls": (state.get("llm_calls") or 0) + result.llm_calls_used,
        "messages": [ai_message],
    }
    # Decision D3: the complexity probe flag is owned by code, never the LLM.
    if status == "passed":
        delta["optimization_probe_done"] = True
    return delta
