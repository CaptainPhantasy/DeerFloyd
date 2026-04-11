"""Composio integration tool — per-user OAuth for external services.

Provides access to 1000+ app integrations (GitHub, Slack, Linear, Gmail, etc.)
through Composio's OAuth-based connection management.

Requires:
  pip install composio-langchain

Configuration:
  Set COMPOSIO_API_KEY in .env or environment.
  Users authenticate via composio CLI: `composio login`
  Link apps: `composio add github`, `composio add slack`, etc.
"""

from __future__ import annotations

import logging
import os

from langchain.tools import BaseTool
from pydantic import Field

logger = logging.getLogger(__name__)

_COMPOSIO_AVAILABLE = False
try:
    from composio_langchain import Action, ComposioToolSet

    _COMPOSIO_AVAILABLE = True
except ImportError:
    logger.info("composio-langchain not installed — Composio tools disabled. Run: pip install composio-langchain")


class ComposioActionTool(BaseTool):
    """Execute a Composio action on a connected app.

    Wraps the Composio SDK to execute OAuth-authenticated actions on external
    services. The user must have linked their accounts via the Composio CLI
    or dashboard before actions can be executed.
    """

    name: str = "composio_action"
    description: str = (
        "Execute an action on an external service via Composio. "
        "Supports 1000+ apps including GitHub, Slack, Linear, Gmail, Google Calendar, "
        "Notion, Jira, and more. Requires the user to have linked their account. "
        "Input should be a JSON object with 'action' (e.g., 'GITHUB_CREATE_ISSUE') "
        "and 'params' (action-specific parameters)."
    )
    api_key: str | None = Field(default=None, exclude=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.api_key is None:
            self.api_key = os.environ.get("COMPOSIO_API_KEY")

    def _run(self, action: str = "", params: dict | None = None, **kwargs) -> str:
        if not _COMPOSIO_AVAILABLE:
            return "Error: composio-langchain is not installed. Run: pip install composio-langchain"

        if not self.api_key:
            return "Error: COMPOSIO_API_KEY not set. Run: composio login"

        if not action:
            return "Error: 'action' parameter is required. Example: GITHUB_CREATE_ISSUE"

        try:
            toolset = ComposioToolSet(api_key=self.api_key)
            result = toolset.execute_action(
                action=Action(action),
                params=params or {},
            )
            return str(result)
        except Exception as e:
            logger.exception("Composio action failed: %s", action)
            return f"Error executing Composio action '{action}': {e}"

    async def _arun(self, action: str = "", params: dict | None = None, **kwargs) -> str:
        return self._run(action=action, params=params, **kwargs)


def get_composio_tools(actions: list[str] | None = None) -> list[BaseTool]:
    """Get Composio tools for specific actions.

    If composio-langchain is installed and configured, returns LangChain-compatible
    tools for the specified actions. Otherwise returns an empty list.

    Args:
        actions: List of Composio action names (e.g., ["GITHUB_CREATE_ISSUE"]).
                 If None, returns the generic ComposioActionTool.

    Returns:
        List of BaseTool instances.
    """
    if not _COMPOSIO_AVAILABLE:
        logger.info("Composio not available — returning empty tool list")
        return []

    api_key = os.environ.get("COMPOSIO_API_KEY")
    if not api_key:
        logger.info("COMPOSIO_API_KEY not set — returning empty tool list")
        return []

    if actions is None:
        return [ComposioActionTool(api_key=api_key)]

    try:
        toolset = ComposioToolSet(api_key=api_key)
        return toolset.get_tools(actions=[Action(a) for a in actions])
    except Exception:
        logger.exception("Failed to load Composio tools")
        return []


# Singleton for config.yaml tool resolution
composio_action_tool = ComposioActionTool()
