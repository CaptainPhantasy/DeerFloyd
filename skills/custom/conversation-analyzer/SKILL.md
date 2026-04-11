---
name: conversation-analyzer
description: Analyze conversation transcripts to identify problematic behaviors, user frustrations, and repeated mistakes. Generates actionable hook rules to prevent recurrence. Use when users say "hookify", "analyze this conversation", "what mistakes did you make", or "create rules from this session".
---

# Conversation Analyzer Skill

## Overview

This skill analyzes conversation transcripts to identify patterns of problematic behavior by the AI agent, then generates structured rules to prevent recurrence. It bridges the gap between user frustration and automated prevention.

## When to Use This Skill

- User runs `/hookify` command
- User says "analyze this conversation for mistakes"
- User says "what did you do wrong?"
- User wants to create rules from a session
- After a session with repeated corrections

## Analysis Process

### 1. Search for User Frustration Signals

Read user messages in reverse chronological order. Look for:

**Explicit corrections:**
- "Don't use X", "Stop doing Y", "Please don't Z"
- "Avoid...", "Never..."

**Frustrated reactions:**
- "Why did you do X?", "I didn't ask for that"
- "That's not what I meant", "That was wrong"

**Corrections and reversions:**
- User reverting changes the agent made
- User fixing issues the agent created
- User providing step-by-step corrections

**Repeated issues:**
- Same type of mistake multiple times
- User having to remind multiple times

### 2. Identify Tool Usage Patterns

For each issue, determine:
- **Which tool**: Bash, Edit, Write, etc.
- **What action**: Specific command or code pattern
- **When it happened**: During what task/phase
- **Why problematic**: User's stated reason or implicit concern

### 3. Create Regex Patterns

Convert behaviors into matchable patterns:

**Bash command patterns:**
- `rm\s+-rf` for dangerous deletes
- `sudo\s+` for privilege escalation
- `chmod\s+777` for permission issues

**Code patterns (Edit/Write):**
- `console\.log\(` for debug logging
- `eval\(|new Function\(` for dangerous eval
- `innerHTML\s*=` for XSS risks

**File path patterns:**
- `\.env$` for environment files
- `/node_modules/` for dependency files

### 4. Categorize Severity

| Severity | Description | Action |
|----------|-------------|--------|
| High | Dangerous commands, security issues, data loss | Block |
| Medium | Style violations, wrong file types | Warn |
| Low | Preferences, non-critical patterns | Optional |

### 5. Output Format

```markdown
## Hookify Analysis Results

### Issue 1: [Title]
**Severity**: High/Medium/Low
**Tool**: Bash/Edit/Write
**Pattern**: `regex_pattern`
**Occurrences**: N times
**Context**: Description of what happened
**User Reaction**: Quote from user

**Suggested Rule:**
- Name: rule-name
- Event: bash/file/stop
- Pattern: regex_pattern
- Action: block/warn
- Message: "Human-readable explanation"

---
[Continue for each issue...]

## Summary
Found N behaviors worth preventing:
- N high severity
- N medium severity
- N low severity
```

### 6. Rule File Generation

For each approved rule, generate a `.local.md` file:

```markdown
---
name: rule-name
enabled: true
event: bash
action: warn
conditions:
  - field: command
    operator: regex_match
    pattern: "rm\\s+-rf"
---

Warning: Dangerous rm command detected. Verify the path before proceeding.
```

## Quality Standards

- Be specific about patterns (don't be overly broad)
- Include actual examples from conversation
- Explain why each issue matters
- Provide ready-to-use regex patterns
- Don't false-positive on discussions about what NOT to do

## Edge Cases

- **Hypothetical discussions**: "What would happen if..." → not a real issue
- **Teaching moments**: "Here's what you shouldn't do" → not a real issue
- **One-time accidents**: Single occurrence, already fixed → low priority
- **Subjective preferences**: "I prefer X over Y" → let user decide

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
