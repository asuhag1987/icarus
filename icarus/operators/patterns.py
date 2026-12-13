"""Private, deterministic comparisons of supplied public post snapshots.

Independent implementation of the channel and surface median methods below.
See docs/patterns.md for the repeat rule and upstream comparisons.
"""
from collections import defaultdict
from statistics import median, quantiles

from ..evidence import Stop, need, nonempty, valid_url, validate_sources
from ._fog import norm_text, person_key

ID = "patterns"
DESCRIPTION = ("Find repeated content formats for a first-use test from cited public posts. "
               "Needs account, platform, surface, age_hours, format and views per source_id.")
SOURCES = (
    "https://github.com/utillayer/youtube-agent-skill/blob/"
    "e0ac1e7476e71bed780a6e2ae19a929e40146c87/skills/yt-viral/swipe.py",
    "https://github.com/svx2027/yt-competitor-outlier-pipeline/blob/"
    "4ee92916039d7a8e828ed1e407fb55379932d364/scripts/compute_outliers.py",
)
_LABELS = ("platform", "account", "surface", "format")


def _identity(row):
    return person_key(norm_text(row["platform"]), norm_text(row["account"]))


def suppressed_sources(data, sources):
    """Validate before delegation and propagate opt-outs across the whole account."""
    from .seo import source_key
    need(isinstance(data, dict) and data.keys() <= {"posts", "first_use", "destination"},
         "Supply post snapshots, an optional first-use event and trial destination.")
    posts = data.get("posts", [])
    need(isinstance(posts, list) and len(posts) <= 60, "Compare up to 60 public snapshots.")
    if "first_use" in data:
        event = data["first_use"]
        need(nonempty(event) and event.isprintable() and len(event) <= 160, "Describe the first use.")
    if "destination" in data:
        try:
            need(valid_url(data["destination"]).startswith("https://")
                 and len(data["destination"]) <= 500, "Supply an HTTPS trial destination.")
        except ValueError:
            raise Stop("Malformed trial destination.") from None
    ids = validate_sources(sources)
    pages = {s["id"]: source_key(s["url"]) for s in sources}
    masked = {s["id"] for s in sources if s["url"] == "https://excluded.invalid/" + s["id"]}
    seen, denied = set(), set()
    for row in posts:
        need(isinstance(row, dict) and row.keys() <= {*_LABELS, "source_id", "age_hours",
                                                      "views", "opted_out", "asset_id", "metric", "paid"}
             and type(row.get("opted_out", False)) is bool, "Check the snapshot fields.")
        need(row.get("metric","views") in ("views","engaged_views")
             and ("paid" not in row or type(row["paid"]) is bool),
             "Use views or engaged_views and a verified paid flag, or omit unknown delivery.")
        if "asset_id" in row:
            asset = row["asset_id"]
            need(nonempty(asset) and asset.isprintable() and len(asset) <= 128 and
                 norm_text(asset) not in {"unknown","none","n/a",""},
                 "Use a media hash or reviewed asset ID, or omit it if unknown.")
        sid = row.get("source_id")
        need(nonempty(sid) and sid in ids and pages[sid] not in seen,
             "Use one distinct, cited page per post.")
        seen.add(pages[sid])
        for key in _LABELS:
            value = row.get(key)
            need(nonempty(value) and value.isprintable() and len(value) <= 90
                 and norm_text(value).lstrip("@"), "Supply short, explicit post labels.")
        handle = norm_text(row["account"]).lstrip("@")
        need(handle == handle.strip() and ":" not in handle and ":" not in norm_text(row["platform"]),
             "Supply an unambiguous platform and account handle.")
        need(all(":" not in norm_text(row[k]) for k in ("account", "platform")),
             "Keep the platform and account in separate fields.")
        for key in ("age_hours", "views"):
            n = row.get(key)
            need(n is None or type(n) is int and int(key == "age_hours") <= n <= 10**12,
                 "Use positive whole hours and nonnegative whole view counts.")
        if row.get("opted_out") or sid in masked:
            denied.add(_identity(row))
    return {r["source_id"] for r in posts if _identity(r) in denied}


def _compare(rows, label):
    sample = [views for fmt, views, _ in rows if fmt == label]
    others = [views for fmt, views, _ in rows if fmt != label]
    if len(others) < 3:
        return None, f"only {len(others)} comparisons"
    usual = median(others)
    if not usual:
        return None, "zero comparison median"
    upper = quantiles(others, n=4, method="inclusive")[2]
    hits = sum(v > upper and v >= 1.5 * usual for v in sample)
    repeat = hits >= 2 and 2 * hits > len(sample)
    status = "repeat" if repeat else "isolated" if hits == 1 else "no repeat"
    report = (f"{status} · {hits}/{len(sample)} cleared both thresholds · "
              f"{len(others)} other posts, median {usual}, Q3 {upper:g} views")
    # A single enormous peak cannot improve the rank.
    return ((hits / len(sample), hits) if repeat else None), report


