"""Configuration loader for hookify rules.

Loads and parses hookify.*.local.md files from project directories.
Ported from Floyd hookify plugin with adaptations for DeerFlow's skill system.
"""

from __future__ import annotations

import glob
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Condition:
    """A single condition for matching."""

    field: str  # "command", "new_text", "old_text", "file_path", etc.
    operator: str  # "regex_match", "contains", "equals", etc.
    pattern: str  # Pattern to match

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Condition:
        return cls(
            field=data.get("field", ""),
            operator=data.get("operator", "regex_match"),
            pattern=data.get("pattern", ""),
        )


@dataclass
class Rule:
    """A hookify rule."""

    name: str
    enabled: bool
    event: str  # "bash", "file", "stop", "all", etc.
    pattern: str | None = None  # Simple pattern (legacy)
    conditions: list[Condition] = field(default_factory=list)
    action: str = "warn"  # "warn" or "block"
    tool_matcher: str | None = None
    message: str = ""

    @classmethod
    def from_dict(cls, frontmatter: dict[str, Any], message: str) -> Rule:
        conditions: list[Condition] = []

        if "conditions" in frontmatter:
            cond_list = frontmatter["conditions"]
            if isinstance(cond_list, list):
                conditions = [Condition.from_dict(c) for c in cond_list]

        simple_pattern = frontmatter.get("pattern")
        if simple_pattern and not conditions:
            event = frontmatter.get("event", "all")
            if event == "bash":
                cond_field = "command"
            elif event == "file":
                cond_field = "new_text"
            else:
                cond_field = "content"

            conditions = [Condition(field=cond_field, operator="regex_match", pattern=simple_pattern)]

        return cls(
            name=frontmatter.get("name", "unnamed"),
            enabled=frontmatter.get("enabled", True),
            event=frontmatter.get("event", "all"),
            pattern=simple_pattern,
            conditions=conditions,
            action=frontmatter.get("action", "warn"),
            tool_matcher=frontmatter.get("tool_matcher"),
            message=message.strip(),
        )


def extract_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Extract YAML frontmatter and message body from markdown."""
    if not content.startswith("---"):
        return {}, content

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content

    frontmatter_text = parts[1]
    message = parts[2].strip()

    frontmatter: dict[str, Any] = {}
    lines = frontmatter_text.split("\n")

    current_key: str | None = None
    current_list: list[Any] = []
    current_dict: dict[str, Any] = {}
    in_list = False
    in_dict_item = False

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(line) - len(line.lstrip())

        if indent == 0 and ":" in line and not line.strip().startswith("-"):
            if in_list and current_key:
                if in_dict_item and current_dict:
                    current_list.append(current_dict)
                    current_dict = {}
                frontmatter[current_key] = current_list
                in_list = False
                in_dict_item = False
                current_list = []

            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()

            if not value:
                current_key = key
                in_list = True
                current_list = []
            else:
                value = value.strip('"').strip("'")
                if value.lower() == "true":
                    value = True
                elif value.lower() == "false":
                    value = False
                frontmatter[key] = value

        elif stripped.startswith("-") and in_list:
            if in_dict_item and current_dict:
                current_list.append(current_dict)
                current_dict = {}

            item_text = stripped[1:].strip()

            if ":" in item_text and "," in item_text:
                item_dict = {}
                for part in item_text.split(","):
                    if ":" in part:
                        k, v = part.split(":", 1)
                        item_dict[k.strip()] = v.strip().strip('"').strip("'")
                current_list.append(item_dict)
                in_dict_item = False
            elif ":" in item_text:
                in_dict_item = True
                k, v = item_text.split(":", 1)
                current_dict = {k.strip(): v.strip().strip('"').strip("'")}
            else:
                current_list.append(item_text.strip('"').strip("'"))
                in_dict_item = False

        elif indent > 2 and in_dict_item and ":" in line:
            k, v = stripped.split(":", 1)
            current_dict[k.strip()] = v.strip().strip('"').strip("'")

    if in_list and current_key:
        if in_dict_item and current_dict:
            current_list.append(current_dict)
        frontmatter[current_key] = current_list

    return frontmatter, message


def load_rule_file(file_path: str) -> Rule | None:
    """Load a single rule file."""
    try:
        with open(file_path) as f:
            content = f.read()

        frontmatter, message = extract_frontmatter(content)
        if not frontmatter:
            logger.warning("Rule file %s missing YAML frontmatter", file_path)
            return None

        return Rule.from_dict(frontmatter, message)
    except Exception:
        logger.exception("Error loading rule file %s", file_path)
        return None


def load_rules(rules_dir: str | None = None, event: str | None = None) -> list[Rule]:
    """Load all hookify rules from a directory.

    Args:
        rules_dir: Directory to search for hookify.*.local.md files.
                   Defaults to .claude/ in the current working directory.
        event: Optional event filter ("bash", "file", "stop", etc.)

    Returns:
        List of enabled Rule objects matching the event.
    """
    if rules_dir is None:
        rules_dir = os.path.join(".", ".claude")

    pattern = os.path.join(rules_dir, "hookify.*.local.md")
    files = glob.glob(pattern)

    rules: list[Rule] = []
    for file_path in files:
        rule = load_rule_file(file_path)
        if rule is None:
            continue
        if event and rule.event != "all" and rule.event != event:
            continue
        if rule.enabled:
            rules.append(rule)

    return rules
