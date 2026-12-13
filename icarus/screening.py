"""Compare local cuts offline. Share only reviewer/ after checking the goal,
footage, sound and embedded metadata for identifying details. Clips are copied
unchanged. Keep the original directory and key private until all reviews are in.
"""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
import secrets
import shutil
from string import ascii_uppercase

from .evidence import Stop, digest, encode, need, nonempty, public_text
from .model import TEXT, array, record, validate


_MANIFEST = record(goal=TEXT, cuts=array(record(name=TEXT, path=TEXT)))
_PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src 'self' file:;
 style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>Screening room</title>
<style>
*{box-sizing:border-box;min-width:0}
body{margin:auto;max-width:65rem;padding:2rem 5vw 4rem;background:#f8f5ec;color:#24241f;
 font:1rem/1.5 system-ui,sans-serif;overflow-wrap:anywhere}
h1,h2{font:normal 2rem/1.1 Georgia,serif;margin:.6rem 0}
h1{font-size:clamp(2rem,5vw,3.4rem)}
strong{color:#a83220;letter-spacing:.12em;font-size:.8rem}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,20rem),1fr));gap:1.6rem}
section,footer{border-top:2px solid;padding:.6rem 0}
video{width:100%;height:clamp(13rem,48vh,34rem);background:#161613;display:block}
label{display:block;font-weight:600;margin:.8rem 0}
textarea,select,button{display:block;font:inherit;border-radius:.3rem;padding:.7rem;
 margin-top:.35rem;border:1px solid #777469;background:#fffdf7;color:inherit}
textarea{width:100%;font-weight:400;resize:vertical}
button{background:#a83220;color:white;cursor:pointer;border:0}
:focus-visible{outline:3px solid #205982;outline-offset:3px}
</style>
<strong>SCREENING ROOM</strong>
<h1>@goal</h1>
<p>Watch every cut on your own. Note a specific moment that drew you in or lost you.</p>
<form autocomplete="off"><main>@cuts</main>
<footer><h2>Your decision</h2>
<label>Which cut would you use?
<select name="pick" required><option value="">Choose a cut</option>@choices
<option value="reject">Reject all</option></select></label>
<label>Why does that best serve the goal?<textarea name="reason" required rows="3"></textarea></label>
<p>Nothing is sent or saved automatically. Return only your completed judge.json.</p>
<button>Download judge.json</button>
<noscript>Fill in review.json by hand and save as judge.json. For no winner enter “reject”.</noscript>
</footer></form>
<script>
const form = document.querySelector("form");
for (const clip of document.querySelectorAll("video")) {
  clip.onplay = () => document.querySelectorAll("video").forEach(v => {if (v !== clip) v.pause()});
}
form.onsubmit = event => {
  event.preventDefault();
  for (const field of form.querySelectorAll("textarea")) {
    field.value = field.value.trim();
    if (!field.reportValidity()) return;
  }
  const {pick, reason, ...observations} = Object.fromEntries(new FormData(form));
  const review = {binding:"@binding", pick, reason, observations};
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(review, null, 2)], {type:"application/json"}));
  link.download = "judge.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
};
</script></html>
"""


def _screen(goal, labels, binding):
    cards = "".join(f'<section><h2>Cut {k}</h2>'
                    f'<video controls playsinline preload="metadata" aria-label="Cut {k}" src="{k}.mp4"></video>'
                    f'<label>What stood out in {k}?<textarea required rows="3" name="{k}"></textarea></label>'
                    '</section>' for k in labels)
    choices = "".join(f'<option value="{k}">Cut {k}</option>' for k in labels)
    return (_PAGE.replace("@cuts", cards).replace("@choices", choices)
            .replace("@binding", binding).replace("@goal", escape(goal)))


def _local(path):
    path = Path(path)
    need(".." not in path.parts and not any(p.is_symlink() for p in (path, *path.parents)),
         "Use local paths without parent traversal or symbolic links.")
    return path


def _read(path):
    def unique(pairs):
        result = dict(pairs)
        need(len(result) == len(pairs), "Repeated JSON field.")
        return result

    path = _local(path)
    need(path.is_file() and path.stat().st_size <= 2_000_000, "Expected a local JSON file up to 2 MB.")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def _hash(path):
    need(_local(path).is_file(), "Missing screening file.")
    checksum = sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            checksum.update(block)
    return checksum.hexdigest()


def _sources(manifest):
    doc = _read(manifest)
    validate(doc, _MANIFEST)
    goal, cuts = doc["goal"], doc["cuts"]
    need(nonempty(goal) and 2 <= len(cuts) <= 12, "Supply a reviewer goal and 2–12 cuts.")
    public_text(doc)
    neutral = "Remove names, paths, prices and production labels from the reviewer goal."
    need(not re.search(r"(?i)\b(?:AI|human[- ]made|generated by|USD|EUR|GBP)\b|[$€£@/\\]|\.mp4\b", goal),
         neutral)
    clips = {}
    for cut in cuts:
        name, path = " ".join(cut["name"].split()), Path(cut["path"])
        need(name and name.casefold() not in clips, "Use distinct nonempty names.")
        need(not re.search(r"(?<!\w)" + re.escape(name.casefold()) + r"(?!\w)",
                           " ".join(goal.split()).casefold()), neutral)
        need(not path.is_absolute() and path.suffix.lower() == ".mp4" and
             not re.search(r"[:\\\x00]", cut["path"]), "Expected a relative MP4 path.")
        source = _local(manifest.parent / path)
        need(source.is_file(), "Missing local clip.")
        with source.open("rb") as stream:
            header = stream.read(12)
            need(len(header) == 12 and header[4:8] == b"ftyp", "Expected an MP4 file header.")
        clips[name.casefold()] = (name, source)
    return goal, list(clips.values())


def start(directory, manifest):
    """Create one fresh private directory. Return the path to share separately."""
    root = _local(directory)
    goal, clips = _sources(Path(manifest))
    secrets.SystemRandom().shuffle(clips)
    need(not root.exists(), "Use a fresh screening directory.")
    root.mkdir(mode=0o700)
    folder = root / "reviewer"
    try:
        folder.mkdir(mode=0o700)
        labels = ascii_uppercase[:len(clips)]
        names, hashes = {}, {}
        for label, (name, source) in zip(labels, clips):
            target = folder / f"{label}.mp4"
            shutil.copyfile(source, target)
            names[label] = name
            hashes[target.name] = _hash(target)
        need(len(set(hashes.values())) == len(clips), "Clips must have different contents.")
        # Bind the mapping without exposing a guessable digest of the names.
        key = dict(nonce=secrets.token_hex(32), names=names, goal=goal, clips=hashes)
        binding = digest(key)
        template = dict(binding=binding, pick="", reason="", observations=dict.fromkeys(labels, ""))
        (folder / "review.json").write_text(encode(template), encoding="utf-8")
        (folder / "Screen.html").write_text(_screen(goal, labels, binding), encoding="utf-8")
        documents = {f: _hash(folder / f) for f in ("Screen.html", "review.json")}
        (root / "key.json").write_text(encode(dict(key=key, documents=documents)), encoding="utf-8")
        return folder
    except BaseException:
        shutil.rmtree(root)
        raise


def reveal(directory, review):
    """Validate against the organizer's original files before returning any identities."""
    root = _local(directory)
    saved, ballot = _read(root / "key.json"), _read(review)
    key = saved["key"]
    need(isinstance(key["names"], dict) and 2 <= len(key["names"]) <= 12, "Invalid key.")
    labels = ascii_uppercase[:len(key["names"])]
    fields = record(**dict.fromkeys(labels, TEXT))
    validate(key, record(nonce=TEXT, names=fields, goal=TEXT,
                         clips=record(**{f"{k}.mp4": TEXT for k in labels})))
    validate(saved["documents"], record(**{"Screen.html": TEXT, "review.json": TEXT}))
    validate(ballot, record(binding=TEXT, pick=TEXT, reason=TEXT, observations=fields))
    need(ballot["binding"] == digest(key), "Review does not match this screening.")
    pick = ballot["pick"]
    need(pick in key["names"] or pick == "reject", "Pick a cut or enter reject.")
    need(nonempty(ballot["reason"]) and all(map(nonempty, ballot["observations"].values())),
         "Give a reason and an observation for every cut.")
    for filename, expected in {**key["clips"], **saved["documents"]}.items():
        need(_hash(root / "reviewer" / filename) == expected, "Screening files have changed.")
    return dict(**ballot, names=key["names"], winner=key["names"].get(pick))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("start", "reveal"))
    cli.add_argument("directory", help="Private screening directory, new for start")
    cli.add_argument("input", help="Cuts manifest for start or completed judge.json for reveal")
    args = cli.parse_args()
    try:
        if args.command == "start":
            start(args.directory, args.input)
            print("Inspect the goal, footage, sound and embedded metadata for identifying details. "
                  "Share only reviewer/ and have each reviewer open Screen.html offline. Keep key.json private.")
        else:
            print(encode(reveal(args.directory, args.input)))
    except (Stop, ValueError, KeyError, OSError, TypeError, RecursionError) as error:
        cli.error(str(error) if isinstance(error, Stop) else "Check local files, directories and JSON.")
