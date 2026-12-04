"""Gush Dan scope for LRT / Metro proximity (single source of truth for enrich_transit.py and the Streamlit apps). Pure python."""
import re

# User's list + 5 corridor cities approved on 2026-12-03
WHITELIST = ["תל אביב", "רמת גן", "גבעתיים", "בני ברק", "חולון", "בת ים", "פתח תקווה", "ראשון לציון", "הרצליה", "רמת השרון",
             "קריית אונו", "אור יהודה", "יהוד", "לוד", "רמלה", "כפר סבא", "רעננה", "רחובות", "נס ציונה"]
WHITELIST_EXTRA = ["הוד השרון", "באר יעקב", "גבעת שמואל", "ראש העין", "אזור"]


def city_norm(s: str) -> str:
    s = re.sub(r"[\"'׳״`\-–־/.,()]+", " ", s or "")
    return re.sub(r"\s+", " ", s).strip().replace("קרית", "קריית")


def in_whitelist(city) -> bool:
    c = city_norm(city if isinstance(city, str) else "")
    return any(c == city_norm(w) or c.startswith(city_norm(w) + " ") for w in WHITELIST + WHITELIST_EXTRA)
