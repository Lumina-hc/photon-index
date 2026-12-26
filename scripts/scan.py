#!/usr/bin/env python3
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("PHOTON_GITHUB_API", "https://api.github.com").rstrip("/")
RAW = os.environ.get("PHOTON_RAW_BASE", "https://raw.githubusercontent.com").rstrip("/")
TOPIC = os.environ.get("PHOTON_TOPIC", "luminalang-package")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GITHUB_SEARCH_TOKEN") or ""
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG_DIR = os.path.join(ROOT, "packages")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
MAX_PAGES = int(os.environ.get("PHOTON_SCAN_PAGES", "3"))


def req(url, accept="application/vnd.github+json"):
    headers = {"User-Agent": "photon-index-scanner/1.0", "Accept": accept}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    r = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            reset = e.headers.get("X-RateLimit-Reset")
            if reset and reset.isdigit():
                wait = max(0, min(60, int(reset) - int(time.time())))
                if wait:
                    time.sleep(wait)
        raise


def api_json(url):
    body, _ = req(url)
    return json.loads(body.decode("utf-8"))


def raw_text(url):
    try:
        body, _ = req(url, accept="*/*")
        return body.decode("utf-8", "replace")
    except urllib.error.HTTPError:
        return None
    except Exception:
        return None


def search_repos():
    q = urllib.parse.quote("topic:" + TOPIC + " fork:false")
    out = []
    for page in range(1, MAX_PAGES + 1):
        url = API + "/search/repositories?q=" + q + "&per_page=100&page=%d" % page
        try:
            data = api_json(url)
        except Exception as e:
            print("scan: search failed: %s" % e, file=sys.stderr)
            break
        items = data.get("items") or []
        out.extend(items)
        if len(items) < 100:
            break
        time.sleep(2)
    return out


def latest_tag(full):
    try:
        tags = api_json(API + "/repos/" + full + "/tags?per_page=1")
    except Exception as e:
        print("scan: tags failed for %s: %s" % (full, e), file=sys.stderr)
        return None, ""
    if not tags:
        return None, ""
    return tags[0]["name"], tags[0]["commit"]["sha"]


def parse_toml(text):
    try:
        import tomllib
    except ImportError:
        print("scan: python 3.11+ required for tomllib", file=sys.stderr)
        sys.exit(2)
    try:
        data = tomllib.loads(text)
    except Exception:
        return {}
    pkg = data.get("package")
    return pkg if isinstance(pkg, dict) else {}


def clean_list(v):
    if not isinstance(v, list):
        return []
    seen = []
    for x in v:
        s = str(x).strip()
        if s and s not in seen:
            seen.append(s)
    return seen


def scan_repo(repo):
    full = repo.get("full_name") or ""
    branch = repo.get("default_branch") or "main"
    if not full:
        return None
    toml = raw_text("%s/%s/%s/lumina.toml" % (RAW, full, branch))
    if not toml:
        return None
    pkg = parse_toml(toml)
    name = str(pkg.get("name", "")).strip()
    if not name or not NAME_RE.match(name):
        print("scan: skip %s (bad or missing name)" % full, file=sys.stderr)
        return None
    tag, sha = latest_tag(full)
    if not tag:
        print("scan: skip %s (no tags yet)" % full, file=sys.stderr)
        return None
    version = str(pkg.get("version", "")).strip() or tag.lstrip("v")
    tags = clean_list(pkg.get("tags")) + [t for t in clean_list(pkg.get("keywords")) if t not in clean_list(pkg.get("tags"))]
    entry = {
        "name": name,
        "repo": "github:" + full,
        "ref": tag,
        "version": version,
        "description": str(pkg.get("description", "")).strip(),
        "tags": tags,
        "license": str(pkg.get("license", "")).strip(),
        "authors": clean_list(pkg.get("authors")),
        "commit": sha,
    }
    entry = {k: v for k, v in entry.items() if v not in ("", [], None)}
    return entry


def load_entry(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def write_entry(entry):
    os.makedirs(PKG_DIR, exist_ok=True)
    path = os.path.join(PKG_DIR, entry["name"] + ".json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(entry, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    repos = search_repos()
    added = updated = skipped = 0
    for repo in repos:
        entry = scan_repo(repo)
        if not entry:
            skipped += 1
            continue
        path = os.path.join(PKG_DIR, entry["name"] + ".json")
        old = load_entry(path) if os.path.exists(path) else None
        if old and old.get("pinned"):
            skipped += 1
            continue
        if old == entry:
            continue
        if old is None:
            added += 1
        else:
            updated += 1
        write_entry(entry)
    print("scan: %d repo(s), %d added, %d updated, %d skipped" % (len(repos), added, updated, skipped))


if __name__ == "__main__":
    main()