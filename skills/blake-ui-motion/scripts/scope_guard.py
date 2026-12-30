#!/usr/bin/env python3
"""Compare protected files or uniquely anchored regions before delivering a local UI correction.

Usage: python scope_guard.py BASELINE CANDIDATE manifest.json
Manifest: {"protect":[{"path":"src/a.js"}, {"path":"src/b.js","start":"function stable(","end":"function changed(","name":"stable"}]}
The region includes start and excludes end. Missing/ambiguous markers fail closed.
Use git diff for normal scope review; this check is optional for fragile shared files.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

def part(root, item):
    p = (root / item["path"]).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():
        raise ValueError("Missing or out-of-root file: " + item["path"])
    content = p.read_bytes().replace(b"\r\n", b"\n")
    if "start" not in item and "end" not in item:
        return content
    if not item.get("start") or not item.get("end"):
        raise ValueError("Both start and end markers required")
    a, z = item["start"].encode(), item["end"].encode()
    if content.count(a) != 1 or content.count(z) != 1:
        raise ValueError("Missing or ambiguous marker: " + item["path"])
    start, end = content.index(a), content.index(z)
    if start >= end:
        raise ValueError("Reversed markers: " + item["path"])
    return content[start:end]

def check(baseline, candidate, manifest):
    items = manifest.get("protect")
    if not isinstance(items, list) or not items:
        raise ValueError("Manifest must have nonempty protect list")
    results = []
    for item in items:
        left, right = part(baseline, item), part(candidate, item)
        results.append({"name": item.get("name", item["path"]), "unchanged": left == right,
                        "baseline_sha256": hashlib.sha256(left).hexdigest(),
                        "candidate_sha256": hashlib.sha256(right).hexdigest()})
    return results

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path); p.add_argument("candidate", type=Path)
    p.add_argument("manifest", type=Path)
    a = p.parse_args()
    try:
        results = check(a.baseline, a.candidate, json.loads(a.manifest.read_text("utf-8")))
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0 if all(x["unchanged"] for x in results) else 1
    except (ValueError, OSError, KeyError, TypeError) as e:
        print(str(e), file=sys.stderr); return 2

if __name__ == "__main__":
    sys.exit(main())
