---
name: governance-scaffold
description: Scaffold project governance structure with FLOYD.md (project manifest), SSOT (single source of truth), Issues (lifecycle-tracked help desk), and agent-log (structured audit trail). Use when starting new projects, onboarding repos, or when asked to "set up governance" or "create project structure".
---

# Governance Scaffold Skill

## Overview

This skill creates a standardized governance structure for any project, providing four interconnected documents that enforce deterministic, evidence-gated development practices.

## When to Use This Skill

- Starting a new project ("set up this repo")
- Onboarding an existing repo into the governance system
- User says "scaffold", "set up governance", "create project structure"
- User references FLOYD.md, SSOT, or Issues

## Templates Included

### 1. FLOYD.md (Project Manifest)
**Template:** `floyd-md-template.md`
**Purpose:** The master governance document for the project. Contains:
- Project identity and ownership
- Technology stack declaration
- Agent rules and constraints
- Execution contract
- Deployment configuration

**Placement:** Project root (`/FLOYD.md`)

### 2. SSOT (Single Source of Truth)
**Template:** `ssot-template.md`
**Purpose:** Authoritative facts about the project state. Contains:
- Architecture facts (verified with file paths)
- Key files and their purposes
- Dependencies and versions
- Deployment targets
- Verification sweep protocol

**Placement:** `SSOT/{project_name}_SSOT.md`

### 3. Issues (Lifecycle-Tracked Help Desk)
**Template:** `issues-template.md`
**Purpose:** Track bugs, blockers, and incidents with full lifecycle. Contains:
- Issue ID, status, severity
- Root cause analysis
- Resolution steps with evidence
- Append-only changelog

**Placement:** `Issues/{project_name}_ISSUES.md`

### 4. Agent Log (Structured Audit Trail)
**Template:** `agent-log-template.md`
**Purpose:** Record all agent actions with evidence. Contains:
- Timestamp, action, evidence
- Session boundaries
- Decision rationale

**Placement:** `logs/agent-log.md`

## Scaffolding Process

1. **Detect project type**: Read package.json, pyproject.toml, Cargo.toml, etc.
2. **Extract project name**: From manifest file or directory name
3. **Create directories**: `SSOT/`, `Issues/`, `logs/`
4. **Generate FLOYD.md**: Fill template with detected values
5. **Generate SSOT**: Fill with current architecture facts
6. **Generate Issues**: Create empty ledger with header
7. **Generate Agent Log**: Create with session start entry
8. **Append execution contract**: To all governance documents

## Execution Contract Appendage

Every governance document MUST end with the execution contract. Use `append_contract.py` to ensure this:

```bash
python3 append_contract.py FLOYD.md SSOT/*.md Issues/*.md
```

Nothing may follow the execution contract in any document.

---

## Mandatory execution contract
For EACH requested item:
1) Show exact action taken
2) Show direct evidence (file/line/command/output)
3) Show verification result
4) Mark status only after proof

## Forbidden behaviors
- Declaring "done" without evidence
- Collapsing multiple requested items into one vague summary
- Skipping failed steps without explicit blocker report

## Required output structure
A) Requested items checklist
B) Per-item evidence ledger
C) Verification receipts
D) Completeness matrix (item -> done/blocked -> evidence)

## Hard gate
If any requested item has no evidence row, final status MUST be INCOMPLETE.
