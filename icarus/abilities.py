"""Find and review portable methods. Only approved plain text enters a worker.

Search sends only an explicit public query. Remote imports read a pinned GitHub
blob, never the code around it. Inspection is for a human, outside agent prompts.
A local import is byte-pinned but cannot establish its claimed remote origin.
"""

import argparse
from base64 import b64decode
from hashlib import sha1, sha256
from http.client import HTTPException, HTTPSConnection
import json
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlencode

from .evidence import Stop, digest, need, nonempty, public_text, read, valid_url
from .runner import locked, put


# Short original methods adapted from the linked primary sources.
_METHODS = (
    ("audience-interview", "Discover existing behaviour",
     "Ask about the last specific occasion, what triggered it, what the person tried and where "
     "that failed. Separate actual behaviour from a prediction or a compliment. Avoid pitching.",
     "https://www.ycombinator.com/blog/startup-school-week-1-recap-kevin-hale-and-eric-migicovsky/"),
    ("experiment-design", "Design a falsifiable experiment",
     "State one change, who could be affected and a measurable prediction. Fix the comparison, "
     "assignment unit, success metric, downside guardrail and data quality check before running. "
     "Check sample adequacy before claiming a lift.",
     "https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/"),
    ("campaign-attribution", "Trace an acquisition source",
     "Use consistent lowercase source, medium and campaign labels. Give each creative a unique "
     "content label. Test whether labels survive the journey to the outcome. Do not infer causal "
     "lift from a tagged visit.",
     "https://support.google.com/analytics/answer/10917952?hl=en"),
    ("creative-testing", "Isolate the effect of a creative change",
     "Produce two complete variants that differ in one meaningful element. Keep other settings "
     "constant and plan non-overlapping, comparable groups. Specify the outcome and flag any "
     "exposure imbalance before choosing a winner.",
     "https://ads.tiktok.com/resources/help/article/split-testing"),
    ("conversion-diagnosis", "Locate where people drop out",
     "Define entry, a sequence of observable actions and a conversion window. Deduplicate people, "
     "count each completed step within that window and compare losses between steps. Check "
     "instrumentation and exclude incomplete observation windows from final rate claims.",
     "https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-how-amplitude-computes-conversions"),
)

_HEX = r"[0-9a-f]{40}"
_SLUG = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*"
_REPO = r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9._-]*"
_LIMIT = 128 * 1024


def _method(key, title, instruction, source, version):
    need(nonempty(key) and len(key) <= 64 and re.fullmatch(_SLUG, key), "Use a lowercase slug.")
    for text, limit in ((title, 100), (instruction, 1200)):
        need(nonempty(text) and text.isprintable() and len(text) <= limit and
             not any(marker in text for marker in ('`', '<', '>', '$(', '://')),
             "Use a short, plain sentence. Put commands and links outside the operating method.")
    need(valid_url(source).startswith("https://"), "Provide an HTTPS source.")
    item = public_text(dict(id=key, title=title, instruction=instruction, source=source, version=version))
    return dict(item, digest=digest(item))


def _folder(root):
    return Path(root) / "private" / "abilities"


def catalog(root):
    """The sole interface to worker instructions. Never visit the quarantine here."""
    items = [_method(*m, "1") for m in _METHODS]
    path = _folder(root) / "approved.json"
    if path.exists():
        extra = read(path)
        need(isinstance(extra, list), "Invalid approval register.")
        for entry in extra:
            need(isinstance(entry, dict) and entry.keys() == items[0].keys() and
                 isinstance(entry["version"], str) and
                 re.fullmatch(r"(github|local)-[0-9a-f]{64}", entry["version"]),
                 "Invalid approval record.")
            expected = _method(*(entry[k] for k in ("id", "title", "instruction", "source", "version")))
            need(entry == expected and all(x["id"] != entry["id"] for x in items),
                 "Changed or duplicate approval. Recheck the method.")
            items.append(entry)
    return items


