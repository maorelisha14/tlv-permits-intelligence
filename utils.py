"""Small pure helpers shared by process_pdf.py and app.py (no network, no Streamlit, no Supabase)."""

import re
from datetime import date

NOT_SPECIFIED = "לא צוין"

# ───────────────────────── address normalisation ─────────────────────────
_PREFIX = re.compile(r"^(?:רחוב|רח['׳’]?|שדרות|שד['׳’]?)\s+")
_BLOCK_TAIL = re.compile(r"\s*[,(\-–]?\s*גוש(?:/חלקה)?\b.*$")  # ", גוש 6213 חלקה 12" and everything after
_CITY_TAIL = re.compile(r"[,\s]*תל[\s-]*אביב(?:[\s-]*יפו)?\s*$")
_NUMBER_FIRST = re.compile(r"^(\d+[\d\-/#]*)\s+(.+)$")


def clean_street_address(address: str) -> str:
    """Normalise to '[Street Name] [House Number]'.

    * strips the prefixes רחוב / רח' / שדרות / שד'
    * swaps a leading number:  '15 יצחק קנצלסון' -> 'יצחק קנצלסון 15'
    * drops a trailing 'גוש ... חלקה ...' and a trailing city name
    * works per comma-separated address, so '1 אלחריזי, 98 המלך שלמה' -> 'אלחריזי 1, המלך שלמה 98'
    """
    if address is None:
        return NOT_SPECIFIED
    original = str(address).strip()
    if not original or original == NOT_SPECIFIED:
        return NOT_SPECIFIED

    text = _CITY_TAIL.sub("", _BLOCK_TAIL.sub("", original))
    parts = []
    for part in re.split(r"\s*,\s*", text):
        part = _PREFIX.sub("", part.strip())
        if not part:
            continue
        m = _NUMBER_FIRST.match(part)
        if m:
            number, street = m.groups()
            part = f"{street} {number}"
        parts.append(part)

    result = ", ".join(parts).strip(" ,-")
    return result or original  # e.g. an address that was only 'גוש .. חלקה ..': keep it rather than lose it


# ───────────────────────── decision dates ─────────────────────────
_DATE = r"(\d{1,2})/(\d{1,2})/(\d{4})"
# The PDFs extract in visual order, so the header reads '4 :מספר החלטה: ההחלטה' (or '... נוסף דיון ההחלטה'),
# but accept logical order too ('ההחלטה: ... מספר החלטה').
_DECISION_HEADER = re.compile(
    r"(?m)^[^\n]*(?:מספר החלטה[^\n]*(?:ההחלטה|דיון נוסף)|(?:ההחלטה|ההחלטה דיון נוסף|דיון נוסף ההחלטה)\s*:?)\s*$"
)
_DATE_AFTER_FROM = re.compile(_DATE + r"\s*:?\s*מתאריך")  # visual order: '16/01/2024 מתאריך'
_DATE_FROM_BEFORE = re.compile(r"מתאריך\s*:?\s*" + _DATE)  # logical order: 'מתאריך 16/01/2024'
_HEADER_WINDOW = 260  # characters after the header line in which its 'מתאריך <date>' must appear


def _to_date(d: str, m: str, y: str) -> date | None:
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


def find_decision_dates(text: str) -> list[date]:
    """Dates of the decision blocks, i.e. the 'מתאריך DD/MM/YYYY' that belongs to a 'ההחלטה' / 'ההחלטה דיון נוסף'
    header. Submission / print / agenda dates and dates merely quoted in the body are never returned.
    In document order; the most recent decision is max(result)."""
    found: list[date] = []
    for header in _DECISION_HEADER.finditer(text or ""):
        if "המלצת" in header.group(0):  # 'המלצת הצוות' = staff recommendation, not a decision
            continue
        window = text[header.end(): header.end() + _HEADER_WINDOW]
        hits = [m for m in (_DATE_AFTER_FROM.search(window), _DATE_FROM_BEFORE.search(window)) if m]
        if not hits:
            continue
        first = min(hits, key=lambda m: m.start())
        d = _to_date(*first.groups())
        if d:
            found.append(d)
    return found


