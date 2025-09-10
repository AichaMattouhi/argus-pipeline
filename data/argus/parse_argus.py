#!/usr/bin/env python3
# /data/argus/parse_argus_tabula.py
# -----------------------------------------------------------
# Extraction Argus (page 1) via Tabula (stream) -> Structuration
# Sortie NDJSON sur STDOUT (une ligne JSON par enregistrement)
# Aucune insertion base de données
# -----------------------------------------------------------

import sys, os, re, json
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Tuple

import pandas as pd
import tabula           # nécessite Java (Tabula)
import fitz             # PyMuPDF

# ---------------- Configuration ----------------
if len(sys.argv) < 2:
    print("Usage: parse_argus_tabula.py <PDF_PATH>", file=sys.stderr)
    sys.exit(1)

PDF_PATH = Path(sys.argv[1]).resolve()
OUT_DIR = Path("/data/argus/parsed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------- Utils parsing ----------------
INCOTERMS = r"(?:FOB|CFR|CIF|FCA|CPT|CIP|DAP|DPU|DDP|EXW)"
INCOTERM_RE = re.compile(rf"\b{INCOTERMS}\b", re.I)

UNIT_INLINE_RE = re.compile(
    r'((?:USD|US\$|\$|€|£)\s*/\s*t|¢\s*/\s*(?:bu|bushel|lb))',
    re.IGNORECASE
)

CUR_MAP = {"$": "USD", "€": "EUR", "¢": "USC"}

NUM_RE = re.compile(r'^[+\-]?\s*(?:\d{1,3}(?:[ ,]\d{3})*|\d+)(?:\.\d+)?\s*$')
NUM_IN_TEXT_TAIL_RE = re.compile(
    r'^(?P<name>.*?)(?P<num>[+\-]?\s*(?:\d{1,3}(?:[ ,]\d{3})*|\d+)(?:\.\d+)?)\s*$'
)

STOPWORDS_NEWS = re.compile(
    r'\b(according|participants|market|buyers?|sellers?|harvest|exports?|importers?|'
    r'demand|supply|season|uncertainty|talks|tariff|conditions|prices?|traded?|'
    r'freight|mediterranean|ports?)\b',
    re.IGNORECASE
)

# ------------- vocabulaires -------------
KNOWN_COMMODITIES = {
    "wheat", "corn", "soybeans", "barley", "rice", "oats", "sorghum", "rye",
    "soybean oil", "sunflower oil", "rapeseed oil", "palm oil", "canola oil",
    "soybean meal", "sunflower meal", "rapeseed meal", "canola meal",
    "hrw", "srw", "asw", "apw", "cwrs", "sfo", "sbo", "rso", "sbm", "sfm", "rsm"
}

# Étendu : pays/ports/régions (utilisé pour déplacer la "location" hors du commodity)
KNOWN_LOCATIONS = {
    # codes / ports / régions déjà gérés
    "cvb", "poc", "novorossiysk", "rouen", "western australia", "upriver",
    "us gulf coast", "gulf coast", "vancouver", "paranagua", "santos", "reni/izmail",
    "constanta", "izov", "necochea", "bahia blanca", "spanish med", "southeast asia",
    "morocco", "egypt", "dutch mill", "northwest europe", "southern ports",
    "iowa", "baltic",

    # pays/regions supplémentaires
    "argentina", "brazil", "ukraine", "romania", "bulgaria", "romania-bulgaria",
    "russia", "france", "canada", "china", "spain", "europe", "asia",
}

# Groupes de commodities (headers) — ajustable
COMMODITY_GROUP_MAP: Dict[str, Tuple[str, ...]] = {
    "Wheat": ("wheat",),
    "Corn": ("corn",),
    "Feed barley": ("feed barley",),
    "Barley": ("barley",),
    "Soybeans": ("soybeans", "soybean"),
    "Vegetable oils": ("vegetable oils", "veg oils", "sfo", "rso", "sbo", "palm"),
    "Oilseed meal": ("oilseed meal", "meal", "sbm", "sfm", "rsm"),
}

# “diff to CBOT” doit rester dans commodity (pas dans location)
DIFF_CBOT_RE = re.compile(r'\b(?:diff(?:erence)?\s+to\s+cbot)\b', re.I)

# Nettoyage de résidus dans la location
REMOVE_FROM_LOCATION_RE = re.compile(r'\b(?:¢/?(?:bu|bushel)|shel|usd|eur|usc)\b', re.I)
DATE_TOKEN_RE = re.compile(r'\b\d{1,2}\s+[A-Za-z]{3,}\b', re.I)

def norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()

def parse_number(s: str) -> Optional[float]:
    if s is None: return None
    s = str(s).strip()
    if s.lower() in {"nc", "n/a", ""}:
        return None
    s2 = re.sub(r'(?<=\d)[ ,](?=\d{3}\b)', '', s)  # 1 234 -> 1234
    try:
        return float(s2)
    except:
        m = re.search(r'[+\-]?\d+(?:[ ,]\d{3})*(?:\.\d+)?', s)
        if m:
            s3 = m.group(0).replace(' ', '').replace(',', '')
            try:
                return float(s3)
            except:
                return None
        return None

def split_name_and_trailing_number(cell: str) -> Tuple[str, Optional[float]]:
    if not isinstance(cell, str):
        cell = str(cell) if cell is not None else ""
    cell = cell.strip()
    m = NUM_IN_TEXT_TAIL_RE.match(cell)
    if not m:
        return cell.strip(' -:\u00a0'), None
    name = m.group('name').strip(' -:\u00a0')
    num = parse_number(m.group('num'))
    return name, num

def normalize_unit(u: str) -> str:
    if not u: return ""
    u = u.replace(' ', '')
    u = u.replace('US$/t', '$/t').replace('USD/t', '$/t')
    u = u.replace('¢/bu', '¢/bushel')
    return u

def extract_unit_from_name(name: str) -> Tuple[str, str]:
    if not isinstance(name, str):
        return str(name), ""
    m = UNIT_INLINE_RE.search(name)
    if m:
        unit_norm = normalize_unit(m.group(1))
        name_clean = name.replace(m.group(1), '').strip()
        return name_clean, unit_norm
    return name, ""

def extract_unit_from_row_cells(cells: List[str]) -> str:
    for c in cells:
        if not c:
            continue
        m = UNIT_INLINE_RE.search(str(c))
        if m:
            return normalize_unit(m.group(1))
    return ""

def column_is_narrative(col: pd.Series) -> bool:
    ser = col.astype(str).str.strip()
    if ser.eq('').all():
        return True
    numeric_ratio = ser.apply(lambda s: bool(NUM_RE.match(str(s).strip()))).mean()
    avg_words = ser.replace('', pd.NA).dropna().apply(lambda x: len(str(x).split())).mean()
    long_ratio = ser.apply(lambda x: len(str(x)) > 45).mean()
    stop_ratio = ser.apply(lambda x: bool(STOPWORDS_NEWS.search(str(x)))).mean()
    return numeric_ratio < 0.2 and (avg_words > 6 or long_ratio > 0.35 or stop_ratio > 0.2)

def detect_currency_and_unit_from_symbol_or_unit(unit_or_text: str) -> Tuple[Optional[str], Optional[str]]:
    unit = ""
    cur = None
    if not unit_or_text:
        return cur, None
    m = UNIT_INLINE_RE.search(unit_or_text)
    if m:
        unit = normalize_unit(m.group(1))
    else:
        m2 = re.search(r"([$€¢])", unit_or_text)
        if m2:
            cur = CUR_MAP.get(m2.group(1))
    if not cur and unit:
        if unit.startswith("$"): cur = "USD"
        elif unit.startswith("€"): cur = "EUR"
        elif unit.startswith("¢"): cur = "USC"
    unit_norm2 = None
    if unit:
        m3 = re.search(r"/([a-zA-Z]+)", unit)
        unit_norm2 = m3.group(1).lower() if m3 else None
    return cur, unit_norm2

def is_valid_commodity(commodity: str) -> bool:
    if not commodity: return False
    s = commodity.lower().strip()
    if s in KNOWN_COMMODITIES: return True
    for k in KNOWN_COMMODITIES:
        if k in s: return True
    if re.search(r'\d+(\.\d+)?%', s):  # ex 12.5%
        return True
    return True  # tolérance

def is_valid_location(location: Optional[str]) -> bool:
    if not location: return True
    s = location.lower().strip()
    for k in KNOWN_LOCATIONS:
        if k in s or s in k:
            return True
    if re.search(r'\b(port|coast|river|mill|europe|asia|america|africa)\b', s):
        return True
    return True

def _find_location_tokens(text: str) -> List[Tuple[int, int, str]]:
    """Retourne les spans (start,end,label) de tokens de location trouvés dans 'text'."""
    spans = []
    low = text.lower()
    # trier par longueur desc. pour capturer d'abord les expressions longues
    locs_sorted = sorted(KNOWN_LOCATIONS, key=lambda x: len(x), reverse=True)
    for tok in locs_sorted:
        # \b ne marche pas bien avec les -, on protège les deux côtés
        pattern = re.compile(rf'(?<!\w){re.escape(tok)}(?!\w)', re.I)
        for m in pattern.finditer(low):
            spans.append((m.start(), m.end(), tok))
    # fusion/tri
    spans.sort(key=lambda x: x[0])
    return spans

def _remove_spans(text: str, spans: List[Tuple[int, int, str]]) -> str:
    if not spans:
        return text
    out = []
    last = 0
    for s, e, _ in spans:
        out.append(text[last:s])
        last = e
    out.append(text[last:])
    return norm_space("".join(out))

def _clean_location(loc: str) -> str:
    if not loc:
        return ""
    loc2 = REMOVE_FROM_LOCATION_RE.sub("", loc)
    loc2 = DATE_TOKEN_RE.sub("", loc2)
    loc2 = re.sub(r"[ ,;:\-]+$", "", loc2)
    loc2 = norm_space(loc2)
    return loc2

def keep_diff_to_cbot_in_commodity(commodity: str, location: Optional[str]) -> Tuple[str, Optional[str]]:
    """Si 'diff to CBOT' est dans location -> le ramener dans commodity."""
    loc = location or ""
    if not loc:
        return commodity, location
    if DIFF_CBOT_RE.search(loc):
        # normaliser la phrase
        commodity = norm_space(commodity + " diff to CBOT")
        loc = DIFF_CBOT_RE.sub("", loc)
        loc = _clean_location(loc)
        return commodity, (loc or None)
    return commodity, location

def move_location_tokens_out_of_commodity(commodity: str, location: Optional[str]) -> Tuple[str, Optional[str]]:
    """
    Déplace les tokens de lieu (pays/port/région) trouvés dans commodity vers location.
    Ex: "Corn Argentina" -> commodity="Corn", location="Argentina"
        "Wheat 13.5% CWRS Canada" -> commodity="Wheat 13.5% CWRS", location="Canada"
    """
    spans = _find_location_tokens(commodity)
    if not spans:
        return commodity, location
    # extraire labels (préserve l'ordre, évite doublons)
    labels = []
    seen = set()
    for _, _, tok in spans:
        lbl = tok.title() if tok.islower() else tok
        if lbl.lower() not in seen:
            labels.append(lbl)
            seen.add(lbl.lower())

    new_loc_parts = []
    if location:
        new_loc_parts.append(location)
    new_loc_parts.extend(labels)
    # nettoyer/joindre
    new_loc = norm_space(" ".join([_clean_location(p) for p in new_loc_parts if p]))

    # supprimer ces tokens du commodity
    new_com = _remove_spans(commodity, spans)
    return new_com, (new_loc or None)

def split_desc(desc: str) -> Tuple[str, Optional[str], Optional[str]]:
    """'12.5% Romania-Bulgaria fob CVB' -> ('12.5% Romania-Bulgaria','FOB','CVB')"""
    s = norm_space(desc).replace("(PADD", "(PADD ").replace("pc", "%")
    inc = None
    loc = None
    com = s
    mi = INCOTERM_RE.search(s)
    if mi:
        inc = mi.group(0).upper()
        left = s[:mi.start()].strip()
        right = s[mi.end():].strip()
        com = left if left else s
        right_clean = UNIT_INLINE_RE.sub("", right)
        right_clean = re.sub(r"^[,;/\-:\s]+|[,;/\-:\s]+$", "", right_clean).strip()
        loc = right_clean if right_clean else None
    else:
        # split par token de lieu connu
        spans = _find_location_tokens(s)
        if spans:
            first = spans[0]
            com = norm_space(s[:first[0]])
            loc = norm_space(s[first[0]:])
    if loc:
        loc = loc.replace("*", "").strip()
    return com, inc, loc

def detect_group_in_cells(cells: List[str]) -> Optional[str]:
    text = " ".join([str(c or "") for c in cells]).lower()
    for label, kws in COMMODITY_GROUP_MAP.items():
        for kw in kws:
            if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", text):
                return label
    return None

# ------------- Tabula (page 1 stream) -> structuré -------------
def extract_page1_stream_tables(pdf_path: Path) -> List[pd.DataFrame]:
    tables = tabula.read_pdf(
        str(pdf_path),
        pages=1,
        multiple_tables=True,
        pandas_options={'header': None},
        stream=True
    )
    for i, t in enumerate(tables):
        print(f"[Tabula] table {i}: shape={t.shape}", file=sys.stderr)
    return tables

def pick_biggest_table(tables: List[pd.DataFrame]) -> Optional[pd.DataFrame]:
    if not tables:
        return None
    cand = [df for df in tables if isinstance(df, pd.DataFrame) and not df.empty]
    if not cand:
        return None
    biggest = max(cand, key=lambda df: df.shape[0] * df.shape[1])
    print(f"[Tabula] biggest: {biggest.shape}", file=sys.stderr)
    return biggest.reset_index(drop=True)

def drop_narrative_first_col(df: pd.DataFrame) -> pd.DataFrame:
    if df.shape[1] == 0:
        return df
    first_col = df.iloc[:, 0]
    if column_is_narrative(first_col):
        print("[Clean] drop narrative col 0", file=sys.stderr)
        df = df.drop(columns=[df.columns[0]]).reset_index(drop=True)
    return df

def row_to_record(cells: List[str], inherited_unit: str) -> Tuple[Optional[Dict], Optional[str], Optional[str], bool]:
    """
    Retourne (record|None, new_unit|None, new_group|None, is_header)
    record: {"Commodity","Unit","Low","High","Mid","Change"}
    """
    # Détecter unité et groupe potentiels
    found_unit = extract_unit_from_row_cells(cells)
    found_group = detect_group_in_cells(cells)
    new_unit = found_unit if found_unit else None
    new_group = found_group if found_group else None

    # Compter les nombres de la ligne
    num_count = sum(len(re.findall(r'[+\-]?\d+(?:[ ,]\d{3})*(?:\.\d+)?', c or "")) for c in cells)

    # Header: (unité ou groupe) + peu/pas de chiffres
    if (found_unit or found_group) and num_count < 2:
        return None, new_unit, new_group, True

    # Chercher "nom + low" (nombre collé à la fin d'une des premières cellules)
    candidate_idx = None
    cand_name, cand_low = None, None
    for idx in range(min(3, len(cells))):
        name, low = split_name_and_trailing_number(cells[idx])
        if low is not None and re.search(r'[A-Za-z]', name):
            candidate_idx = idx
            cand_name, cand_low = name, low
            break
    if candidate_idx is None:
        return None, (found_unit if found_unit else None), None, False

    # Autres nombres pour High/Mid/Change
    other_nums: List[Optional[float]] = []
    for j, c in enumerate(cells):
        if j == candidate_idx:
            continue
        for f in re.findall(r'[+\-]?\d+(?:[ ,]\d{3})*(?:\.\d+)?', c or ""):
            other_nums.append(parse_number(f))
    other_nums = [x for x in other_nums if x is not None]

    low = cand_low
    high = other_nums[0] if len(other_nums) >= 1 else None
    mid  = other_nums[1] if len(other_nums) >= 2 else None
    chg  = other_nums[2] if len(other_nums) >= 3 else None

    final_unit = found_unit or inherited_unit or ""
    rec = {
        "Commodity": cand_name,
        "Unit": final_unit,
        "Low": low,
        "High": high,
        "Mid": mid,
        "Change": chg
    }
    return rec, (found_unit if found_unit else None), None, False

def structure_biggest_table(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(how='all', axis=1)
    df = drop_narrative_first_col(df)

    records: List[Dict] = []
    current_unit = ""
    current_group = ""   # <-- groupe courant

    for _, row in df.iterrows():
        cells = [str(x) if x is not None else "" for x in row.tolist()]

        rec, new_unit, new_group, is_header = row_to_record(cells, current_unit)

        # Propagation depuis headers
        if new_unit:
            current_unit = new_unit
        if is_header:
            if not new_group:
                new_group = detect_group_in_cells(cells)
            if new_group:
                current_group = new_group
            continue

        # Lignes de données
        if rec is not None and rec["Low"] is not None and (rec["High"] is not None or rec["Mid"] is not None):
            # Préfixer par le groupe courant si absent
            name = rec["Commodity"] or ""
            if current_group and current_group.lower() not in name.lower():
                name = f"{current_group} {name}"
            rec["Commodity"] = name
            records.append(rec)

    out = pd.DataFrame.from_records(records, columns=["Commodity","Unit","Low","High","Mid","Change"])
    if not out.empty:
        out["Unit"] = out["Unit"].replace('', pd.NA).ffill().fillna('')
        out = out.drop_duplicates().reset_index(drop=True)
    return out

def choose_single_price(row: pd.Series) -> Optional[float]:
    if pd.notnull(row.get("Mid")):
        return float(row["Mid"])
    low, high = row.get("Low"), row.get("High")
    if pd.notnull(low) and pd.notnull(high):
        return float((float(low) + float(high)) / 2.0)
    if pd.notnull(low):
        return float(low)
    return None

def parse_issue_date(full_text: str) -> str:
    md = re.search(r"Issue\s+\S+\s+\|\s+[A-Za-z]+\s+(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", full_text)
    if md:
        d, mon, y = md.groups()
        for fmt in ("%d %B %Y", "%d %b %Y"):
            try:
                return datetime.strptime(f"{d} {mon} {y}", fmt).date().isoformat()
            except: pass
    md2 = re.search(r"\b(\d{1,2}\s+[A-Za-z]{3,}\s+\d{4})\b", full_text)
    if md2:
        for fmt in ("%d %B %Y", "%d %b %Y"):
            try:
                return datetime.strptime(md2.group(1), fmt).date().isoformat()
            except: pass
    return datetime.today().date().isoformat()

# ---------------- Lecture PDF & date ----------------
try:
    doc = fitz.open(str(PDF_PATH))
    page_texts = [pg.get_text("text") for pg in doc]
    full_text = "\n".join(page_texts)
    (OUT_DIR / f"{PDF_PATH.stem}.txt").write_text(full_text, encoding="utf-8")
    quote_date = parse_issue_date(full_text)
    print(f"[Meta] quote_date={quote_date}", file=sys.stderr)
except Exception as e:
    print(f"[Meta] Could not parse issue date: {e}", file=sys.stderr)
    quote_date = datetime.today().date().isoformat()

# ---------------- Extraction Tabula -> structuré ----------------
tables = extract_page1_stream_tables(PDF_PATH)
biggest = pick_biggest_table(tables)
if biggest is None:
    sys.exit(0)

structured = structure_biggest_table(biggest)

# ---------------- Transformer en lignes "prices" ----------------
rows: List[Dict] = []
for _, r in structured.iterrows():
    commodity_full = str(r["Commodity"]).strip()
    unit_text = str(r["Unit"]).strip() if pd.notnull(r["Unit"]) else ""
    price_val = choose_single_price(r)
    if price_val is None:
        continue

    # 1) split de base
    commodity, incoterm, location = split_desc(commodity_full)

    # 2) si "diff to CBOT" s'est glissé dans la location -> le remettre dans commodity
    commodity, location = keep_diff_to_cbot_in_commodity(commodity, location)

    # 3) déplacer les tokens de lieu restés dans le commodity
    commodity, location = move_location_tokens_out_of_commodity(commodity, location)

    # 4) Unité / devise
    currency, unit_norm = detect_currency_and_unit_from_symbol_or_unit(unit_text or commodity_full)

    # 5) validations légères
    if not is_valid_commodity(commodity):
        continue
    if not is_valid_location(location):
        continue

    rows.append({
        "commodity": commodity or None,
        "location": location,
        "incoterm": incoterm,
        "currency": currency,
        "unit": unit_norm,
        "price": float(price_val),
        "quote_date": quote_date,
        "filename": PDF_PATH.name,
        "extraction_method": "tabula_page1_stream_structured"
    })

# ---------------- Déduplication ----------------
seen = set()
deduped: List[Dict] = []
for r in rows:
    key = (r["commodity"], r["location"], r["incoterm"], r["unit"], f"{r['price']:.6f}")
    if key not in seen:
        seen.add(key)
        deduped.append(r)

# ---------------- Sortie NDJSON ----------------
for row in deduped:
    sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")
sys.stdout.flush()
