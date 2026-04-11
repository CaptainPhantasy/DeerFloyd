"""Execution Contract Middleware — evidence-gated completion enforcement.

Detects when the agent claims completion without supporting evidence and
injects a correction prompt. Ported from the Floyd PEBKAC evidence-enforcer.

Detection strategy:
  1. After each model response, scan the AI message content for completion
     claims ("done", "complete", "all tests passed", etc.).
  2. Check if the response also contains evidence markers (file paths,
     command output, diff references, test results with numbers).
  3. If a claim is found WITHOUT evidence, inject a HumanMessage instructing
     the agent to provide proof before marking the task as done.
"""

import logging
import re
from typing import override

from langchain.agents import AgentState
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Detection patterns
# ---------------------------------------------------------------------------

# Ceremonial completion claims (the agent says "done" without proof)
_COMPLETION_CLAIMS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\ball\s+(tests?\s+)?passed\b",
        r"\btests?\s+suite\s+passed\b",
        r"\bno\s+failures\b",
        r"\bbuild\s+succeed(ed)?\b",
        r"\bbuild\s+successful\b",
        r"\bcompilation\s+successful\b",
        r"\blint\s+passed\b",
        r"\btype\s+check\s+passed\b",
        r"\bpassed\s+all\s+checks\b",
        r"\btask\s+(is\s+)?complete\b",
        r"\bimplementation\s+(is\s+)?complete\b",
        r"\bphase\s+\d+\s+(is\s+)?complete\b",
        r"\bmarking\s+(as\s+)?done\b",
        r"\bmarking\s+(as\s+)?complete\b",
    )
)

# Evidence markers — if these are present alongside a claim, the claim is backed
_EVIDENCE_MARKERS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        # File path references (FILE:path:line or DIFF:path:+N,-M)
        r"(?:FILE|DIFF|PATH):[^\s]+:[+\-\d]+",
        # Command output receipts
        r"CMD:[^\s]+:\d+",
        # Test output with numbers
        r"\d+\s+(?:passed|failed|skipped|errors?|warnings?)",
        # Exit code references
        r"exit\s+code\s*[:=]?\s*\d+",
        # Actual test runner output patterns
        r"(?:PASSED|FAILED|ERROR)\s*\[?\s*\d+",
        # Git diff evidence
        r"[+-]\d+,\d+\s",
        # Coverage percentages
        r"\d+(?:\.\d+)?%\s*(?:coverage|lines?|branches?|functions?)",
        # pytest / jest / mocha output
        r"\d+\s+passed.*\d+(?:\.\d+)?s",
    )
)

_CORRECTION_MSG = (
    "[EXECUTION CONTRACT VIOLATION] Your response claims completion but contains "
    "no supporting evidence. Before marking any item as done, you MUST provide:\n"
    "1) The exact action taken\n"
    "2) Direct evidence (file path, command output, diff)\n"
    "3) A verification result (test pass, build success, linter clean)\n\n"
    "Re-examine your work and provide the evidence, or mark the item as INCOMPLETE "
    "with a specific blocker description."
)


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------


class ExecutionContractMiddleware(AgentMiddleware[AgentState]):
    """Detects ceremonial completion claims and demands evidence.

    Configuration in config.yaml (via the execution_contract section):
        execution_contract:
          enabled: true
          strict: true    # inject correction on every violation
    """

    def __init__(self, *, strict: bool = True):
        super().__init__()
        self._strict = strict

    def _check_response(self, content: str) -> bool:
        """Return True if the response contains a completion claim WITHOUT evidence."""
        if not content:
            return False

        has_claim = any(p.search(content) for p in _COMPLETION_CLAIMS)
        if not has_claim:
            return False

        has_evidence = any(p.search(content) for p in _EVIDENCE_MARKERS)
        if has_evidence:
            return False

        # Claim without evidence — violation
        return True

    def _apply(self, state: AgentState, _runtime: Runtime) -> dict | None:
        messages = state.get("messages", [])
        if not messages:
            return None

        last_msg = messages[-1]
        if getattr(last_msg, "type", None) != "ai":
            return None

        content = getattr(last_msg, "content", "") or ""
        # Handle list-type content (multi-modal messages)
        if isinstance(content, list):
            content = " ".join(str(c) for c in content)

        if self._check_response(content):
            logger.warning("Execution contract violation detected — injecting correction prompt")
            if self._strict:
                return {"messages": [HumanMessage(content=_CORRECTION_MSG)]}
            else:
                logger.info("Execution contract violation (non-strict mode) — logged but not injected")
        return None

    @override
    def after_model(self, state: AgentState, runtime: Runtime) -> dict | None:
        return self._apply(state, runtime)

    @override
    async def aafter_model(self, state: AgentState, runtime: Runtime) -> dict | None:
        return self._apply(state, runtime)
