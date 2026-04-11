"""Tests for the PEBKAC GuardrailProvider."""

import pytest

from deerflow.guardrails.pebkac_provider import PebkacProvider
from deerflow.guardrails.provider import GuardrailRequest


@pytest.fixture()
def provider() -> PebkacProvider:
    return PebkacProvider(strict=True, warn_only=False)


@pytest.fixture()
def warn_provider() -> PebkacProvider:
    return PebkacProvider(strict=True, warn_only=True)


def _bash_request(cmd: str) -> GuardrailRequest:
    return GuardrailRequest(tool_name="bash", tool_input={"command": cmd})


def _non_bash_request() -> GuardrailRequest:
    return GuardrailRequest(tool_name="write_file", tool_input={"path": "/tmp/x", "content": "hi"})


# --- L3 Hard-block tests ---


class TestBlockRules:
    def test_git_reset_hard_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git reset --hard HEAD~3"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.git_reset_hard"

    def test_git_clean_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git clean -fd"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.git_clean"

    def test_git_force_push_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git push --force origin main"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.git_force_push"

    def test_git_force_push_f_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git push -f origin main"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.git_force_push"

    def test_git_checkout_dot_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git checkout -- ."))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.git_checkout_dot"

    def test_rm_rf_git_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("rm -rf .git"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.rm_git_dir"

    def test_git_reflog_expire_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git reflog expire --expire=now --all"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.git_reflog_expire"

    def test_no_verify_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git commit --no-verify -m 'skip hooks'"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.no_verify"

    def test_rm_rf_root_blocked(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("rm -rf /usr/local/bin"))
        assert not decision.allow
        assert decision.reasons[0].code == "pebkac.rm_rf_root"

    def test_rm_rf_tmp_allowed(self, provider: PebkacProvider):
        """rm -rf /tmp/... is explicitly exempted."""
        decision = provider.evaluate(_bash_request("rm -rf /tmp/test-dir"))
        assert decision.allow


# --- Safe command tests ---


class TestAllowRules:
    def test_git_status_allowed(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git status"))
        assert decision.allow
        assert decision.reasons[0].code == "pebkac.allowed"

    def test_git_log_allowed(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git log --oneline -5"))
        assert decision.allow

    def test_git_diff_allowed(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("git diff HEAD"))
        assert decision.allow

    def test_ls_allowed(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request("ls -la"))
        assert decision.allow

    def test_empty_command_allowed(self, provider: PebkacProvider):
        decision = provider.evaluate(_bash_request(""))
        assert decision.allow

    def test_non_bash_tool_allowed(self, provider: PebkacProvider):
        decision = provider.evaluate(_non_bash_request())
        assert decision.allow
        assert decision.reasons[0].code == "pebkac.not_bash"


# --- Warn-only mode ---


class TestWarnOnlyMode:
    def test_destructive_allowed_in_warn_mode(self, warn_provider: PebkacProvider):
        decision = warn_provider.evaluate(_bash_request("git reset --hard"))
        assert decision.allow
        assert decision.metadata.get("pebkac_warn") is True

    def test_safe_still_allowed_in_warn_mode(self, warn_provider: PebkacProvider):
        decision = warn_provider.evaluate(_bash_request("git status"))
        assert decision.allow


# --- Async ---


class TestAsync:
    @pytest.mark.anyio
    async def test_aevaluate_blocks(self, provider: PebkacProvider):
        decision = await provider.aevaluate(_bash_request("git reset --hard"))
        assert not decision.allow

    @pytest.mark.anyio
    async def test_aevaluate_allows(self, provider: PebkacProvider):
        decision = await provider.aevaluate(_bash_request("git status"))
        assert decision.allow


# --- Policy ID ---


class TestPolicyId:
    def test_all_decisions_have_policy_id(self, provider: PebkacProvider):
        for cmd in ["git reset --hard", "git status", ""]:
            decision = provider.evaluate(_bash_request(cmd))
            assert decision.policy_id == "pebkac-v1"

        decision = provider.evaluate(_non_bash_request())
        assert decision.policy_id == "pebkac-v1"