def has_decision_marker(text: str) -> bool:
    """Cheap pre-check: does the text mention a decision section at all ('ההחלטה')?"""
    return "ההחלטה" in (text or "")


# ───────────────────────── developer contact links (WhatsApp / email / tel) ─────────────────────────
from urllib.parse import quote as _quote

_MOBILE = re.compile(r"05[0-8]\d{7}")                      # Israeli mobile 050-058 (059 is not Israeli)
_LANDLINE = re.compile(r"0(?:[23489]\d{7}|7\d{8})")        # area codes 02/03/04/08/09 and 07x VoIP
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


def _clean(value) -> str:
    """str for real values; '' for None / NaN / pd.NA / 'nan'."""
    if value is None:
        return ""
    try:
        if value != value:  # NaN
            return ""
    except Exception:
        return ""  # pd.NA raises on bool()
    s = str(value).strip()
    return "" if s.lower() in ("none", "nan", "<na>", "null") else s


_STRIPPED_MOBILE = re.compile(r"5[0-8]\d{7}")                  # 9 digits: Excel dropped the leading 0 of 05X-XXXXXXX
_STRIPPED_LANDLINE = re.compile(r"(?:[23489]\d{7}|7[2-9]\d{7})")  # 8 digits (0X-XXXXXXX) or 9 digits (07X-XXXXXXX)


def _digits_il(raw) -> str:
    """Digits of an Israeli number in national format. Restores a leading 0 that spreadsheets strip
    ('543187442' -> '0543187442', '36381102' -> '036381102', '732555445' -> '0732555445'); +972 -> 0."""
    d = re.sub(r"\D", "", _clean(raw))
    if d.startswith("972"):
        return "0" + d[3:]
    if _STRIPPED_MOBILE.fullmatch(d) or _STRIPPED_LANDLINE.fullmatch(d):
        return "0" + d
    return d


def israeli_mobile(raw) -> str:
    """'050-123 4567' / '+972501234567' -> '0501234567'; '' when it is not a valid 050-058 mobile."""
    d = _digits_il(raw)
    return d if _MOBILE.fullmatch(d) else ""


def israeli_landline(raw) -> str:
    d = _digits_il(raw)
    return d if _LANDLINE.fullmatch(d) else ""


def whatsapp_url(mobile, project_name="", city="") -> str:
    """https://wa.me/972<mobile without 0>?text=<Hebrew inquiry>; '' when `mobile` is not a valid 05X mobile."""
    m = israeli_mobile(mobile)
    if not m:
        return ""
    name, city = _clean(project_name), _clean(city)
    if name and city:
        about = f"בפרויקט {name} ב{city}"
    elif name:
        about = f"בפרויקט {name}"
    else:
        about = "בפרויקט שלכם"
    text = f"שלום, אני מתעניין {about}. אשמח לקבל פרטים נוספים."
    return f"https://wa.me/972{m[1:]}?text={_quote(text, safe='')}"


def mailto_url(email, project_name="", address="") -> str:
    """mailto:<email>?subject=פנייה בנוגע לפרויקט <name>; '' when the email is missing/invalid."""
    e = _clean(email).lower()
    if not _EMAIL.fullmatch(e):
        return ""
    name = _clean(project_name) or _clean(address)
    subject = f"פנייה בנוגע לפרויקט {name}".strip()
    return f"mailto:{e}?subject={_quote(subject, safe='')}"


