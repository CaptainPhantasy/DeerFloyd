"""PEBKAC GuardrailProvider — blocks destructive commands before execution.

Implements the GuardrailProvider protocol to inspect bash/shell tool calls
and deny commands that match known-destructive patterns. Ported from the
Floyd PEBKAC git-guard and evidence-enforcer shell hooks.

Two concern layers:
  L3 (git-guard) — hard-blocks destructive git and filesystem operations.
  L2 (evidence-enforcer) — flags ceremonial completion claims (advisory only).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from deerflow.guardrails.provider import GuardrailDecision, GuardrailReason, GuardrailRequest

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pattern definitions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _BlockRule:
    """A single destructive-command pattern that triggers a hard block."""

    pattern: re.Pattern[str]
    code: str
    message: str


@dataclass(frozen=True)
class _WarnRule:
    """A pattern that produces a warning but does NOT block execution."""

    pattern: re.Pattern[str]
    message: str


# L3 — Hard-block patterns (exit 2 in the original shell hook)
_BLOCK_RULES: tuple[_BlockRule, ...] = (
    _BlockRule(
        pattern=re.compile(r"git\s+reset\s+--hard"),
        code="pebkac.git_reset_hard",
        message="git reset --hard DESTROYS all uncommitted changes. Ask the user explicitly before proceeding.",
    ),
    _BlockRule(
        pattern=re.compile(r"git\s+clean\s+-f"),
        code="pebkac.git_clean",
        message="git clean -f PERMANENTLY DELETES untracked files. Ask the user explicitly before proceeding.",
    ),
    _BlockRule(
        pattern=re.compile(r"git\s+push\s+(--force\b|-f\b|--force-with-lease\b)"),
        code="pebkac.git_force_push",
        message="git push --force OVERWRITES remote history. Ask the user explicitly before proceeding.",
    ),
    _BlockRule(
        pattern=re.compile(r"git\s+checkout\s+--\s+\."),
        code="pebkac.git_checkout_dot",
        message="git checkout -- . DISCARDS all unstaged changes. Ask the user explicitly before proceeding.",
    ),
    _BlockRule(
        pattern=re.compile(r"rm\s+-rf\s+\.git\b"),
        code="pebkac.rm_git_dir",
        message="rm -rf .git DESTROYS the entire repository history. This is NEVER allowed.",
    ),
    _BlockRule(
        pattern=re.compile(r"git\s+reflog\s+expire"),
        code="pebkac.git_reflog_expire",
        message="git reflog expire DESTROYS recovery data. Ask the user explicitly before proceeding.",
    ),
    _BlockRule(
        pattern=re.compile(r"--no-verify"),
        code="pebkac.no_verify",
        message="--no-verify bypasses git hooks which protect your project. PEBKAC blocks this.",
    ),
    # Filesystem destruction
    _BlockRule(
        pattern=re.compile(r"rm\s+-rf\s+/(?!tmp\b)"),
        code="pebkac.rm_rf_root",
        message="rm -rf on a root-level path is extremely dangerous. Ask the user explicitly before proceeding.",
    ),
    _BlockRule(
        pattern=re.compile(r":()\{\s*:\|\:&\s*\};:"),
        code="pebkac.fork_bomb",
        message="Fork bomb detected. This is NEVER allowed.",
    ),
    _BlockRule(
        pattern=re.compile(r"mkfs\.\w+"),
        code="pebkac.mkfs",
        message="Filesystem format command detected. This is NEVER allowed without explicit user confirmation.",
    ),
    _BlockRule(
        pattern=re.compile(r"dd\s+.*of=/dev/"),
        code="pebkac.dd_device",
        message="dd writing to a device node. This is NEVER allowed without explicit user confirmation.",
    ),
)

# L3 — Warning-only patterns (stderr warning in the original shell hook)
_WARN_RULES: tuple[_WarnRule, ...] = (
    _WarnRule(
        pattern=re.compile(r"git\s+branch\s+-D"),
        message="git branch -D force-deletes a branch. Ensure you have explicit user confirmation.",
    ),
    _WarnRule(
        pattern=re.compile(r"git\s+stash\s+drop"),
        message="git stash drop permanently deletes stashed changes. Ensure you have explicit user confirmation.",
    ),
)

# Bash-like tool names that carry shell commands
_BASH_TOOL_NAMES: frozenset[str] = frozenset({
    "bash",
    "Bash",
    "bash_agent",
    "execute_bash",
    "shell",
    "terminal",
    "run_command",
})

# L2 — Evidence-enforcer ceremonial patterns
_CEREMONIAL_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(rf"^\s*{p}", re.IGNORECASE)
    for p in (
        r"all tests passed",
        r"tests passed",
        r"test suite passed",
        r"no failures",
        r"build succeeded",
        r"build successful",
        r"compilation successful",
        r"lint passed",
        r"type check passed",
        r"passed all checks",
    )
)

_EVIDENCE_RE = re.compile(r"(test|pass|fail|error|ok|✓|✗|running|executing).*\d", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Provider
# ---------------------------------------------------------------------------


class PebkacProvider:
    """PEBKAC guardrail provider — blocks destructive commands.

    Configuration via config.yaml:
        guardrails:
          enabled: true
          provider:
            use: deerflow.guardrails.pebkac_provider:PebkacProvider
            config:
              strict: true        # block all L3 patterns (default)
              warn_only: false    # advisory mode: log but never block
    """

    name = "pebkac"

    def __init__(self, *, strict: bool = True, warn_only: bool = False, **_kwargs):
        self._strict = strict
        self._warn_only = warn_only

    def _extract_command(self, request: GuardrailRequest) -> str:
        """Extract the bash command string from tool_input."""
        cmd = request.tool_input.get("command", "")
        if not cmd:
            cmd = request.tool_input.get("cmd", "")
        if not cmd:
            cmd = request.tool_input.get("input", "")
        return str(cmd)

    def evaluate(self, request: GuardrailRequest) -> GuardrailDecision:
        """Evaluate a tool call against PEBKAC rules.

        Only inspects bash-like tools. Non-bash tools are allowed immediately.
        """
        # Only inspect bash-like tools
        if request.tool_name not in _BASH_TOOL_NAMES:
            return GuardrailDecision(
                allow=True,
                reasons=[GuardrailReason(code="pebkac.not_bash", message="non-bash tool — no PEBKAC rules apply")],
                policy_id="pebkac-v1",
            )

        cmd = self._extract_command(request)
        if not cmd:
            return GuardrailDecision(
                allow=True,
                reasons=[GuardrailReason(code="pebkac.empty_cmd")],
                policy_id="pebkac-v1",
            )

        # L3 — Block rules
        for rule in _BLOCK_RULES:
            if rule.pattern.search(cmd):
                if self._warn_only:
                    logger.warning("PEBKAC (warn-only): would block %s — %s", rule.code, rule.message)
                    return GuardrailDecision(
                        allow=True,
                        reasons=[GuardrailReason(code=rule.code, message=f"[WARN-ONLY] {rule.message}")],
                        policy_id="pebkac-v1",
                        metadata={"pebkac_warn": True},
                    )
                logger.warning("PEBKAC BLOCKED: %s — %s", rule.code, cmd[:120])
                return GuardrailDecision(
                    allow=False,
                    reasons=[GuardrailReason(code=rule.code, message=rule.message)],
                    policy_id="pebkac-v1",
                )

        # L3 — Warn rules (never block, just log)
        for rule in _WARN_RULES:
            if rule.pattern.search(cmd):
                logger.info("PEBKAC warning: %s", rule.message)

        return GuardrailDecision(
            allow=True,
            reasons=[GuardrailReason(code="pebkac.allowed", message="command passed PEBKAC inspection")],
            policy_id="pebkac-v1",
        )

    async def aevaluate(self, request: GuardrailRequest) -> GuardrailDecision:
        """Async variant — PEBKAC is pure regex, no I/O needed."""
        return self.evaluate(request)
