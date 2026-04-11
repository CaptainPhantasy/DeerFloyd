"""Rule evaluation engine for hookify.

Evaluates rules against tool call input data. Ported from Floyd hookify plugin.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Any

from deerflow.hookify.config_loader import Condition, Rule

logger = logging.getLogger(__name__)


@lru_cache(maxsize=128)
def _compile_regex(pattern: str) -> re.Pattern[str]:
    """Compile regex pattern with caching."""
    return re.compile(pattern, re.IGNORECASE)


class RuleEngine:
    """Evaluates rules against hook input data."""

    def evaluate_rules(self, rules: list[Rule], input_data: dict[str, Any]) -> dict[str, Any]:
        """Evaluate all rules and return combined results.

        Blocking rules take priority over warning rules.
        All matching rule messages are combined.

        Returns:
            Response dict with systemMessage, hookSpecificOutput, etc.
            Empty dict if no rules match.
        """
        hook_event = input_data.get("hook_event_name", "")
        blocking_rules: list[Rule] = []
        warning_rules: list[Rule] = []

        for rule in rules:
            if self._rule_matches(rule, input_data):
                if rule.action == "block":
                    blocking_rules.append(rule)
                else:
                    warning_rules.append(rule)

        if blocking_rules:
            messages = [f"**[{r.name}]**\n{r.message}" for r in blocking_rules]
            combined = "\n\n".join(messages)

            if hook_event == "Stop":
                return {"decision": "block", "reason": combined, "systemMessage": combined}
            elif hook_event in ("PreToolUse", "PostToolUse"):
                return {
                    "hookSpecificOutput": {"hookEventName": hook_event, "permissionDecision": "deny"},
                    "systemMessage": combined,
                }
            else:
                return {"systemMessage": combined}

        if warning_rules:
            messages = [f"**[{r.name}]**\n{r.message}" for r in warning_rules]
            return {"systemMessage": "\n\n".join(messages)}

        return {}

    def _rule_matches(self, rule: Rule, input_data: dict[str, Any]) -> bool:
        """Check if a rule matches the input data."""
        tool_name = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})

        if rule.tool_matcher and not self._matches_tool(rule.tool_matcher, tool_name):
            return False

        if not rule.conditions:
            return False

        return all(self._check_condition(c, tool_name, tool_input, input_data) for c in rule.conditions)

    def _matches_tool(self, matcher: str, tool_name: str) -> bool:
        if matcher == "*":
            return True
        return tool_name in matcher.split("|")

    def _check_condition(
        self,
        condition: Condition,
        tool_name: str,
        tool_input: dict[str, Any],
        input_data: dict[str, Any],
    ) -> bool:
        field_value = self._extract_field(condition.field, tool_name, tool_input, input_data)
        if field_value is None:
            return False

        op = condition.operator
        pat = condition.pattern

        if op == "regex_match":
            return self._regex_match(pat, field_value)
        elif op == "contains":
            return pat in field_value
        elif op == "equals":
            return pat == field_value
        elif op == "not_contains":
            return pat not in field_value
        elif op == "starts_with":
            return field_value.startswith(pat)
        elif op == "ends_with":
            return field_value.endswith(pat)
        return False

    def _extract_field(
        self,
        field: str,
        tool_name: str,
        tool_input: dict[str, Any],
        input_data: dict[str, Any],
    ) -> str | None:
        """Extract field value from tool input or hook input data."""
        if field in tool_input:
            value = tool_input[field]
            return str(value) if not isinstance(value, str) else value

        if input_data:
            if field == "reason":
                return input_data.get("reason", "")
            elif field == "user_prompt":
                return input_data.get("user_prompt", "")

        if tool_name == "Bash" and field == "command":
            return tool_input.get("command", "")
        elif tool_name in ("Write", "Edit"):
            if field in ("content", "new_text", "new_string"):
                return tool_input.get("content") or tool_input.get("new_string", "")
            elif field in ("old_text", "old_string"):
                return tool_input.get("old_string", "")
            elif field == "file_path":
                return tool_input.get("file_path", "")

        return None

    def _regex_match(self, pattern: str, text: str) -> bool:
        try:
            regex = _compile_regex(pattern)
            return bool(regex.search(text))
        except re.error:
            logger.warning("Invalid regex pattern: %s", pattern)
            return False
