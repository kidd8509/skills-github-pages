#!/usr/bin/env python3
"""Publish blog.stoepfarm.cn from this working tree.

Why this exists
---------------
On this machine the git smart-HTTP protocol to github.com is unreliable
(timeouts and "empty reply from server"), while the REST API answers in
milliseconds. So the default path here does not use `git push`: it stages and
commits locally, then builds a commit on the remote through the Git Data API
on top of the current remote HEAD. The remote history stays linear, and the
local branch is re-synced afterwards.

    python3 _authoring/publish.py -m "what changed"
    python3 _authoring/publish.py -m "what changed" --dry-run
    python3 _authoring/publish.py -m "what changed" --git     # plain git push
    python3 _authoring/publish.py -m "what changed" --no-sync # keep local commits

Exit codes: 0 published (or nothing to do), 1 failure.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

OWNER = "kidd8509"
REPO = "skills-github-pages"
BRANCH = "main"
API = "https://api.github.com"
SITE = "https://blog.stoepfarm.cn/"
ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def run(args, check=True, capture=True):
    r = subprocess.run(
        args, cwd=ROOT, text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if check and r.returncode != 0:
        sys.exit("! %s\n%s%s" % (" ".join(args), r.stdout or "", r.stderr or ""))
    return r


def token() -> str:
    return run(["gh", "auth", "token"]).stdout.strip()


def api(method, path, data=None, tok=None, tries=3, timeout=90):
    body = json.dumps(data).encode() if data is not None else None
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(API + path, method=method, data=body, headers={
            "Authorization": "Bearer " + tok,
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "stoepfarm-publish",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            detail = e.read().decode()[:300]
            if e.code in (502, 503, 504) and attempt < tries - 1:
                time.sleep(2)
                continue
            sys.exit("! HTTP %s %s %s\n%s" % (e.code, method, path, detail))
        except Exception as e:                    # network hiccup
            last = e
            if attempt < tries - 1:
                time.sleep(2)
                continue
            sys.exit("! network error on %s: %s" % (path, last))


def blob_sha(data: bytes) -> str:
    h = hashlib.sha1()
    h.update(b"blob %d\0" % len(data))
    h.update(data)
    return h.hexdigest()


def local_files():
    """path -> (mode, bytes) for every tracked file."""
    out = run(["git", "ls-files", "-sz"]).stdout
    files = {}
    for entry in out.split("\0"):
        if not entry:
            continue
        meta, path = entry.split("\t", 1)
        mode = meta.split()[0]
        files[path] = (mode, (ROOT / path).read_bytes())
    return files


def remote_tree(tok, tree_sha):
    data = api("GET", "/repos/%s/%s/git/trees/%s?recursive=1" % (OWNER, REPO, tree_sha), tok=tok)
    if data.get("truncated"):
        sys.exit("! remote tree is truncated; refusing to diff")
    return {e["path"]: e["sha"] for e in data["tree"] if e["type"] == "blob"}


# --------------------------------------------------------------------------
# publish paths
# --------------------------------------------------------------------------
def publish_api(message, dry_run, no_wait):
    tok = token()
    head = api("GET", "/repos/%s/%s/git/ref/heads/%s" % (OWNER, REPO, BRANCH), tok=tok)["object"]["sha"]
    base = api("GET", "/repos/%s/%s/git/commits/%s" % (OWNER, REPO, head), tok=tok)["tree"]["sha"]
    remote = remote_tree(tok, base)
    local = local_files()

    changed, removed = [], []
    for path, (mode, data) in local.items():
        if remote.get(path) != blob_sha(data):
            changed.append((path, mode, data))
    for path in remote:
        if path not in local:
            removed.append(path)

    if not changed and not removed:
        print("nothing to publish — remote tree already matches this working tree")
        return head

    print("remote head %s | %d changed, %d removed" % (head[:8], len(changed), len(removed)))
    for path, _, _ in changed:
        print("  ~ %s" % path)
    for path in removed:
        print("  - %s" % path)

    if dry_run:
        print("\n[dry run] nothing uploaded")
        return None

    entries = []
    for path, mode, data in changed:
        blob = api("POST", "/repos/%s/%s/git/blobs" % (OWNER, REPO), {
            "content": base64.b64encode(data).decode(), "encoding": "base64",
        }, tok=tok)
        entries.append({"path": path, "mode": mode, "type": "blob", "sha": blob["sha"]})
    for path in removed:
        entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})

    tree = api("POST", "/repos/%s/%s/git/trees" % (OWNER, REPO),
               {"base_tree": base, "tree": entries}, tok=tok)
    commit = api("POST", "/repos/%s/%s/git/commits" % (OWNER, REPO),
                 {"message": message, "tree": tree["sha"], "parents": [head]}, tok=tok)
    api("PATCH", "/repos/%s/%s/git/refs/heads/%s" % (OWNER, REPO, BRANCH),
        {"sha": commit["sha"], "force": False}, tok=tok)
    print("published %s" % commit["sha"])

    if not no_wait:
        wait_build(tok, commit["sha"])
    return commit["sha"]


def wait_build(tok, sha, timeout=600):
    print("waiting for the Pages build ...")
    started = time.time()
    while time.time() - started < timeout:
        builds = api("GET", "/repos/%s/%s/pages/builds?per_page=5" % (OWNER, REPO), tok=tok)
        for b in builds:
            if b.get("commit") == sha:
                if b["status"] in ("built", "errored"):
                    print("build %s (%s)" % (b["status"], b.get("created_at", "")))
                    return b
        time.sleep(10)
    print("build not observed within %ds — check Settings → Pages" % timeout)
    return None


def publish_git(message, dry_run):
    """Plain git push. Only works when local history is a fast-forward."""
    for attempt in range(3):
        r = run(["git", "-c", "http.version=HTTP/1.1", "fetch", "origin", BRANCH], check=False)
        if r.returncode == 0:
            break
        print("fetch failed (attempt %d), retrying ..." % (attempt + 1))
        time.sleep(3)
    else:
        sys.exit("! cannot reach github.com over git; use the API mode (drop --git)")

    ahead = run(["git", "rev-list", "--count", "origin/%s..HEAD" % BRANCH]).stdout.strip()
    behind = run(["git", "rev-list", "--count", "HEAD..origin/%s" % BRANCH]).stdout.strip()
    print("local ahead %s, behind %s" % (ahead, behind))
    if dry_run:
        print("[dry run] would run: git push origin %s" % BRANCH)
        return
    if behind != "0":
        sys.exit("! local branch has diverged from origin (behind %s); use the API mode" % behind)
    r = run(["git", "-c", "http.version=HTTP/1.1", "push", "origin", BRANCH], check=False)
    if r.returncode != 0:
        sys.exit("! git push failed:\n%s%s\nUse the API mode (drop --git)." % (r.stdout, r.stderr))
    print("pushed")


def sync_local():
    for attempt in range(3):
        r = run(["git", "-c", "http.version=HTTP/1.1", "fetch", "origin", BRANCH], check=False)
        if r.returncode == 0:
            run(["git", "reset", "--hard", "origin/%s" % BRANCH])
            print("local branch re-synced to origin/%s (%s)" %
                  (BRANCH, run(["git", "rev-parse", "--short", "HEAD"]).stdout.strip()))
            return
        time.sleep(3)
    print("note: could not fetch to re-sync; local history left untouched")


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Publish the blog to GitHub.")
    ap.add_argument("-m", "--message", help="commit message")
    ap.add_argument("--dry-run", action="store_true", help="show what would change")
    ap.add_argument("--git", action="store_true", help="use git push instead of the API")
    ap.add_argument("--no-sync", action="store_true", help="do not reset local branch afterwards")
    ap.add_argument("--no-wait", action="store_true", help="do not wait for the Pages build")
    a = ap.parse_args()

    run(["git", "add", "-A"])
    staged = run(["git", "diff", "--cached", "--quiet"], check=False).returncode != 0
    if staged:
        if not a.message:
            sys.exit("! there are staged changes; pass -m \"message\"")
        if a.dry_run:
            print("[dry run] staged changes:\n%s" % run(["git", "diff", "--cached", "--stat"]).stdout)
        else:
            run(["git", "commit", "-m", a.message])
            print("committed locally: %s" % run(["git", "rev-parse", "--short", "HEAD"]).stdout.strip())

    if a.git:
        publish_git(a.message, a.dry_run)
    else:
        sha = publish_api(a.message or "publish", a.dry_run, a.no_wait)
        if sha and not a.dry_run and not a.no_sync:
            sync_local()

    if not a.dry_run:
        print("live: %s" % SITE)


if __name__ == "__main__":
    main()
