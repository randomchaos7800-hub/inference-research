"""Shared result identities and judge input fingerprints."""
import hashlib
import json
from pathlib import Path


def identity(row):
    return row["cell"], row["scenario"], row["seed"]


def unique_rows(rows):
    seen = set()
    for row in rows:
        key = identity(row)
        if key in seen:
            raise ValueError(f"duplicate run identity: {key}")
        seen.add(key)
        yield row


def key_path(root, retest=False):
    root = Path(root)
    return root / ("retest/KEY-retest-do-not-show-judges.json" if retest else "KEY-do-not-show-judges.json")


def fingerprint_inputs(packet, code_map, instructions, soul):
    return hashlib.sha256(json.dumps([packet, code_map, instructions, soul]).encode()).hexdigest()


def fingerprint(root, scenario, retest, soul):
    root = Path(root)
    packet_dir = root / "retest" if retest else root
    return fingerprint_inputs((packet_dir / f"{scenario}.md").read_text(), key_path(root, retest).read_text(),
                              (root / "INSTRUCTIONS.md").read_text(), soul)
