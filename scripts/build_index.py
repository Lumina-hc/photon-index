#!/usr/bin/env python3
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG_DIR = os.path.join(ROOT, "packages")
INDEX = os.path.join(ROOT, "index.json")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
REPO_RE = re.compile(r"^(github:|https://|git@)")
ALLOWED = {"name", "repo", "ref", "version", "description", "tags", "license", "authors", "commit", "pinned"}


def fail(msg):
    print("build_index: " + msg, file=sys.stderr)


def validate(entry, fname):
    errs = []
    if not isinstance(entry, dict):
        return ["entry is not an object"]
    for k in entry:
        if k not in ALLOWED:
            errs.append("unknown field %r" % k)
    name = entry.get("name")
    if not isinstance(name, str) or not NAME_RE.match(name):
        errs.append("invalid or missing name")
    elif fname and name + ".json" != fname:
        errs.append("file name %s does not match package name %s" % (fname, name))
    repo = entry.get("repo")
    if not isinstance(repo, str) or not REPO_RE.match(repo):
        errs.append("invalid or missing repo")
    if "tags" in entry and not (isinstance(entry["tags"], list) and all(isinstance(t, str) for t in entry["tags"])):
        errs.append("tags must be a list of strings")
    if "authors" in entry and not (isinstance(entry["authors"], list) and all(isinstance(t, str) for t in entry["authors"])):
        errs.append("authors must be a list of strings")
    for k in ("ref", "version", "description", "license", "commit"):
        if k in entry and not isinstance(entry[k], str):
            errs.append("%s must be a string" % k)
    if "pinned" in entry and not isinstance(entry["pinned"], bool):
        errs.append("pinned must be a boolean")
    if not entry.get("ref") and not entry.get("version"):
        errs.append("one of ref or version is required")
    return errs


def load_packages():
    pkgs = []
    seen = {}
    if not os.path.isdir(PKG_DIR):
        return [], {}
    for fname in sorted(os.listdir(PKG_DIR)):
        if not fname.endswith(".json"):
            continue
        path = os.path.join(PKG_DIR, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                entry = json.load(f)
        except Exception as e:
            fail("%s: invalid json: %s" % (fname, e))
            continue
        pkgs.append((fname, entry))
        if isinstance(entry, dict) and isinstance(entry.get("name"), str):
            seen.setdefault(entry["name"], []).append(fname)
    return pkgs, seen


def main():
    check = "--check" in sys.argv[1:]
    pkgs, seen = load_packages()
    bad = 0
    for name, files in seen.items():
        if len(files) > 1:
            fail("duplicate package name %r in %s" % (name, ", ".join(files)))
            bad += 1
    entries = []
    for fname, entry in pkgs:
        errs = validate(entry, fname)
        if errs:
            bad += 1
            for e in errs:
                fail("%s: %s" % (fname, e))
            continue
        out = {k: entry[k] for k in ("name", "repo", "ref", "version", "description", "tags", "license", "authors", "commit") if k in entry}
        entries.append(out)
    if bad:
        fail("%d error(s), aborting" % bad)
        sys.exit(1)
    entries.sort(key=lambda e: e["name"])
    old_obj = {}
    if os.path.exists(INDEX):
        try:
            with open(INDEX, "r", encoding="utf-8") as f:
                old_obj = json.load(f)
        except Exception:
            old_obj = {}
    stamp = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    if isinstance(old_obj, dict) and old_obj.get("packages") == entries and old_obj.get("updated_at"):
        stamp = old_obj["updated_at"]
    index = {
        "updated_at": stamp,
        "packages": entries,
    }
    text = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    if check:
        if not isinstance(old_obj, dict) or old_obj.get("packages") != entries:
            fail("index.json is out of date with packages/ (run python scripts/build_index.py)")
            sys.exit(1)
        print("build_index: ok (%d package(s))" % len(entries))
        return
    with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("build_index: wrote index.json with %d package(s)" % len(entries))


if __name__ == "__main__":
    main()