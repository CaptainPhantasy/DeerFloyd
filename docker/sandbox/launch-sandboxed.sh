#!/bin/bash
# DeerFlow Sandboxed Launcher
# Runs DeerFlow services under 3-layer security:
#   Layer 1: deerflow-agent user (least privilege)
#   Layer 2: /Volumes/Storage read-only (kernel-enforced via sandbox-exec)
#   Layer 3: sandbox-exec process isolation (network localhost-only, no home dir access)
#
# Usage:
#   sudo ./launch-sandboxed.sh          # Full 3-layer (requires deerflow-agent user)
#   ./launch-sandboxed.sh --no-user     # Layer 2+3 only (runs as current user)
#   ./launch-sandboxed.sh --test        # Dry-run: verify sandbox profile works

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DEERFLOW_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
SANDBOX_PROFILE="$SCRIPT_DIR/deerflow-sandbox.sb"
WORKBENCH="/Volumes/SanDisk1Tb/deerflow-workbench"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[SANDBOX]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARNING]${NC} $1"; }
fail() { echo -e "${RED}[FAILED]${NC} $1"; exit 1; }

# Verify sandbox profile exists
[ -f "$SANDBOX_PROFILE" ] || fail "Sandbox profile not found: $SANDBOX_PROFILE"

# Verify workbench exists
[ -d "$WORKBENCH" ] || mkdir -p "$WORKBENCH"

if [ "${1:-}" = "--test" ]; then
    log "Running sandbox verification tests..."

    echo ""
    log "Test 1: Can read /Volumes/Storage..."
    sandbox-exec -f "$SANDBOX_PROFILE" /bin/ls /Volumes/Storage/ > /dev/null 2>&1 \
        && log "  PASS: Read access to Storage" \
        || fail "  FAIL: Cannot read Storage"

    echo ""
    log "Test 2: Cannot write to /Volumes/Storage..."
    sandbox-exec -f "$SANDBOX_PROFILE" /usr/bin/touch /Volumes/Storage/.sandbox_write_test 2>&1 \
        && fail "  FAIL: Write succeeded — CRITICAL SECURITY FAILURE" \
        || log "  PASS: Write to Storage blocked by kernel"

    echo ""
    log "Test 3: Can write to workbench..."
    sandbox-exec -f "$SANDBOX_PROFILE" /usr/bin/touch "$WORKBENCH/.sandbox_write_test" 2>&1 \
        && { log "  PASS: Write to workbench allowed"; rm -f "$WORKBENCH/.sandbox_write_test"; } \
        || fail "  FAIL: Cannot write to workbench"

    echo ""
    log "Test 4: Cannot access home directory..."
    sandbox-exec -f "$SANDBOX_PROFILE" /bin/ls /Users/douglastalley/ 2>&1 \
        && warn "  WARN: Home directory readable (check profile)" \
        || log "  PASS: Home directory blocked"

    echo ""
    log "Test 5: Can reach localhost..."
    sandbox-exec -f "$SANDBOX_PROFILE" /usr/bin/curl -sf http://localhost:8001/health 2>&1 \
        && log "  PASS: Localhost network allowed" \
        || warn "  WARN: Localhost not reachable (services may not be running)"

    echo ""
    log "All sandbox tests complete."
    exit 0
fi

# --- SERVICE LAUNCH ---

USE_AGENT_USER=true
if [ "${1:-}" = "--no-user" ]; then
    USE_AGENT_USER=false
    warn "Running WITHOUT deerflow-agent user (Layer 2+3 only)"
fi

cd "$DEERFLOW_ROOT/backend"

# Redirect uv/pip caches to writable locations (home dir is blocked by sandbox)
export UV_CACHE_DIR="$WORKBENCH/.cache/uv"
export PIP_CACHE_DIR="$WORKBENCH/.cache/pip"
export HOME="$WORKBENCH"
mkdir -p "$UV_CACHE_DIR" "$PIP_CACHE_DIR" 2>/dev/null || true

# Source API keys from the DeerFlow .env file
# The sandbox blocks $HOME so dotenv can't find keys via normal resolution.
# We export them explicitly so they're in the process environment.
ENV_FILE="$DEERFLOW_ROOT/.env"
if [ -f "$ENV_FILE" ]; then
    log "Loading API keys from $ENV_FILE"
    set -a
    source "$ENV_FILE"
    set +a
else
    warn "No .env file found at $ENV_FILE — LLM calls will fail"
fi

if $USE_AGENT_USER; then
    # Layer 1+2+3: Run as deerflow-agent inside sandbox
    id deerflow-agent > /dev/null 2>&1 || fail "User deerflow-agent does not exist. Create it first."

    # Ensure cache dirs are writable by agent user
    chown -R deerflow-agent:staff "$WORKBENCH/.cache" 2>/dev/null || true

    # Build env var pass-through for sudo (sudo strips environment by default)
    ENV_PASSTHROUGH=""
    for var in UV_CACHE_DIR PIP_CACHE_DIR HOME \
               OPENAI_API_KEY ANTHROPIC_API_KEY MISTRAL_API_KEY DEEPSEEK_API_KEY \
               OPENCODE_ZEN_API_KEY TAVILY_API_KEY JINA_API_KEY INFOQUEST_API_KEY \
               FIRECRAWL_API_KEY VOLCENGINE_API_KEY NOVITA_API_KEY MINIMAX_API_KEY \
               FEISHU_APP_SECRET SLACK_BOT_TOKEN SLACK_APP_TOKEN TELEGRAM_BOT_TOKEN \
               GITHUB_TOKEN DEER_FLOW_CONFIG_PATH; do
        val="${!var:-}"
        if [ -n "$val" ]; then
            ENV_PASSTHROUGH="$ENV_PASSTHROUGH $var=$val"
        fi
    done

    log "Starting LangGraph server (Layer 1+2+3)..."
    sudo -u deerflow-agent env $ENV_PASSTHROUGH \
        sandbox-exec -f "$SANDBOX_PROFILE" \
        /opt/homebrew/bin/uv run langgraph dev --no-browser --allow-blocking --server-log-level info --no-reload &

    log "Starting Gateway API (Layer 1+2+3)..."
    sudo -u deerflow-agent env $ENV_PASSTHROUGH \
        sandbox-exec -f "$SANDBOX_PROFILE" \
        /opt/homebrew/bin/uv run uvicorn app.gateway.app:app --host 127.0.0.1 --port 8001 --reload &
else
    # Layer 2+3 only: Run as current user inside sandbox
    log "Starting LangGraph server (Layer 2+3)..."
    UV_CACHE_DIR="$UV_CACHE_DIR" PIP_CACHE_DIR="$PIP_CACHE_DIR" HOME="$WORKBENCH" \
        sandbox-exec -f "$SANDBOX_PROFILE" \
        uv run langgraph dev --no-browser --allow-blocking --server-log-level info --no-reload &

    log "Starting Gateway API (Layer 2+3)..."
    UV_CACHE_DIR="$UV_CACHE_DIR" PIP_CACHE_DIR="$PIP_CACHE_DIR" HOME="$WORKBENCH" \
        sandbox-exec -f "$SANDBOX_PROFILE" \
        uv run uvicorn app.gateway.app:app --host 127.0.0.1 --port 8001 --reload &
fi

log "DeerFlow services starting in sandboxed mode."
log "  LangGraph: http://localhost:2024"
log "  Gateway:   http://localhost:8001"
log "  Frontend:  http://localhost:3000 (start separately — not sandboxed)"

wait
