"""An estimate of the road distance between two localities, from a table kept in the program
(data/localities.csv; static-data SKILL §localities). Nothing is sent out of the computer.

The table holds one point per locality, so the road is estimated: the straight line × a road factor.
It fills the form for the lawyer to check; the calculation itself never calls this module.
"""

import csv
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

TABLE = Path(__file__).resolve().parent.parent.parent / "data" / "localities.csv"

ROAD_FACTOR = 1.3  # road ÷ straight line
SPEED_KMH = 90  # average speed for the time of the trip
EARTH_KM = 6371.0
MAX_CANDIDATES = 8

# Arabic letters as Hebrew writes them in place names
_LETTERS = str.maketrans({
    "ا": "א", "أ": "א", "إ": "א", "آ": "א", "ى": "א", "ء": "", "ئ": "י", "ؤ": "ו", "ب": "ב", "ت": "ט", "ث": "ט",
    "ج": "ג", "ح": "ח", "خ": "ח", "د": "ד", "ذ": "ד", "ر": "ר", "ز": "ז", "س": "ס", "ش": "ש", "ص": "צ", "ض": "ד",
    "ط": "ט", "ظ": "ד", "ع": "ע", "غ": "ע", "ف": "פ", "ق": "ק", "ك": "כ", "ل": "ל", "م": "מ", "ن": "נ", "ه": "ה",
    "ة": "ה", "و": "ו", "ي": "י",
    "ת": "ט", "ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"})


@dataclass(frozen=True)
class Locality:
    id: int
    names: tuple[str, ...]  # Hebrew first, then Arabic, then Latin letters
    lat: float
    lon: float
    population: int


@lru_cache(maxsize=1)
def localities() -> tuple[Locality, ...]:
    with open(TABLE, encoding="utf-8") as f:
        return tuple(Locality(int(r["id"]), tuple(n for n in [*r["names_he"].split("|"), *r["names_ar"].split("|"),
                                                              r["name_latin"]] if n),
                              float(r["lat"]), float(r["lon"]), int(r["population"])) for r in csv.DictReader(f))


def _plain(name: str) -> str:
    """Letters only, as typed: no vowel points, quotes, hyphens or repeated spaces."""
    name = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]|_", " ", re.sub(r"['\"׳״’`‘]", "", name)).lower().split())


def _sound(name: str) -> str:
    """The name in Hebrew letters, without the Arabic article: يطا = יטא, الخليل = אל-ח'ליל."""
    words = []
    for w in _plain(name).translate(_LETTERS).split():
        w = w[2:] if w.startswith("אל") and len(w) > 4 else w
        if w not in ("אל", "א"):
            words.append(w)
    return "".join(words)


def _consonants(name: str) -> str:
    """Hebrew spells the vowels of an Arabic name in more than one way: טרקומיא / תרקומיה."""
    return re.sub("[אהוי]", "", _sound(name))


@lru_cache(maxsize=1)
def _index() -> tuple[dict[str, list[tuple[Locality, str]]], ...]:
    levels: tuple[dict, ...] = ({}, {}, {})
    for loc in localities():
        for level, key in zip(levels, (_plain, _sound, _consonants)):
            for name in loc.names:
                found = level.setdefault(key(name), [])
                if all(x.id != loc.id for x, _ in found):
                    found.append((loc, name))
    return levels


def find_localities(text: str) -> list[tuple[Locality, str]]:
    """The localities the text names, with the name that matched: as written, else by its sound, else
    by its consonants. The larger first."""
    for level, key in zip(_index(), (_plain, _sound, _consonants)):
        k = key(text)
        if len(k) >= 2 and k in level:
            return sorted(level[k], key=lambda x: (-x[0].population, x[0].id))[:MAX_CANDIDATES]
    return []


def straight_km(a: Locality, b: Locality) -> float:
    la, lb = radians(a.lat), radians(b.lat)
    h = sin((lb - la) / 2) ** 2 + cos(la) * cos(lb) * sin(radians(b.lon - a.lon) / 2) ** 2
    return 2 * EARTH_KM * asin(sqrt(h))


def _shown(loc: Locality, matched: str) -> dict:
    """The name that matched and, beside it, one in another script, to tell two localities apart."""
    script = lambda n: "he" if re.search("[א-ת]", n) else "ar" if re.search("[\u0600-\u06ff]", n) else "la"  # noqa: E731
    other = next((n for n in loc.names if script(n) != script(matched)), "")
    return {"id": loc.id, "name": matched, "other_name": other}


def estimate(origin: str, destination: str, origin_id: int | None = None, destination_id: int | None = None) -> dict:
    """The localities that fit each text, and the one-way estimate between the two chosen (by id,
    else the first): km to the whole kilometre, minutes to the nearest 5. None: a name not found."""
    a, b = find_localities(origin), find_localities(destination)
    pick = lambda found, wanted: next((x for x, _ in found if x.id == wanted), found[0][0] if found else None)  # noqa: E731
    p, q = pick(a, origin_id), pick(b, destination_id)
    out = {"origins": [_shown(*x) for x in a], "destinations": [_shown(*x) for x in b],
           "origin_id": p.id if p else None, "destination_id": q.id if q else None, "km": None, "minutes": None}
    if p and q:
        km = straight_km(p, q) * ROAD_FACTOR
        out |= {"km": round(km), "minutes": 5 * round(km / SPEED_KMH * 60 / 5)}
    return out
