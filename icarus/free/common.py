"""Local retrieval over the approved subset only. SQLite FTS5, no saved index."""
from contextlib import closing, contextmanager
import re
import sqlite3

from ..evidence import Stop, need, nonempty


@contextmanager
def _index(texts, stem):
    tokenizer = "porter unicode61" if stem else "unicode61"
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(f"CREATE VIRTUAL TABLE docs USING fts5(body, tokenize='{tokenizer}')")
            db.executemany("INSERT INTO docs(rowid,body) VALUES (?,?)", enumerate(texts))
            yield db
    except sqlite3.Error:
        raise Stop("Check the text input and use Python with SQLite FTS5 enabled.") from None


def _hits(db, query, *, phrase, match_all=True):
    need(nonempty(query) and len(query) <= 500, "Supply a short public topic.")
    words = re.findall(r"[^\W_]+", query)
    need(0 < len(words) <= 50, "Use one to fifty search terms.")
    # Punctuation and boolean operators from a topic never become FTS syntax.
    separator = " " if phrase else '" AND "' if match_all else '" OR "'
    expression = '"' + separator.join(words) + '"'
    rows = db.execute("SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY rank, rowid",
                      (expression,))
    return [i for i, in rows]


def search(texts, query, *, stem=False, match_all=True, phrase=False):
    """Return zero-based row positions in BM25 order. Porter is English only."""
    with _index(texts, stem) as db:
        return _hits(db, query, phrase=phrase, match_all=match_all)


def match_phrases(texts, phrases):
    """Keep the matching phrases for audit without mixing adjacent fields."""
    matches = {}
    with _index(texts, False) as db:
        for phrase in dict.fromkeys(phrases):
            for i in _hits(db, phrase, phrase=True):
                matches.setdefault(i, []).append(phrase)
    return matches
