#!/bin/bash
# Create the deerflow-agent service account (Layer 1)
# Must be run with sudo: sudo ./create-agent-user.sh
#
# This creates a headless service user with:
#   - No home directory
#   - No login shell
#   - No password
#   - Read access to world-readable dirs (Storage, SanDisk1Tb)
#   - Write access to deerflow-workbench and deerflow installation

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
NC='\033[0m'

if [ "$(id -u)" -ne 0 ]; then
    echo -e "${RED}Must run as root: sudo $0${NC}"
    exit 1
fi

AGENT_USER="deerflow-agent"
AGENT_UID=599
AGENT_GID=20  # staff group — can read world-readable files

# Check if user exists
if dscl . -read /Users/$AGENT_USER > /dev/null 2>&1; then
    echo -e "${GREEN}User $AGENT_USER already exists${NC}"
    dscl . -read /Users/$AGENT_USER UniqueID
    exit 0
fi

echo "Creating service user: $AGENT_USER (UID $AGENT_UID)"

# Create the user
dscl . -create /Users/$AGENT_USER
dscl . -create /Users/$AGENT_USER UniqueID $AGENT_UID
dscl . -create /Users/$AGENT_USER PrimaryGroupID $AGENT_GID
dscl . -create /Users/$AGENT_USER UserShell /usr/bin/false
dscl . -create /Users/$AGENT_USER RealName "DeerFlow Agent"
dscl . -create /Users/$AGENT_USER NFSHomeDirectory /var/empty

# Hide from login screen
dscl . -create /Users/$AGENT_USER IsHidden 1

# Grant write access to workbench and deerflow installation
WORKBENCH="/Volumes/SanDisk1Tb/deerflow-workbench"
DEERFLOW="/Volumes/SanDisk1Tb/deerflow"

echo "Setting workbench ownership..."
chown -R $AGENT_USER:staff "$WORKBENCH" 2>/dev/null || mkdir -p "$WORKBENCH" && chown -R $AGENT_USER:staff "$WORKBENCH"

echo "Setting DeerFlow thread/memory write access..."
# Agent needs write access to .deer-flow (threads, memory, logs)
DEER_DATA="$DEERFLOW/deer-flow/backend/.deer-flow"
if [ -d "$DEER_DATA" ]; then
    # Add ACL for agent to write to .deer-flow without changing ownership
    chmod -R +a "$AGENT_USER allow read,write,append,delete,add_file,add_subdirectory,file_inherit,directory_inherit" "$DEER_DATA"
    echo "ACL set on $DEER_DATA"
fi

echo ""
echo -e "${GREEN}User $AGENT_USER created successfully${NC}"
echo "  UID: $AGENT_UID"
echo "  GID: $AGENT_GID (staff)"
echo "  Shell: /usr/bin/false"
echo "  Home: /var/empty"
echo "  Hidden: yes"
echo ""
echo "Verify:"
echo "  dscl . -read /Users/$AGENT_USER"
echo "  id $AGENT_USER"