def _get(path):
    # No shell, credentials, redirects or caller-provided host.
    conn = HTTPSConnection("api.github.com", timeout=12)
    try:
        conn.request("GET", "/" + path, headers={"User-Agent": "Icarus-method-review",
                                                "Accept": "application/vnd.github+json"})
        response = conn.getresponse()
        need(response.status == 200, f"GitHub returned HTTP {response.status}. Check public access or rate limits.")
        data = response.read(8_000_001)
        need(len(data) <= 8_000_000, "Repository response too large. Use a reviewed local file.")
        return json.loads(data)
    except (HTTPException, OSError, ValueError) as exc:
        raise Stop("Cannot read public GitHub data. Check access or stage a local file.") from exc
    finally:
        conn.close()


def search(term):
    """Find public repositories mentioning SKILL.md. Results are leads only."""
    need(nonempty(term) and len(term) <= 120, "Use a short public search phrase.")
    query = urlencode(dict(q=public_text(term) + ' "SKILL.md" in:readme is:public', per_page=10))
    return [item["full_name"] for item in _get("search/repositories?" + query)["items"]
            if re.fullmatch(_REPO, item["full_name"])]


def _tree(repo, ref):
    need(re.fullmatch(_REPO, repo) and re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9._/-]{0,200}", ref)
         and ".." not in ref, "Use owner/repository and a branch, tag or commit.")
    base = "repos/" + repo
    commit = _get(base + "/commits/" + quote(ref, safe=""))
    pin, tree = commit["sha"], commit["commit"]["tree"]["sha"]
    need(re.fullmatch(_HEX, pin) and re.fullmatch(_HEX, tree) and
         (not re.fullmatch(_HEX, ref) or ref == pin), "Unexpected commit.")
    result = _get(base + "/git/trees/" + tree + "?recursive=1")
    need(result["sha"] == tree and result["truncated"] is False, "Incomplete repository tree.")
    return pin, {f["path"]: f for f in result["tree"] if f["type"] == "blob"}


def _url(repo, pin, path):
    return f"https://github.com/{repo}/blob/{pin}/{quote(path, safe='/')}"


def discover(repo, ref="HEAD"):
    pin, files = _tree(repo, ref)
    return sorted(_url(repo, pin, path) for path, detail in files.items()
                  if path.split("/")[-1] == "SKILL.md" and detail["mode"] in ("100644", "100755"))


def _github(source):
    match = re.fullmatch(rf"https://github.com/({_REPO})/blob/([^/?#]+)/((?:[^?#]*/)?SKILL\.md)", source)
    need(match, "Use a public github.com owner/repo/blob/REF/path/SKILL.md URL.")
    repo, ref, path = map(unquote, match.groups())
    need(path.isprintable() and "\\" not in path and not {"", ".", ".."}.intersection(path.split("/")),
         "Invalid repository path.")
    pin, files = _tree(repo, ref)
    entry = files.get(path, {})
    need(entry.get("mode") in ("100644", "100755") and entry["size"] <= _LIMIT and
         re.fullmatch(_HEX, entry["sha"]), "Expected an ordinary SKILL.md up to 128 KiB.")
    blob = _get(f"repos/{repo}/git/blobs/{entry['sha']}")
    need(blob["encoding"] == "base64", "Unexpected GitHub data.")
    raw = b64decode(blob["content"].replace("\n", ""), validate=True)
    git_id = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    need(len(raw) == entry["size"] and git_id == entry["sha"], "Git blob mismatch.")
    prefix = path[:-len("SKILL.md")]
    scripts = sorted(p for p, f in files.items() if p.startswith(prefix) and (
        p.startswith(prefix + "scripts/") or f["mode"] == "100755" or
        p.endswith((".sh", ".py", ".js", ".mjs", ".ps1", ".rb", ".ts"))))
    return _url(repo, pin, path), raw, scripts


