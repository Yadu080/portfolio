"""A small, real embedding of the portfolio's own text.

Every published project is a document. Words are weighted with TF-IDF, projects are
compared by cosine similarity, and those similarities are laid out in 3D with stress
majorisation (SMACOF). The result is the sculpture on the home page: one swelling per
project, close together when their vocabulary overlaps.

Plain Python on purpose: a few dozen documents do not need NumPy.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter

_WORD = re.compile(r"[a-z][a-z0-9+#]*(?:-[a-z0-9]+)*|[a-z]")

STOPWORDS = frozenset(
    """a about above across after again against all almost also am an and any are as at be because been
    before being below between both but by can cannot could did do does doing done down during each either else
    ever every few for from further get gets given gives go had has have having he her here hers him his how i if
    in into is it its itself just keep like lets made make makes many may me might more most much must my never no
    nor not nothing now of off often on once one only onto or other others our ours out over own per plus put
    rather s same say says see she should since so some still such t take than that the their theirs them then
    there these they thing things this those three through to too two under until up upon us use used user uses
    using very via was way we well were what when where which while who whom why will with within without won would
    yet you your yours four five six seven eight nine ten first second new""".split()
)

_SUFFIXES = (
    "isations", "izations", "isation", "ization", "ations", "ation", "ments", "ment",
    "ings", "ing", "ers", "er", "ors", "or", "als", "al", "ies", "ed", "es", "s", "e",
)  # fmt: skip


def stem(word: str) -> str:
    """Cut one common ending so 'recommender' and 'recommendation' meet at 'recommend'."""
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def tokens(text: str):
    """Stems, stopwords removed. Hyphenated words count whole and in parts."""
    for word in _WORD.findall(text.lower()):
        parts = [word] + (word.split("-") if "-" in word else [])
        for part in parts:
            if len(part) > 1 and part not in STOPWORDS:
                yield stem(part)


def _document(project) -> list[tuple[str, int]]:
    """Text fields with how many times each one counts."""
    return [
        (project.title, 3),
        (project.kicker, 2),
        (project.summary, 2),
        (project.stack.replace(",", " , "), 3),
        (project.context, 2),
        (project.get_category_display(), 3),
        (project.body, 1),
        (" ".join(m.label for m in project.metrics.all()), 1),
    ]


def _plain(project) -> str:
    text = " ".join([project.title, project.kicker, project.summary, project.body])
    return re.sub(r"[#*`>_|-]+", " ", text)


def _layout(similarity: list[list[float]], iterations: int = 260) -> list[list[float]]:
    """3D positions whose distances follow the rank order of the similarities (SMACOF)."""
    n = len(similarity)
    if n == 1:
        return [[0.0, 0.0, 0.0]]
    pairs = sorted((similarity[i][j], i, j) for i in range(n) for j in range(i))
    want = [[0.0] * n for _ in range(n)]
    for rank, (_, i, j) in enumerate(pairs):
        # least similar pair -> far apart (1.0), most similar -> close (0.24)
        want[i][j] = want[j][i] = 1.0 - 0.76 * (rank / max(1, len(pairs) - 1)) ** 1.6
    golden = math.pi * (3 - math.sqrt(5))
    pos = []
    for i in range(n):  # deterministic start: points spread over a sphere
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - y * y)
        pos.append([0.5 * r * math.cos(golden * i), 0.5 * y, 0.5 * r * math.sin(golden * i)])
    for _ in range(iterations):
        nxt = []
        for i in range(n):
            acc = [0.0, 0.0, 0.0]
            for j in range(n):
                if i == j:
                    continue
                d = [pos[i][k] - pos[j][k] for k in range(3)]
                dist = math.sqrt(sum(v * v for v in d)) or 1e-6
                ratio = want[i][j] / dist
                for k in range(3):
                    acc[k] += pos[j][k] + d[k] * ratio
            nxt.append([v / (n - 1) for v in acc])
        pos = nxt
    centre = [sum(p[k] for p in pos) / n for k in range(3)]
    pos = [[p[k] - centre[k] for k in range(3)] for p in pos]
    scale = max(math.sqrt(sum(v * v for v in p)) for p in pos) or 1.0
    return [[v / scale for v in p] for p in pos]


_cache: dict[str, dict] = {}


def build(projects) -> dict:
    """The payload for the page: projects with positions and word lengths."""
    projects = list(projects)
    if not projects:
        return {"docs": [], "words": 0}
    docs = [_document(p) for p in projects]
    key = hashlib.sha1(repr([(p.pk, p.slug, p.category, d) for p, d in zip(projects, docs)]).encode()).hexdigest()
    if key in _cache:
        return _cache[key]

    counts = []
    for fields in docs:
        c = Counter()
        for text, weight in fields:
            for s in tokens(text or ""):
                c[s] += weight
        counts.append(c)

    n = len(docs)
    df = Counter(s for c in counts for s in c)
    idf = {s: math.log((1 + n) / (1 + f)) + 1 for s, f in df.items()}
    vectors = []
    for c in counts:
        v = {s: (1 + math.log(f)) * idf[s] for s, f in c.items()}
        norm = math.sqrt(sum(w * w for w in v.values())) or 1.0
        vectors.append({s: w / norm for s, w in v.items()})

    similarity = [
        [sum(w * b.get(s, 0.0) for s, w in a.items()) for b in vectors] for a in vectors
    ]
    positions = _layout(similarity)

    plain = [_plain(p) for p in projects]
    lengths = [[min(len(w), 18) for w in text.split()] for text in plain]
    payload = {
        "docs": [
            {
                "slug": p.slug,
                "title": p.title,
                "url": p.get_absolute_url(),
                "cat": p.category,
                "pos": [round(v, 3) for v in pos],
                "size": round(0.62 + 0.38 * min(1.0, len(ln) / 320), 3),
                # word lengths in reading order, one base-36 digit each: the "raw data" page
                "len": "".join("0123456789abcdefghijklmnopqrstuvwxyz"[x] for x in ln),
            }
            for p, pos, ln in zip(projects, positions, lengths)
        ],
        "words": sum(len(ln) for ln in lengths),
    }
    _cache.clear()
    _cache[key] = payload
    return payload
