#!/usr/bin/env python3
"""
append_contract.py — Append the mandatory execution contract to instructional documents.

The contract text is read verbatim from EXECUTION_CONTRACT.md.
Not a single character is altered. The script appends it as the final
content of each target file. Nothing may follow the contract.

Usage:
    # Append to specific files:
    python3 append_contract.py file1.md file2.md file3.yaml

    # Append to all instructional docs found under a directory:
    python3 append_contract.py --scan /Volumes/SanDisk1Tb/.supercache

    # Dry run (show what would be changed, change nothing):
    python3 append_contract.py --dry-run file1.md file2.md

    # Dry run with scan:
    python3 append_contract.py --dry-run --scan /Volumes/SanDisk1Tb/.supercache
"""

import hashlib
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONTRACT_PATH = os.path.join(SCRIPT_DIR, "EXECUTION_CONTRACT.md")

# File extensions that can contain instructional content
INSTRUCTIONAL_EXTENSIONS = {".md", ".yaml", ".yml", ".txt"}

# Files that are explicitly NOT instructional (data only, no agent instructions)
SKIP_FILES = {"VERSION", ".gitignore", "LICENSE", "CHANGELOG.md"}

# Directories to skip entirely
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".floyd", ".venv", "venv"}


def load_contract() -> str:
    """Load the contract verbatim. No modifications."""
    if not os.path.exists(CONTRACT_PATH):
        print(f"[FATAL] Contract file not found: {CONTRACT_PATH}", file=sys.stderr)
        sys.exit(1)
    with open(CONTRACT_PATH, "r", encoding="utf-8") as f:
        return f.read()


def contract_hash(text: str) -> str:
    """SHA-256 of the contract text for integrity verification."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_already_has_contract(filepath: str, contract_text: str) -> bool:
    """Check if the file already ends with the contract (skip if so)."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    return content.rstrip().endswith(contract_text.rstrip())


def has_content_after_contract(filepath: str, contract_text: str) -> bool:
    """Check if there is any content after the contract (violation)."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    contract_stripped = contract_text.rstrip()
    idx = content.rfind(contract_stripped)
    if idx == -1:
        return False
    after = content[idx + len(contract_stripped) :].strip()
    return len(after) > 0


def format_contract_for_yaml(contract_text: str) -> str:
    """For YAML files, prefix each line with '# ' to make it a comment block."""
    lines = contract_text.splitlines()
    commented = []
    for line in lines:
        if line.strip() == "":
            commented.append("#")
        else:
            commented.append(f"# {line}")
    return "\n".join(commented)


def append_contract(filepath: str, contract_text: str, dry_run: bool = False) -> str:
    """
    Append the contract to a file. Returns status string.

    Rules:
    - If the file already ends with the contract: SKIP
    - If the file has the contract but content after it: ERROR (violation)
    - Otherwise: append with a separator line
    - For .yaml/.yml files: contract is appended as comment block
    - Nothing is modified in the contract text. Ever.
    """
    if not os.path.exists(filepath):
        return f"[SKIP] File not found: {filepath}"

    if file_already_has_contract(filepath, contract_text):
        return f"[OK]   Already has contract: {filepath}"

    if has_content_after_contract(filepath, contract_text):
        return f"[ERROR] Content found AFTER contract (violation): {filepath}"

    # Determine format based on extension
    ext = os.path.splitext(filepath)[1].lower()
    if ext in (".yaml", ".yml"):
        formatted = format_contract_for_yaml(contract_text)
        separator = "\n\n# " + "=" * 77 + "\n"
    else:
        formatted = contract_text
        separator = "\n\n---\n\n"

    if dry_run:
        return f"[DRY]  Would append contract to: {filepath}"

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Ensure file ends with newline before separator
    if not content.endswith("\n"):
        content += "\n"

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content + separator + formatted + "\n")

    return f"[DONE] Appended contract to: {filepath}"


def scan_directory(dirpath: str) -> list[str]:
    """Find all instructional files under a directory."""
    found = []
    for root, dirs, files in os.walk(dirpath):
        # Skip non-instructional directories
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in files:
            if fname in SKIP_FILES:
                continue
            ext = os.path.splitext(fname)[1].lower()
            if ext in INSTRUCTIONAL_EXTENSIONS:
                found.append(os.path.join(root, fname))
    return sorted(found)


def main():
    args = sys.argv[1:]

    if not args or "--help" in args or "-h" in args:
        print(__doc__)
        sys.exit(0)

    dry_run = "--dry-run" in args
    scan_mode = "--scan" in args

    # Remove flags from args
    targets = [a for a in args if not a.startswith("--")]

    contract_text = load_contract()
    chash = contract_hash(contract_text)

    print(f"Contract source: {CONTRACT_PATH}")
    print(f"Contract SHA-256: {chash}")
    print(f"Contract size: {len(contract_text)} bytes")
    if dry_run:
        print("Mode: DRY RUN (no files will be modified)")
    print()

    files_to_process = []

    if scan_mode:
        for target in targets:
            if os.path.isdir(target):
                files_to_process.extend(scan_directory(target))
            else:
                print(f"[WARN] --scan expects directories, skipping: {target}")
    else:
        files_to_process = targets

    if not files_to_process:
        print("[WARN] No files to process.")
        sys.exit(0)

    results = {"DONE": 0, "OK": 0, "SKIP": 0, "ERROR": 0, "DRY": 0}

    for filepath in files_to_process:
        status = append_contract(filepath, contract_text, dry_run=dry_run)
        print(status)
        for key in results:
            if f"[{key}]" in status:
                results[key] += 1
                break

    print()
    print(f"Total: {len(files_to_process)} files")
    print(f"  Appended: {results['DONE']}")
    print(f"  Already OK: {results['OK']}")
    print(f"  Skipped: {results['SKIP']}")
    print(f"  Dry run: {results['DRY']}")
    if results["ERROR"] > 0:
        print(f"  ERRORS (content after contract): {results['ERROR']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
