"""Hookify — rule-based tool call filtering engine for DeerFlow.

Ported from the Floyd hookify plugin. Provides:
  - config_loader: Parse .local.md rule files with YAML frontmatter
  - rule_engine: Evaluate rules against tool call input data
"""

from deerflow.hookify.config_loader import Condition, Rule, extract_frontmatter, load_rule_file, load_rules
from deerflow.hookify.rule_engine import RuleEngine

__all__ = [
    "Condition",
    "Rule",
    "RuleEngine",
    "extract_frontmatter",
    "load_rule_file",
    "load_rules",
]
