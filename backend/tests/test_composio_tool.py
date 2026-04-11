"""Tests for the Composio integration tool."""

import pytest

from deerflow.tools.builtins.composio_tool import ComposioActionTool, get_composio_tools


class TestComposioActionTool:
    def test_tool_instantiates(self):
        tool = ComposioActionTool()
        assert tool.name == "composio_action"
        assert "Composio" in tool.description

    def test_missing_composio_package(self, monkeypatch):
        """When composio-langchain is not installed, tool returns error."""
        import deerflow.tools.builtins.composio_tool as mod

        original = mod._COMPOSIO_AVAILABLE
        monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", False)
        try:
            tool = ComposioActionTool()
            result = tool._run(action="GITHUB_CREATE_ISSUE")
            assert "not installed" in result
        finally:
            monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", original)

    def test_missing_api_key(self, monkeypatch):
        """When API key is missing, tool returns error."""
        import deerflow.tools.builtins.composio_tool as mod

        original = mod._COMPOSIO_AVAILABLE
        monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", True)
        monkeypatch.delenv("COMPOSIO_API_KEY", raising=False)
        try:
            tool = ComposioActionTool(api_key=None)
            result = tool._run(action="GITHUB_CREATE_ISSUE")
            assert "COMPOSIO_API_KEY" in result
        finally:
            monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", original)

    def test_empty_action(self, monkeypatch):
        """When action is empty, tool returns error."""
        import deerflow.tools.builtins.composio_tool as mod

        original = mod._COMPOSIO_AVAILABLE
        monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", True)
        try:
            tool = ComposioActionTool(api_key="test-key")
            result = tool._run(action="")
            assert "required" in result.lower()
        finally:
            monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", original)


class TestGetComposioTools:
    def test_returns_empty_when_unavailable(self, monkeypatch):
        import deerflow.tools.builtins.composio_tool as mod

        monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", False)
        tools = get_composio_tools()
        assert tools == []

    def test_returns_empty_without_api_key(self, monkeypatch):
        import deerflow.tools.builtins.composio_tool as mod

        monkeypatch.setattr(mod, "_COMPOSIO_AVAILABLE", True)
        monkeypatch.delenv("COMPOSIO_API_KEY", raising=False)
        tools = get_composio_tools()
        assert tools == []