# ───────────────────────── developer name normalisation + contact resolution ─────────────────────────
_QUOTES = re.compile(r"[\"'״׳’`]")  # dropped (not replaced by a space) so  בע"מ / בע״מ -> בעמ  and  נדל"ן -> נדלן
_LEG = re.compile(
    r"""\s*(בעמ|ltd\.?|limited|נדלן|נדל\s?ן|יזמות|ייזום|ויזמות|והשקעות|השקעות|אחזקות|החזקות|חברה|קבוצת|קבוצה|גרופ|group|holdings?|בניה|בנייה|ובניה|ובנייה|ובניין|בנין|ופיתוח|פיתוח|\(.*?\))\s*""",
    re.I,
)
_JV_SPLIT = re.compile(r"\s*[,/]\s*")  # joint-venture strings: 'A בע"מ, B בע"מ' / 'A / B'


def normalize_key(name: str) -> str:
    """Developer normalized_key (conservative: only legal/generic suffix words are stripped). Used by build_developers.py
    and by the web apps, so a developer name always resolves to the same key everywhere."""
    n = _QUOTES.sub("", (name or "").lower())
    n = _LEG.sub(" ", n)
    n = re.sub(r"[.\-–,/&]", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    if not n:  # name made only of stripped words: fall back to the plain lower-cased name
        n = re.sub(r"\s+", " ", _QUOTES.sub("", (name or "").lower())).strip()
    return n


def dev_has_contact(dev) -> bool:
    """True when a developers-row dict has a usable WhatsApp / phone / email (a website alone is not a contact link)."""
    if not isinstance(dev, dict) or dev.get("is_placeholder"):
        return False
    return bool(israeli_mobile(dev.get("phone_mobile")) or israeli_landline(dev.get("phone_landline")) or _clean(dev.get("email")))


def dev_contact_index(devs: dict) -> dict:
    """{normalized key: developers-row} over developers that HAVE a contact, indexed by both the stored normalized_key and
    normalize_key(canonical_name) (older rows were keyed with an earlier normaliser). `devs` is {id: row}."""
    index = {}
    for d in devs.values():
        if dev_has_contact(d):
            for k in (d.get("normalized_key"), normalize_key(d.get("canonical_name") or "")):
                if k:
                    index.setdefault(k, d)
    return index


def resolve_dev_contact(dev, index: dict):
    """The developers-row to take contacts from for a project row linked to `dev`.
    1. dev itself when it has a contact; 2. otherwise, for a joint-venture name ('A, B' / 'A / B'), the first component
    that resolves to a developer with a contact; 3. otherwise dev unchanged (-> no contact buttons). Placeholders never resolve."""
    if not isinstance(dev, dict) or dev.get("is_placeholder") or dev_has_contact(dev):
        return dev
    parts = [p for p in _JV_SPLIT.split(dev.get("canonical_name") or "") if p.strip()]
    if len(parts) > 1:
        for p in parts:
            hit = index.get(normalize_key(p))
            if hit:
                return hit
    return dev


def dev_name_index(devs: dict, aliases: dict) -> dict:
    """{raw name / normalized key -> developer_id}. `aliases` is {raw developer_name: developer_id} (developer_aliases);
    aliases win over keys, so every raw string a project can carry resolves to its developer."""
    index = {}
    for did, d in devs.items():
        for k in (d.get("normalized_key"), normalize_key(d.get("canonical_name") or "")):
            if k:
                index.setdefault(k, did)
                index.setdefault(_ORDERLESS + " ".join(sorted(k.split())), did)   # word-order / reversed-initials variants
    index.update({a: did for a, did in aliases.items() if did in devs})
    return index


_ORDERLESS = "\0"


def _lookup_dev_id(name: str, name_index: dict):
    """developer_id for a raw name: exact alias, then normalized key, then the word-order-insensitive key."""
    if not name:
        return None
    k = normalize_key(name)
    return name_index.get(name) or name_index.get(k) or name_index.get(_ORDERLESS + " ".join(sorted(k.split())))


def resolve_dev_display_name(raw, dev_id, devs: dict, name_index: dict) -> str:
    """Unified display name of a project's developer: the (unified) developers.canonical_name behind its developer_id.
    A joint-venture string ('A, B' / 'A / B') shows each partner's canonical_name, de-duplicated, joined with ' / ' - but only when
    EVERY part resolves to a real (non-placeholder) developer, otherwise the whole string's own developer is used (a comma
    inside a single name / address must not split it). Placeholders and unlinked rows keep their raw text."""
    raw = (raw or "").strip() if isinstance(raw, str) else ""
    dev = devs.get(dev_id) if dev_id in devs else devs.get(_lookup_dev_id(raw, name_index))
    if dev is not None and dev.get("is_placeholder"):
        return raw or dev.get("canonical_name") or ""
    parts = [p.strip() for p in _JV_SPLIT.split(raw) if p.strip()]
    if len(parts) > 1:
        names = []
        for p in parts:
            d = devs.get(_lookup_dev_id(p, name_index))
            if d is None or d.get("is_placeholder") or not (d.get("canonical_name") or "").strip():
                names = None
                break
            if d["canonical_name"].strip() not in names:
                names.append(d["canonical_name"].strip())
        if names:
            return " / ".join(names)
    return (dev.get("canonical_name") or "").strip() or raw if dev is not None else raw


def gmail_compose_url(email, project_name="", address="") -> str:
    """https://mail.google.com/mail/?view=cm&fs=1&to=<email>&su=<Hebrew subject>; '' when the email is missing/invalid.
    A plain https link, so it opens reliably in a new browser tab (unlike mailto: which needs a desktop mail client)."""
    e = _clean(email).lower()
    if not _EMAIL.fullmatch(e):
        return ""
    name = _clean(project_name) or _clean(address)
    subject = f"פנייה בנוגע לפרויקט {name}".strip()
    return f"https://mail.google.com/mail/?view=cm&fs=1&to={_quote(e, safe='@')}&su={_quote(subject, safe='')}"


def developer_contact_links(dev, project_name="", city="", address="") -> dict:
    """Everything the UIs need for one project row. `dev` is a developers-row dict (or None / NaN when unlinked).

    Returns {'whatsapp': url|'', 'wa_kind': 'wa'|'tel'|'', 'tel': 'tel:..'|'', 'email': 'mailto:..'|'',
             'mobile': digits|'', 'landline': digits|'', 'email_addr': str}.
    Placeholder developers (e.g. 'יזמות פרטית') and unlinked rows always yield all-empty values."""
    empty = {"whatsapp": "", "wa_kind": "", "tel": "", "email": "", "gmail": "", "mobile": "", "landline": "", "email_addr": ""}
    if not isinstance(dev, dict) or dev.get("is_placeholder"):
        return empty
    mobile, landline = israeli_mobile(dev.get("phone_mobile")), israeli_landline(dev.get("phone_landline"))
    mail = mailto_url(dev.get("email"), project_name, address)
    wa = whatsapp_url(mobile, project_name, city)
    tel = f"tel:{landline}" if landline else ""
    return {
        "whatsapp": wa or tel,                       # WhatsApp column: wa.me for mobiles, tel: fallback for landlines
        "wa_kind": "wa" if wa else ("tel" if tel else ""),
        "tel": tel, "email": mail, "gmail": gmail_compose_url(dev.get("email"), project_name, address), "mobile": mobile, "landline": landline,
        "email_addr": _clean(dev.get("email")).lower() if mail else "",
    }


def grid_whatsapp_value(url: str, kind: str):
    """Value for a Streamlit LinkColumn (display_text=r"(?:#|tel:)(.+)$"): the label rides in the URL fragment for wa.me
    links (ignored by WhatsApp); tel: links display their digits. None -> empty cell."""
    if kind == "wa" and url:
        return url + "#" + _quote("💬 וואטסאפ", safe="")
    return url if kind == "tel" and url else None