def run(brief, data, ask):
    blocked = suppressed_sources(data, brief["sources"])
    cohorts, missing = defaultdict(list), []
    assets = {}
    for row in data.get("posts", []):
        if row["source_id"] not in blocked and "asset_id" in row:
            assets[row["source_id"]] = norm_text(row["asset_id"])
    reused = []
    for row in data.get("posts", []):
        sid = row["source_id"]
        if sid in blocked:
            continue
        if row.get("age_hours") is None or row.get("views") is None:
            missing.append(sid)
            continue
        key = (_identity(row), norm_text(row["surface"]), row["age_hours"],
               row.get("metric","views"), {True:"paid",False:"organic",None:""}[row.get("paid")])
        cohorts[key].append((norm_text(row["format"]), row["views"], sid))

    # Match within the same account, surface and age. Quarantine every copy
    # instead of keeping the highest-view upload or averaging non-independent views.
    for key, rows in cohorts.items():
        by_asset = defaultdict(list)
        for _, _, sid in rows:
            if sid in assets:
                by_asset[assets[sid]].append(sid)
        dup = {sid for group in by_asset.values() if len(group) > 1 for sid in group}
        if dup:
            cohorts[key] = [r for r in rows if r[2] not in dup]
            reused.extend(dup)

    notes, refs, picks = [], sorted(missing), []
    if missing:
        notes.append("Missing age or views · " + ", ".join(refs))
    if reused:
        refs.extend(sorted(reused))
        notes.append("Reused media held out · " + ", ".join(sorted(reused)))
    for (account, surface, age, metric, delivery), rows in sorted(cohorts.items()):
        if not rows:
            continue
        context = f"{account} · {surface} · {age}h"
        if delivery or metric != "views":
            context += f" · {metric} · {delivery or 'delivery unknown'}"
        notes.append(context)
        for label in sorted({fmt for fmt, _, _ in rows}):
            sample = sorted((sid, views) for fmt, views, sid in rows if fmt == label)
            refs.extend(sid for sid, _ in sample)
            evidence = ", ".join(f"{sid} ({v})" for sid, v in sample)
            score, report = _compare(rows, label)
            notes.append(f"{label} · {report} · {evidence}")
            if score and delivery != "paid":
                picks.append((score, context, label, report, evidence))
    artifacts = [dict(title="Matched posts · source ID (views)", body="\n".join(notes))] if notes else []
    if not picks:
        return dict(finding="No supported repeat in the eligible snapshots.", challenge=True,
                    work="Supply two or more examples and at least three other-format posts from "
                         "one account, platform, surface and measurement age. Include misses. "
                         "Check for a positive baseline median and missing views.",
                    source_ids=refs, artifacts=artifacts)

    _, context, label, report, evidence = max(picks, key=lambda pick: pick[0])
    event = data.get("first_use")
    url = data.get("destination")
    control = "a plain walkthrough" if "walkthrough" not in label else "a result-first opening"
    plan = (f"Private brief for social · {context}\nTry “{label}” using a fictional example. "
            "Show the first action and its outcome. Write original copy. Compare with "
            f"{control} for the same example. Keep audience, offer, invitation and placement fixed. "
            "Verify audience fit and owned access before requesting approval.\n"
            f"Trial route · {url or 'supply an approved destination'}\n"
            f"First use · {event or 'define one observable product action'}\n"
            "After separate approval, use distinct links and two matched pairs of slots, reversing "
            "order for pair two. Count unique new users completing the action within 48h per post. "
            "Exclude prior users and duplicates. Hold if attribution fails. Request a repeat only "
            "if the format beats the control in both pairs. Views cannot establish installs "
            "or first uses.\nFormat evidence · " + evidence)
    artifacts.append(dict(title="Social experiment proposal", body=plan))
    work = (f"Ask social for two drafts. Compare “{label}” with {control}. "
            f"Use {url or 'a trial URL to be supplied'} and count "
            f"{event or 'a first-use event to be defined'}. Hold if either input is missing "
            "or attribution fails. See the matched-pair proposal before seeking approval.")
    return dict(finding=f"{context} · {label} · {report}. Observational, cause unknown.", work=work,
                challenge=not (event and url), source_ids=refs, artifacts=artifacts)
