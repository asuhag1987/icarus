"""Optional structured deliverables. Enforce mechanical constraints outside the writer."""
from collections import Counter
import re
from unicodedata import normalize

from .evidence import need, nonempty
from .model import TEXT, record, validate

FIELDS = {
    "ad_analysis": ("opening_a","opening_b","shared_footage","shared_invitation","measurement"),
    "search_copy": ("title","answer","anchor_text","measurement"),
    "store_copy": ("app_name","subtitle","screenshot_a","screenshot_b","measurement"),
    "localization": ("invitation","button","native_review"),
}


def setup(role, cfg):
    need(role in FIELDS and isinstance(cfg,dict), "Choose a supported structured assignment.")
    keys = {"ad_analysis":set(), "search_copy":{"anchor_text","destination","title_limit"},
            "store_copy":{"store"}, "localization":{"locale","original","limit"}}
    need(set(cfg) == keys[role], "Check the requested deliverable fields.")
    if role == "store_copy":
        need(cfg["store"] == "ios", "This screenshot comparison supports iOS.")
    for key in ("limit","title_limit"):
        if key in cfg:
            need(type(cfg[key]) is int and 0 < cfg[key] <= 500, "Set a positive field length up to 500.")
    for key in ("original","locale","anchor_text"):
        if key in cfg:
            need(nonempty(cfg[key]) and cfg[key].isprintable() and len(cfg[key]) <= 500,
                 "Supply short, single-line output requirements.")
    if role == "search_copy":
        from .operators.seo import _key
        _key(cfg["destination"])
        need(len(cfg["destination"]) <= 350
             and not re.search(r"[\[\]()\s<>]",cfg["destination"]+cfg["anchor_text"].replace(" ","")),
             "Verify the plain anchor text and destination.")


def _tokens(text):
    # Named or indexed arguments can move. Positional arguments cannot.
    pattern = r"\{(?:[a-zA-Z_]\w*|\d+)\}|%%|%(?:\d+\$)?[-+0#]*\d*(?:\.\d+)?(?:hh|ll|[lhzt])?[diuoxXfFeEgGcs@]"
    tokens = re.findall(pattern,text)
    residue = re.sub(pattern,"",text)
    need(not re.search(r"[{}]|%(?:[^\s\d]|\d)",residue), "Review unsupported placeholder notation.")
    ordered = [s for s in tokens if s.startswith("%") and "$" not in s and s != "%%"]
    return Counter(tokens), ordered


def _distinct(a,b):
    key = lambda s: " ".join(normalize("NFKC",s).casefold().split())
    need(key(a) != key(b), "The two test variants must differ.")


def checked(role, cfg, fields):
    from .postiz import _no_links
    from .operators.store_check import _LIMITS
    need(all(nonempty(s) and s.isprintable() and s.strip()==s for s in fields.values()),
         "Complete each output field on one line.")
    for s in fields.values():
        _no_links(normalize("NFKC",s))
    if role == "ad_analysis":
        _distinct(fields["opening_a"],fields["opening_b"])
    elif role == "search_copy":
        need(len(fields["title"]) <= cfg["title_limit"] and fields["anchor_text"] == cfg["anchor_text"],
             "Check the exact anchor and title limit.")
        fields = dict(fields,anchor_text=f'[{cfg["anchor_text"]}]({cfg["destination"]})')
    elif role == "store_copy":
        limits = _LIMITS["ios"]
        need(2 <= len(fields["app_name"]) <= limits["name"] and len(fields["subtitle"]) <= limits["subtitle"],
             "Check iOS name and subtitle length.")
        _distinct(fields["screenshot_a"], fields["screenshot_b"])
    elif role == "localization":
        need(len(fields["invitation"]) <= cfg["limit"] and
             _tokens(fields["invitation"]) == _tokens(cfg["original"]),
             "Check invitation length and preserve the original placeholders.")
    return "\n".join(f"{k.replace('_',' ')} — {fields[k]}" for k in FIELDS[role])


def produce(ask, stage, request, role, cfg):
    setup(role,cfg)
    original = request["schema"]
    request["schema"] = record(**original["properties"], pieces=record(**{k:TEXT for k in FIELDS[role]}))
    request["payload"] = dict(request["payload"], production=cfg)
    response = ask(stage=stage, **request)
    validate(response, request["schema"])
    reply = {k:response[k] for k in original["properties"]}
    if not reply["challenge"]:
        reply["work"] = checked(role,cfg,response["pieces"])
    return reply
