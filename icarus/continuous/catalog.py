"""Discover passive reading candidates in local snapshots of approved GitHub repositories."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import subprocess

from ..evidence import Stop, need, public_text
from .feeds import SLUG
from ._skillcorpus import check_safety, parse_skill_md, validate_skill

# Search vocabulary only. A match indicates subject matter, never quality or access.
_TOPICS = {
    "reddit": "reddit|subreddit|subreddits",
    "discord": "discord|server moderation|community management|community marketing|community models",
    "listening": "listening|customer research|audience research|voice of customer|social monitoring",
    "patterns": "viral reverse engineering|reverse engineering|video reference analysis|content audit|content patterns",
    "social": "organic social|social content|social strategy|post templates|short form video|reels script|post writer",
    "creator_scout": "creator scouting|creator discovery|influencer|ugc creator|creator vetting",
    "creators": "creator deals|creator program|paid ads creator|influencer|usage rights|rights and disclosure",
    "partnerships": "partnership|partnerships|co marketing|cross promotion|sponsorship|sponsorships|collabs",
    "ad_research": "competitor analysis|ad library|ad research|competitive research|reverse engineer marketing|video reference analysis|creative research",
    "ad_analysis": "ad creative|ad copy|hook system|hook writer|video reference analysis|creative testing",
    "paid": "paid media|paid acquisition|paid ads|ad tracking|meta ads|google ads|advertising|operating check",
    "seo": "seo audit|technical seo|seo technical|search console|canonical|indexing|rankings push|keyword research",
    "search_copy": "seo content|search intent|seo writing|title tags|meta description|on page seo",
    "ai_search": "ai search|ai seo|seo geo|ai visibility|ai citation|ai citations|answer accuracy|generative engine",
    "store_copy": "app store|play store|google play|aso|store listing|store metadata",
    "store_check": "app store|google play|aso|apple specs|store validation|fastlane",
    "localization": "localization|localisation|international seo|translation|multilingual|hreflang",
}
_SLUG = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}"
_DOC = re.compile(rf"(?:{_SLUG}/)*(?:SKILL|references/(?:{_SLUG}/)*{_SLUG})\.md", re.I)
_LICENSE = re.compile(r"licen[cs]e(?:\.(?:txt|md))?", re.I)
_ROOT = Path(__file__).resolve().parents[2]


def _git(root, *args, data=None):
    # Read history directly. No checkout, hooks, worktree edits, filters or lazy fetch.
    try:
        result = subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                                env=dict(PATH=os.environ["PATH"], GIT_ALLOW_PROTOCOL="",
                                         GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                                         GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0"),
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=30, check=True, input=data)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise Stop("Use a local Git snapshot with complete document blobs.") from None
    return result.stdout


def _files(root, rev, pick):
    wanted = set()
    if pick:
        wanted.add(pick.lower())
        for folder in PurePosixPath(pick).parents:
            if folder.name.lower() == "references":
                wanted.add(str(folder.parent / "skill.md").lower())
    files = {}
    size = 0
    for row in _git(root, "ls-tree", "-rlz", rev).split(b"\0"):
        if not row:
            continue
        info, _, raw = row.partition(b"\t")
        path = raw.decode("utf-8", "replace")
        license_file = _LICENSE.fullmatch(path.rsplit("/", 1)[-1])
        if not license_file and (not _DOC.fullmatch(path) or (wanted and path.lower() not in wanted)):
            continue
        mode, _, oid, length = info.split()
        if mode != b"100644" or not 0 < int(length) <= 100_000:
            if license_file:
                return {}
            continue
        size += int(length)
        need(size <= 25_000_000 and len(files) < 5000, "Choose a smaller skill collection.")
        files[path] = oid
    if not files:
        return {}
    data = _git(root, "cat-file", "--batch", data=b"\n".join(files.values()) + b"\n")
    result, pos = {}, 0
    for path, oid in files.items():
        end = data.index(b"\n", pos)
        got, kind, length = data[pos:end].split()
        need(got == oid and kind == b"blob", "Missing source blob.")
        pos = end + 1
        result[path] = data[pos:pos+int(length)]
        pos += int(length) + 1
    return result


def _license(raw):
    # Compare full terms including their end. A permissive-looking header is insufficient.
    text = raw.decode("utf-8-sig", "replace").strip()
    mit = (_ROOT/"references/marketing/LICENSE").read_text(encoding="utf-8")
    terms = "Permission is hereby granted"
    header, _, body = text.partition(terms)
    lines = [line.strip() for line in header.splitlines() if line.strip()]
    if (len(lines) >= 2 and lines[0] == "MIT License"
            and all(line.startswith("Copyright ") for line in lines[1:])
            and body.split() == mit.partition(terms)[2].split()):
        return "MIT"
    apache = (_ROOT/"licenses/SkillCorpus-Apache-2.0.txt").read_text(encoding="utf-8")

    def terms_only(value):
        return re.sub(r"(?m)^[ \t]*Copyright [^\n]+$", "", value).split()

    if terms_only(text) == terms_only(apache):
        return "Apache-2.0"
    return None


def _safe(raw, license_id):
    text = public_text(raw.decode("utf-8"))
    need(text.strip() and "\x00" not in text and not check_safety(text), "Excluded document.")
    for label in re.findall(r"(?im)^[ \t]*(?:SPDX-License-Identifier|license):[ \t]*([^\n]*)", text):
        need(label.strip(" \t\r'\"") == license_id, "Conflicting license.")
    return text


def _documents(repo, root, rev, pick=None):
    files = _files(root, rev, pick)
    licenses = {}
    for path, raw in files.items():
        folder = PurePosixPath(path).parent
        if _LICENSE.fullmatch(PurePosixPath(path).name):
            # Claude SEO uses explicit references to its root license in individual packs.
            pointer = (r"MIT License - see repository root LICENSE file for complete terms\.\s+"
                       r"Copyright \(c\) [0-9]{4} [\w.-]+\s+https://github.com/" + re.escape(repo))
            inherits = (folder != PurePosixPath(".") and
                        re.fullmatch(pointer, raw.decode("utf-8", "replace").strip(), re.I))
            label = "MIT" if inherits else _license(raw)
            licenses[folder] = label if folder not in licenses else None
    license_id = licenses.get(PurePosixPath("."))
    if not license_id:
        return
    packs = {}
    for path, raw in sorted(files.items(), key=lambda x: PurePosixPath(x[0]).name.lower() != "skill.md"):
        p = PurePosixPath(path)
        if not _DOC.fullmatch(path) or any(licenses.get(f, license_id) != license_id for f in p.parents):
            continue
        try:
            text = _safe(raw, license_id)
            if p.name.lower() == "skill.md":
                meta, body = parse_skill_md(text)
                validate_skill(meta, body)
                need(meta.get("license", license_id) == license_id, "Conflicting license.")
                name, summary = meta["name"], meta["description"][:800]
                packs[p.parent] = name
            else:
                # Only include attached references with a valid parent skill.
                folder = next((f.parent for f in p.parents if f.name.lower() == "references"), None)
                if folder not in packs:
                    continue
                name = packs[folder] + "/" + p.stem
                summary = text.split("\n", 1)[0][:160]
            record = public_text(dict(id=sha256(raw).hexdigest(), name=name, license=license_id,
                                      url=f"https://github.com/{repo}/blob/{rev}/{path}", tracks=[]))
        except (ValueError, Stop):
            continue
        yield record, summary, text


def _query(track):
    return " OR ".join(f'"{phrase}"' for phrase in _TOPICS[track].split("|"))


def scan(roots):
    """Return matching, content-deduplicated candidates. Keep raw text outside the index."""
    candidates = {}
    for repo, root in sorted(roots.items()):
        need(isinstance(repo, str) and SLUG.fullmatch(repo), "Use an approved GitHub owner/repository.")
        need(not _git(root, "rev-parse", "--show-prefix").strip(), "Use a repository root.")
        rev = _git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        for record, summary, _ in _documents(repo, root, rev):
            candidates.setdefault(record["id"], (record, summary))

    return _matches(list(candidates.values()))


def _matches(rows):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(label, summary, tokenize='unicode61')")
        db.executemany("INSERT INTO docs VALUES (?, ?)", ((r["name"], s) for r, s in rows))
        for track in _TOPICS:
            for (idx,) in db.execute("SELECT rowid FROM docs WHERE docs MATCH ?", (_query(track),)):
                rows[idx-1][0]["tracks"].append(track)
    return [r for r, _ in rows if r["tracks"]]


def ranked(records, track):
    """Rank title hits ahead of summary-only hits. Preserve ties in stable URL order."""
    need(track in _TOPICS, "Choose a specialist assignment.")
    options = sorted((r for r in records if track in r["tracks"]), key=lambda r: r["url"])
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE docs USING fts5(label, tokenize='unicode61')")
        db.executemany("INSERT INTO docs VALUES (?)", ((r["name"],) for r in options))
        hits = [i-1 for (i,) in db.execute(
            "SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY rank, rowid", (_query(track),))]
    selected = set(hits)
    return [options[i] for i in hits] + [r for i, r in enumerate(options) if i not in selected]


def text_for(record, roots):
    """Recover only an explicitly reviewed version at its pinned public commit."""
    need(isinstance(record, dict) and all(isinstance(record.get(k), str)
         for k in ("name", "url", "id", "license")), "Use a catalog entry.")
    url = record["url"]
    parts = url.removeprefix("https://github.com/").split("/", 4)
    need(len(parts) == 5 and parts[2] == "blob" and re.fullmatch("[a-f0-9]{40}", parts[3]),
         "Use a commit-pinned document.")
    repo, revision, path = "/".join(parts[:2]), parts[3], parts[4]
    need(repo in roots and SLUG.fullmatch(repo) and _DOC.fullmatch(path), "Unknown reading source.")
    for item, summary, text in _documents(repo, roots[repo], revision, path):
        if item["url"] == url and all(item[k] == record[k] for k in ("id", "name", "license")):
            _matches([(item, summary)])
            tracks = record.get("tracks")
            need(isinstance(tracks, list) and tracks and all(t in item["tracks"] for t in tracks),
                 "The document does not match this assignment.")
            return text
    raise Stop("No reviewed document matches this revision and digest.")
