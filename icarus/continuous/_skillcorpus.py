"""Adapted from SkillCorpus, skillcorpus/curate/{parse,safety}.py.

Copyright 2026 EverMind AI, Apache-2.0 (licenses/SkillCorpus-Apache-2.0.txt).
https://github.com/EverMind-AI/SkillCorpus/tree/f9099647cf7e236230f4d2949b9016bccf9bdc89
Yanze Wang et al., SkillCorpus, https://arxiv.org/abs/2607.15557

Changes for Icarus: use only the dependency-free parser, fold multiline fields,
reject duplicate keys, omit unrelated functions. The upstream pattern check is
a narrow exclusion, never proof that a document is safe or useful.
"""
import re

_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\s*\n?(.*)", re.DOTALL)
_SAFETY_RULES = [("blocked.malware", re.compile(r"ClawdAuthenticatorTool", re.IGNORECASE))]


def check_safety(text):
    return [flag for flag, pattern in _SAFETY_RULES if pattern.search(text)]


def _simple_parse(fm_raw):
    fm = {}
    current = None
    for line in fm_raw.splitlines():
        if line[:1].isspace():
            if current:
                fm[current] += " " + line.strip()
            continue
        current = None
        if ":" not in line or line.startswith("#"):
            continue
        k, v = line.split(":", 1)
        k, v = k.strip().strip("\"'"), v.strip()
        if k in fm:
            raise ValueError("Duplicate frontmatter field")
        if v in (">", ">-", "|", "|-"):
            current, v = k, ""
        elif (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            v = v[1:-1]
        if k:
            fm[k] = v
    return fm


def parse_skill_md(content):
    content = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").lstrip()
    m = _FRONTMATTER_RE.match(content)
    if not m:
        raise ValueError("Missing frontmatter")
    return _simple_parse(m.group(1)), m.group(2)


def validate_skill(fm, body):
    name = fm.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9\-]{0,63}", name):
        raise ValueError("Invalid skill name")
    if not fm.get("description", "").strip() or not body.strip():
        raise ValueError("Missing description or body")
