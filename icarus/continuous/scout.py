"""Find public project leads for review. No contact with the projects or file access.

GitHub repository search, https://docs.github.com/en/rest/search/search#search-repositories
One fixed README query per round. License metadata is only a screening signal.
"""
from datetime import datetime
from http.client import HTTPException
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener, getproxies

from ..evidence import Stop, need
from .feeds import DEFAULTS


QUERIES = (
    ('"reddit marketing"', ("reddit",)),
    ('discord "community management"', ("discord",)),
    ('"social listening"', ("listening",)),
    ('"viral content" analysis', ("patterns",)),
    ('"social media" copywriting', ("social",)),
    ('"influencer marketing"', ("creator_scout", "creators")),
    ('"co-marketing"', ("partnerships",)),
    ('"ad creative" competitor', ("ad_research", "ad_analysis")),
    ('"paid ads"', ("paid",)),
    ('"seo audit" content', ("seo", "search_copy")),
    ('"AI search" visibility', ("ai_search",)),
    ('"app store optimization"', ("store_copy", "store_check")),
    ('localization marketing', ("localization",)),
)
# README mentions can be buried inside unrelated lists. Require independent metadata fit.
_FOCUS = {
    "reddit": r"reddit|subreddit", "discord": r"discord|community|social media",
    "listening": r"listening|audience|social|reddit|research",
    "patterns": r"viral|trends?|content|social", "social": r"social|copywriting|posts?",
    "creator_scout": r"influencer|creator|ugc", "creators": r"influencer|creator|ugc",
    "partnerships": r"co marketing|partnerships?|partners?|affiliates?",
    "ad_research": r"ads?|competitors?|creative", "ad_analysis": r"ads?|creative",
    "paid": r"paid|ads?|ppc", "seo": r"seo|audit", "search_copy": r"seo|copywriting",
    "ai_search": r"seo|geo|aeo|ai search", "store_copy": r"aso|app store|mobile",
    "store_check": r"aso|app store|mobile", "localization": r"locali[sz]ation|i18n|translation",
}
_KNOWN = {name.lower() for name in DEFAULTS}
_REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
_LIMIT = 1_000_000


def parse(data, tracks):
    """Keep a small queue of possible sources. Never return supplied URLs or prose."""
    need(isinstance(tracks, (list, tuple)) and tracks and len(tracks) <= len(_FOCUS)
         and all(isinstance(t, str) and t in _FOCUS for t in tracks),
         "Choose registered research topics.")
    need(isinstance(data, dict) and data.get("incomplete_results") is False
         and isinstance(data.get("items"), list) and len(data["items"]) <= 100,
         "Incomplete GitHub repository search. Retry on a later round.")
    seen = set(_KNOWN)
    leads = []
    for item in data["items"]:
        if not isinstance(item, dict) or item.get("visibility", "public") != "public":
            continue
        if any(item.get(k) is not False for k in ("private", "archived", "disabled", "fork")):
            continue
        repo, license_info = item.get("full_name"), item.get("license")
        if (not isinstance(repo, str) or not _REPO.fullmatch(repo)
                or repo.split("/")[1] in (".", "..") or repo.lower() in seen
                or not isinstance(license_info, dict)
                or license_info.get("spdx_id") not in ("MIT", "Apache-2.0")):
            continue
        try:
            pushed = datetime.strptime(item.get("pushed_at"), "%Y-%m-%dT%H:%M:%SZ")
        except (TypeError, ValueError):
            continue
        signals = [repo.split("/")[1], item.get("description")]
        if isinstance(item.get("topics"), list):
            signals.extend(item["topics"])
        text = " ".join(re.findall("[a-z0-9]+", " ".join(
            s for s in signals if isinstance(s, str)).lower()))
        matched = [track for track in tracks if re.search(r"\b(?:" + _FOCUS[track] + r")\b", text)]
        if not matched:
            continue
        seen.add(repo.lower())
        leads.append(dict(repo=repo, url="https://github.com/" + repo,
                          tracks=matched, license=license_info["spdx_id"],
                          updated=pushed.date().isoformat()))
        if len(leads) == 8:
            break
    return leads


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def discover(round_number):
    """Rotate through approved public scopes. No authentication, tokens or redirects."""
    need(type(round_number) is int and round_number >= 0, "Use a nonnegative round number.")
    cycle, position = divmod(round_number, len(QUERIES))
    terms, tracks = QUERIES[position]
    query = terms + ' "SKILL.md" in:readme is:public archived:false fork:false'
    params = dict(q=query, per_page=30)
    if cycle % 2:  # Alternate best match with recently updated projects.
        params.update(sort="updated", order="desc")
    url = "https://api.github.com/search/repositories?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "Icarus-Public-Skill-Research",
                                    "Accept": "application/vnd.github+json"})
    try:
        proxy = getproxies().get("https")
        if proxy:
            need("@" not in proxy and urlsplit(proxy).username is None,
                 "Public scouting requires a proxy without credentials.")
        opener = build_opener(ProxyHandler({"https": proxy} if proxy else {}), _NoRedirect())
        with opener.open(request, timeout=12) as response:
            need(response.status == 200, "GitHub repository search unavailable. Retry later.")
            raw = response.read(_LIMIT + 1)
        need(len(raw) <= _LIMIT, "GitHub repository search exceeded the response limit.")
        data = json.loads(raw)
    except HTTPError as exc:
        exc.close()
        raise Stop("GitHub repository search unavailable. Retry later.") from None
    except (OSError, HTTPException, ValueError, RecursionError):
        raise Stop("GitHub repository search unavailable. Retry later.") from None
    return parse(data, tracks)
