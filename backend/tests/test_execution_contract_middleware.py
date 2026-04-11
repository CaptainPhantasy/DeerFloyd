"""Tests for the Execution Contract Middleware."""

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from deerflow.agents.middlewares.execution_contract_middleware import ExecutionContractMiddleware


@pytest.fixture()
def middleware() -> ExecutionContractMiddleware:
    return ExecutionContractMiddleware(strict=True)


@pytest.fixture()
def lenient_middleware() -> ExecutionContractMiddleware:
    return ExecutionContractMiddleware(strict=False)


def _state_with_ai_msg(content: str) -> dict:
    return {"messages": [AIMessage(content=content)]}


def _state_with_human_msg(content: str) -> dict:
    return {"messages": [HumanMessage(content=content)]}


class _FakeRuntime:
    context = {"thread_id": "test-thread"}


# --- Violation detection ---


class TestViolationDetection:
    def test_bare_all_tests_passed_is_violation(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("All tests passed. The implementation is complete.")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is not None
        assert "EXECUTION CONTRACT VIOLATION" in result["messages"][0].content

    def test_bare_build_succeeded_is_violation(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Build succeeded. Moving on to the next task.")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is not None

    def test_bare_task_complete_is_violation(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Task is complete. Phase 1 done.")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is not None

    def test_bare_marking_done_is_violation(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Marking as done.")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is not None


# --- Evidence present → no violation ---


class TestEvidencePresent:
    def test_tests_passed_with_count(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("All tests passed. 21 passed in 0.11s")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None

    def test_build_with_exit_code(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Build succeeded. CMD:npm run build:0 exit code: 0")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None

    def test_complete_with_file_evidence(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Task is complete. DIFF:src/app.py:+45,-2")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None

    def test_complete_with_coverage(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Implementation is complete. 85.3% coverage achieved.")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None


# --- Non-completion messages → no violation ---


class TestNonCompletionMessages:
    def test_normal_response(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Here's the implementation plan for Phase 1.")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None

    def test_question_response(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Should I proceed with the refactoring?")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None

    def test_empty_content(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None

    def test_human_message_ignored(self, middleware: ExecutionContractMiddleware):
        state = _state_with_human_msg("All tests passed")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is None


# --- Strict vs lenient mode ---


class TestModes:
    def test_strict_injects_correction(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("All tests passed.")
        result = middleware.after_model(state, _FakeRuntime())
        assert result is not None
        assert isinstance(result["messages"][0], HumanMessage)

    def test_lenient_does_not_inject(self, lenient_middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("All tests passed.")
        result = lenient_middleware.after_model(state, _FakeRuntime())
        assert result is None


# --- Async ---


class TestAsync:
    @pytest.mark.anyio
    async def test_async_violation_detected(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Build successful. Done.")
        result = await middleware.aafter_model(state, _FakeRuntime())
        assert result is not None

    @pytest.mark.anyio
    async def test_async_evidence_passes(self, middleware: ExecutionContractMiddleware):
        state = _state_with_ai_msg("Build successful. 0 errors, 0 warnings. CMD:make:0")
        result = await middleware.aafter_model(state, _FakeRuntime())
        assert result is None
