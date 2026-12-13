"""Optional local Postiz draft files. Never connect, upload, schedule or send."""
import re
from urllib.parse import urlsplit

from .evidence import digest, need, nonempty, public_text, read, valid_url
from .operators.social import _urls
from .runner import locked, put
from .session import Exchange, _load
from .work import Work, run_jobs


# Private review limits. No claim of full provider validation or account access.
_FEEDS = {"linkedin": ("linkedin", 3000), "facebook": ("facebook", 6000), "x": ("x", 280)}
_VIDEO = {"instagram reels": ("instagram", 2200), "tiktok": ("tiktok", 1000),
          "youtube shorts": ("youtube", 5000)}


def _id(value):
    need(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value),
         "Provide a local integration or media ID, never credentials.")
    return value


def _no_links(text):
    need(not _urls(text) and not re.search(r"(?i)(?<!\w)(?:[\w-]+\.)+[a-z]{2,}\b|\w+://", text),
         "Remove additional links or domains from public copy.")


def _video(provider, cfg, destination, copy):
    required = {"integration_id", "provider", "video", "profile_destination"}
    if provider != "instagram":
        required.add("title")
    need(set(cfg) == required and cfg["profile_destination"] == destination,
         "Confirm the exact profile destination. Supply video metadata and any required title.")
    _no_links(copy)
    video = cfg["video"]
    need(isinstance(video, dict) and set(video) == {"id", "path"},
         "Use the id and path of one existing uploaded video.")
    _id(video["id"])
    path = valid_url(video["path"])
    need(path.startswith("https://") and path.endswith(".mp4") and "@" not in urlsplit(path).netloc
         and "?" not in path and "#" not in path, "Use a clean HTTPS MP4 media URL.")
    if provider == "instagram":
        return dict(post_type="post")
    title = cfg["title"]
    need(nonempty(title) and title.isprintable() and len(title) <= (90 if provider == "tiktok" else 100)
         and not _urls(title) and "<" not in title and ">" not in title,
         "Supply a short plain title without links.")
    _no_links(title)
    if provider == "youtube":
        return dict(title=title, type="private")
    # Draft only. Even in a future upload flow, require a creator to finish in-app.
    return dict(title=title, content_posting_method="UPLOAD", privacy_level="SELF_ONLY",
                duet=False, stitch=False, comment=False, autoAddMusic="no",
                brand_content_toggle=False, brand_organic_toggle=False)


def package(job, row, config, date):
    """Serialize only the reviewed public copy and explicitly supplied metadata."""
    cfg = public_text(config)
    need(isinstance(cfg, dict) and row["operator"] == job["operator"] == "social"
         and not row["challenge"] and len(row["artifacts"]) == 2,
         "Choose a completed, unblocked social job.")
    data = job["data"]
    platform = data.get("platform", "").casefold()
    destination = data.get("destination")
    need(platform in {**_FEEDS, **_VIDEO} and destination,
         "Specify a supported placement and an explicit trial URL in the social job.")
    provider, limit = (_FEEDS if platform in _FEEDS else _VIDEO)[platform]
    need(cfg.get("provider") == provider, "Match the integration provider to the original job.")
    account = _id(cfg.get("integration_id"))
    copy = row["artifacts"][0]["body"]
    need(row["artifacts"][0]["title"] == "Post draft" and nonempty(copy) and len(copy) <= limit
         and "<" not in copy and ">" not in copy and "](" not in copy,
         "Use a reviewed plain-text draft within the placement limit.")
    media, settings = [], {"__type": provider}
    if platform in _FEEDS:
        need(set(cfg) == {"integration_id", "provider"} and _urls(copy) == {destination}
             and copy.count(destination) == 1,
             "Supply only an integration ID and provider. This feed requires the trial link in copy.")
        _no_links(copy.replace(destination, " "))
        if provider == "facebook":
            settings.update(post_type="post")
        elif provider == "x":
            settings.update(who_can_reply_post="everyone")
    else:
        settings.update(_video(provider, cfg, destination, copy))
        media.append(cfg["video"])
    post = dict(integration=dict(id=account), value=[dict(content=copy, image=media)], settings=settings)
    return dict(type="draft", date=date, shortLink=False, tags=[], posts=[post])


def export(root, run, job_number, settings):
    app = Work(root, run)
    with locked(app.folder):
        config = app.current()["setup"]
        spec = config["spec"]
        need(type(job_number) is int and 1 <= job_number <= len(spec["jobs"]), "Check the job number.")
        record = app.folder/"report.json"
        need(record.is_file(), "Finish and review the assignment first.")
        report = _load(record)
        # Replay recorded responses only, even if the original used API mode.
        replay = Exchange(app.folder, app.run)
        rows = run_jobs(spec, config["created"], replay.ask)
        need(not replay.queue and report["run"] == run and report["results"] == rows,
             "Cannot verify the original work.")
        n = job_number - 1
        payload = package(spec["jobs"][n], rows[n], read(settings), config["created"])
        path = app.folder/f"postiz-{job_number}-{digest(payload)[:12]}.json"
        for previous in app.folder.glob(f"postiz-{job_number}-*.json"):
            saved = read(previous)
            need(digest(saved)[:12] == previous.stem.split("-")[-1]
                 and saved["posts"][0]["integration"] == payload["posts"][0]["integration"],
                 "The earlier draft changed or used a different account. Review a fresh assignment.")
        put(path, payload)
        return path
