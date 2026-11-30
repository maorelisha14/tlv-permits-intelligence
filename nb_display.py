"""Display-only neighborhood normalisation shared by app.py and market_app.py.

Never used on what is written to the DB: apps call it on the in-memory DataFrame right after loading.
Every Old North label ("צפון ישן", "הצפון הישן", and sub-areas such as "הצפון הישן - צפון", "צפון ישן-החוף")
is shown as OLD_NORTH. Mixed labels that also mention the New North are left untouched.
"""
import re

import pandas as pd

OLD_NORTH = "הצפון הישן"
_QUOTES = re.compile(r"[\"'`´’‘״׳”“]")
_WS = re.compile(r"\s+")
# optional leading ה, "צפון", optional ה, "ישן" (also the typo "הישנים"), optionally followed by a sub-area after a separator
_OLD_NORTH = re.compile(r"^ה?צפון ה?(?:ישנים|ישן)(?:\s*[-–—/]\s*.+|\s+(?:החלק|חלק)\s.+)?$")
_NEW_MARK = re.compile(r"חדש")


def display_neighborhood(value):
    """Return OLD_NORTH for any Old North variant, else the value unchanged."""
    if not isinstance(value, str):
        return value
    s = _WS.sub(" ", _QUOTES.sub("", value)).strip()
    if _OLD_NORTH.match(s) and not _NEW_MARK.search(s):
        return OLD_NORTH
    return value


def normalize_neighborhood_column(series: pd.Series) -> pd.Series:
    return series.map(display_neighborhood)