def stage(root, source, file=None):
    """Store inert text. The only downloaded file is the selected Markdown blob."""
    need(valid_url(source).startswith("https://") and len(source) <= 1024, "Use a public HTTPS source.")
    if file is None:
        source, raw, scripts = _github(source)
    else:
        path = Path(file)
        need(path.is_file() and not path.is_symlink() and path.stat().st_size <= _LIMIT,
             "Choose a regular local text file up to 128 KiB.")
        raw, scripts = path.read_bytes(), None
    text = raw.decode("utf-8")
    need(nonempty(text) and "\0" not in text and len(raw) <= _LIMIT, "Expected nonempty UTF-8 text.")
    key = sha256(raw).hexdigest()
    note = dict(origin="github" if file is None else "local", source=source, sha256=key,
                scripts=scripts, text=text)
    folder = _folder(root) / "quarantine"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with locked(folder):
        path = folder / (key + ".json")
        entry = dict(note, integrity=digest(note))
        need(not path.exists() or read(path) == entry, "Same bytes already staged from a different source.")
        put(path, entry)
    return {k:v for k,v in note.items() if k != "text"}


def inspect(root, key):
    need(re.fullmatch(r"[0-9a-f]{64}", key), "Use the full SHA-256 from stage.")
    path = _folder(root) / "quarantine" / (key + ".json")
    need(path.is_file() and not path.is_symlink(), "No matching staged file.")
    note = read(path)
    need(note.pop("integrity") == digest(note) and key == note["sha256"] ==
         sha256(note["text"].encode("utf-8")).hexdigest(), "Staged data changed. Review again.")
    return note


def approve(root, key, slug, title, instruction):
    """Explicit operator review. No source content becomes a prompt automatically."""
    note = inspect(root, key)
    need(instruction.strip() not in note["text"], "Distill an original procedure after review.")
    row = _method(slug, title, instruction, note["source"], note["origin"] + "-" + key)
    folder = _folder(root)
    with locked(folder):
        items = catalog(root)
        need(all(i["id"] != slug for i in items), "ID in use. Revoke it before replacement.")
        put(folder / "approved.json", items[len(_METHODS):] + [row])
    return row


def revoke(root, slug):
    folder = _folder(root)
    need(folder.is_dir(), "No local approvals.")
    with locked(folder):
        extra = catalog(root)[len(_METHODS):]
        need(any(i["id"] == slug for i in extra), "No such local approval.")
        put(folder / "approved.json", [i for i in extra if i["id"] != slug])


def main(argv=None, root=Path(__file__).resolve().parents[1]):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("list").add_argument("term", nargs="?", default="")
    subs.add_parser("search").add_argument("public_query")
    find = subs.add_parser("discover")
    find.add_argument("repo")
    find.add_argument("--ref", default="HEAD")
    add = subs.add_parser("stage")
    add.add_argument("source")
    add.add_argument("--file", help="Assert provenance locally instead of downloading from GitHub.")
    subs.add_parser("inspect").add_argument("sha256")
    review = subs.add_parser("approve", help="Owner only. Review the origin, license and method first.")
    review.add_argument("sha256")
    for field in ("id", "title", "instruction"):
        review.add_argument("--" + field, required=True)
    subs.add_parser("revoke").add_argument("id")
    args = parser.parse_args(argv)
    if args.action == "list":
        result = [m for m in catalog(root) if args.term.casefold() in " ".join(m.values()).casefold()]
    elif args.action == "search":
        result = search(args.public_query)
    elif args.action == "discover":
        result = discover(args.repo, args.ref)
    elif args.action == "stage":
        result = stage(root, args.source, args.file)
    elif args.action == "inspect":
        result = inspect(root, args.sha256)
    elif args.action == "approve":
        result = approve(root, args.sha256, args.id, args.title, args.instruction)
    else:
        revoke(root, args.id)
        result = {"revoked": args.id}
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    try:
        main()
    except Stop as exc:
        raise SystemExit(str(exc))
    except (KeyError, ValueError, OSError, TypeError, HTTPException):
        raise SystemExit("Cannot process the selected data. Check the file, encoding and repository.")
