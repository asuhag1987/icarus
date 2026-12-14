"""Refresh only named public repositories. Never install, check out or run a skill."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from ..evidence import Stop, need

DEFAULTS = ("coreyhaines31/marketingskills", "social-media-skills/skills",
            "babakhalid/openmarketing", "AgriciDaniel/claude-seo",
            "milad-ahmd/reddit-marketing-agent")
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")


def sources(cache, extras=()):
    approved = list(DEFAULTS) + list(extras)
    need(all(isinstance(s, str) and SLUG.fullmatch(s) for s in approved)
         and len(set(s.lower() for s in approved)) == len(approved) <= 13,
         "Name up to eight distinct additional approved GitHub repositories.")
    return {s: Path(cache)/s for s in approved}


def _refresh(item):
    repo, root = item
    root.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Git has no reason to use account credentials or edit a worktree here.
    connection = {k: v for k, v in os.environ.items()
                  if k.lower() in {"https_proxy", "no_proxy", "all_proxy", "ssl_cert_file"}}

    for key, value in connection.items():
        if key.lower() in {"https_proxy", "all_proxy"}:
            try:
                need("@" not in value and urlsplit(value).username is None,
                     "Public refresh requires a proxy without credentials.")
            except ValueError:
                raise Stop("Malformed public proxy configuration.") from None

    def git(*args):
        return subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "http.followRedirects=false",
             "-c", "credential.helper=", "-c", "gc.auto=0", *args],
            env=dict(connection, PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1",
                     GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="https",
                     GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1"),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=90, check=True).stdout
    try:
        if not root.exists():
            git("init", "--bare", "--initial-branch=snapshot", str(root))
        if git("-C", str(root), "rev-parse", "--is-bare-repository").strip() != b"true":
            raise Stop("Use only a dedicated bare feed cache.")
        git("-C", str(root), "fetch", "--quiet", "--no-recurse-submodules", "--no-tags",
            "--depth=1", "https://github.com/"+repo+".git", "+HEAD:refs/heads/snapshot")
        return repo, git("-C", str(root), "rev-parse", "--verify", "HEAD").decode().strip()
    except (OSError, subprocess.SubprocessError):
        raise Stop("Could not refresh "+repo+". Keeping the last completed simulation unchanged.") from None


def refresh(cache, extras=()):
    roots = sources(cache, extras)
    revisions, unavailable = {}, []
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {name: pool.submit(_refresh, (name, root)) for name, root in roots.items()}
        for name, job in jobs.items():
            try:
                revisions[name] = job.result()[1]
            except (OSError, Stop):
                unavailable.append(name)
    return {name: roots[name] for name in revisions}, revisions, unavailable
