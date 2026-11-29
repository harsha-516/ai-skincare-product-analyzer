"""
Module 3 — ingredient and product data processing.

Reads the saved brand-store catalogues (data/raw/brands/, collected by fetch_brands.py) and
the two ingredient references in data/raw/, cleans and standardises them, and writes:
  data/skincare.db                   SQLite database read by the backend
  data/processed/products.csv        clean product table (one row per product)
  data/processed/ingredients.csv     ingredient vocabulary with functions and flags
  report/data_audit.md               data-quality audit (objectives O2 and O3)
  report/manual_check_sample.csv     50 random products for the manual matching check

Run from the repository root:  python pipeline/build_data.py
"""

from __future__ import annotations

import difflib
import json
import os
import random
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

sys.path.insert(0, str(Path(__file__).resolve().parent))
from database import write_database  # noqa: E402
from reference import (  # noqa: E402
    ACTIVES,
    CONCERNS,
    FAMILIES,
    SYNONYMS,
    family_of_name,
    family_of_unmatched,
    is_junk_reference_key,
)
from sources import load_brand_products  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
DB_PATH = Path(os.environ.get("SKINCARE_DB", ROOT / "data" / "skincare.db"))
REPORT = ROOT / "report"

FUZZY_CUTOFF = 93  # RapidFuzz similarity (0–100) needed to accept a fuzzy match

# Key actives named in a product's title or description, used only when the brand does not
# publish a full ingredient list. (pattern, name shown to users, reference INCI key)
NAMED_ACTIVES = [
    (r"niacinamide", "Niacinamide", "niacinamide"),
    (r"salicylic", "Salicylic Acid", "salicylic acid"),
    (r"vitamin\s*c\b|ascorb", "Vitamin C", "ascorbic acid"),
    (r"hyaluronic", "Hyaluronic Acid", "sodium hyaluronate"),
    (r"\bretinol\b", "Retinol", "retinol"),
    (r"\bretinal(dehyde)?\b", "Retinal", "retinal"),
    (r"ceramide", "Ceramides", "ceramide np"),
    (r"azelaic", "Azelaic Acid", "azelaic acid"),
    (r"arbutin", "Alpha Arbutin", "alpha-arbutin"),
    (r"tranexamic", "Tranexamic Acid", "tranexamic acid"),
    (r"kojic", "Kojic Acid", "kojic acid"),
    (r"glycolic", "Glycolic Acid", "glycolic acid"),
    (r"lactic", "Lactic Acid", "lactic acid"),
    (r"mandelic", "Mandelic Acid", "mandelic acid"),
    (r"centella|\bcica\b", "Centella Asiatica", "centella asiatica extract"),
    (r"peptide", "Peptides", "palmitoyl tripeptide-1"),
    (r"caffeine|coffee", "Caffeine", "caffeine"),
    (r"benzoyl peroxide", "Benzoyl Peroxide", "benzoyl peroxide"),
    (r"squalane", "Squalane", "squalane"),
    (r"panthenol|vitamin\s*b5", "Panthenol", "panthenol"),
    (r"bakuchiol", "Bakuchiol", "bakuchiol"),
    (r"\bsulph?ur\b", "Sulfur", "sulfur"),
    (r"zinc (pca|gluconate)", "Zinc", "zinc pca"),
    (r"\bclay\b|kaolin|bentonite", "Clay", "kaolin"),
]


TITLE_STRENGTH = 1.0  # an active named in the product title is what the product is sold on
DESCRIPTION_STRENGTH = 0.5  # cap for actives only mentioned in the description
# A description sentence counts only when it says the product contains the active ...
CONTAINS_CUE = re.compile(r"\b(with|contains?|containing|enriched|powered by|formulated with)\b")
# ... and does not talk about other products or alternatives.
NOT_CONTAINS_CUE = re.compile(r"\b(unlike|instead of|pairs?|paired|pairing|use with)\b")


def _actives_in(text: str) -> list[tuple[str, str]]:
    t = text.lower()
    return [(name, key) for pat, name, key in NAMED_ACTIVES if re.search(pat, t)]


def description_sentences(description: str) -> list[str]:
    """Sentences of a description that say what the product contains."""
    out = []
    for s in re.split(r"(?<=[.!?])\s+|\s*[\n•|]\s*", description or ""):
        low = s.lower()
        if CONTAINS_CUE.search(low) and not NOT_CONTAINS_CUE.search(low):
            out.append(s)
    return out


def named_actives(title: str, description: str = "") -> list[tuple[str, str, float]]:
    """Key actives named on a product without a full ingredient list: (name, key, strength).

    From the title at strength 1.0. From the description only in sentences that say the
    product contains them ("enriched with", "powered by", ...) and never in sentences about
    pairing or alternatives, at strength 0.5: descriptions also name supporting ingredients
    and other products, so they are weaker evidence.
    """
    out = {name: (name, key, TITLE_STRENGTH) for name, key in _actives_in(title)}
    for sentence in description_sentences(description):
        for name, key in _actives_in(sentence):
            out.setdefault(name, (name, key, DESCRIPTION_STRENGTH))
    return list(out.values())


def named_actives_anywhere(text: str) -> list[tuple[str, str]]:
    """The old rule (any mention in title or description), kept for the audit comparison."""
    return _actives_in(text)


def concerns_of_key(key: str) -> dict[str, float]:
    out = {}
    for pat, cs, strength in ACTIVES:
        if re.search(pat, key):
            for c in cs:
                out[c] = max(out.get(c, 0), strength)
    return out


# --------------------------------------------------------------------------- ingredient text
NOISE_PATTERNS = [
    r"\bmay contain\b\s*(\(\+/-\))?:?", r"\(\+/-\)", r"\+/-", r"\b\d+(\.\d+)?\s?%",
    r"\bcertified organic\b", r"\borganic\b", r"\bnano\b", r"\(nano\)", r"[*†‡^®™]",
    r"\bsunscreen\b", r"\bactive ingredients?:?", r"\binactive ingredients?:?",
    r"\bother ingredients:?", r"\bingredients:?",
]


def split_top_level(text: str) -> list[str]:
    """Split on commas/semicolons/bullets that are not inside brackets."""
    out, buf, depth = [], [], 0
    for i, ch in enumerate(text):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        # keep commas inside chemical locants such as 1,2-hexanediol
        in_number = (ch == "," and 0 < i < len(text) - 1 and text[i - 1].isdigit()
                     and text[i + 1].isdigit())
        if ch in ",;•" and depth == 0 and not in_number:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def clean_token(tok: str) -> str:
    t = tok.lower().strip()
    for p in NOISE_PATTERNS:
        t = re.sub(p, " ", t)
    t = t.replace(" ", " ")
    t = re.sub(r"\(\s*\)|\[\s*\]", " ", t)  # brackets emptied by the noise patterns: "(nano)"
    t = re.sub(r"\s+", " ", t).strip(" .:-")
    return t


# Marketing claims that stores paste into the ingredient field ("paraben free", "IFRA certified").
CLAIM = re.compile(r"\bfree\b|more details|certified|cruelty|\bvegan\b|dermatologically")
# A word that looks like part of an INCI name: has a digit, or a typical chemical/botanical ending.
CHEM_WORD = re.compile(
    r"\d|(ate|ide|ine|ol|one|ium|yl|ic|ene|ane|ose|oil|acid|extract|glycol|glucoside|ester|wax|"
    r"butter|gum|polymer|silane|siloxane|cone|peptide|amine|amide|paraben|parfum|fragrance|"
    r"juice|water|aqua|powder|lysate|filtrate|ferment|leaf|root|seed|flower|fruit)$")
# INCI names never start with these words; prose fragments split off a sentence often do.
PROSE_START = re.compile(
    r"^(and|or|which|that|this|these|the|it|its|of|with|like|such as|including|ensuring|leaving|"
    r"making|all|for|to|in|our|your|is|are|helps?|reduces?|boosts?|makes?|lock|deeply|clearer|"
    r"promoting|removing|improves?|absorption|texture)\b")
COMPOUND_SPLIT = re.compile(r"\s*(?:\(and\)|\[and\]|\(&\)|\[&\])\s*|\s+&\s+")


def is_prose(t: str) -> bool:
    words = re.findall(r"[a-z0-9][\w,'-]*", t)
    if PROSE_START.match(t):
        return True
    return len(words) >= 6 and not any(CHEM_WORD.search(w) for w in words)


def parse_piece(piece: str) -> tuple[list[str], list[str], list[str]]:
    """One comma-separated piece of an ingredient field -> (ingredient tokens, prose, claims).

    "fragrance*. *ifra certified" -> (["fragrance"], [], ["ifra certified"]);
    "c14-22 alcohols (and) c12-20 alkyl glucoside" -> two ingredient tokens.
    """
    t = clean_token(piece)
    # "1,3. butylene glycol" is a typo for "1,3-butylene glycol", not a sentence break.
    t = re.sub(r"^(\d+(?:,\d+)+)\.\s+", r"\1-", t)
    # Text after ". " is a new sentence pasted after the last ingredient: drop it.
    head, *tails = re.split(r"\s*\.\s+", t)
    prose, claims = [], []
    for tail in tails:
        (claims if CLAIM.search(tail) else prose).append(tail)
    head = head.strip(" .:-")
    if not head:
        return [], prose, claims
    if CLAIM.search(head):
        return [], prose, claims + [head]
    if is_prose(head):
        return [], prose + [head], claims
    parts = [x.strip(" .:-") for x in COMPOUND_SPLIT.split(head)]
    prose += [x for x in parts if len(x) > 120]
    return [x for x in parts if 2 <= len(x) <= 120], prose, claims


# --------------------------------------------------------------------------- reference data
def load_cosing():
    df = pd.read_csv(RAW / "cosing_ingredients.csv", dtype=str).fillna("")
    df["key"] = df["INCI name"].str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
    df = df[df.key != ""].drop_duplicates("key")
    return {r["key"]: {"function": r["Function"].strip().title(),
                       "restriction": r["Restriction"].strip(),
                       "ref": r["COSING Ref No"].strip()} for _, r in df.iterrows()}


def load_cureskin():
    df = pd.read_csv(RAW / "cureskin_ingredient_flags.csv")
    df["key"] = df.inci_name.str.lower().str.strip()
    # Drop scraped page fragments and claims ('"value":"oil free', "alcohol free").
    df = df[~df.key.apply(is_junk_reference_key)]
    return {r.key: r._asdict() for r in df.itertuples()}


# Letters whose presence or absence changes the chemical: "ethyl ascorbic acid" is not
# "diethyl ascorbic acid", "titanium oxide" is not checked as "titanium dioxide" by spelling.
CHEMICAL_AFFIXES = {"di", "tri", "tetra", "mono", "iso", "methyl", "ethyl", "hydroxy", "oxy",
                    "poly", "hydro", "de", "n", "o", "bis", "cyclo", "per", "ate", "ite", "ide"}


def fuzzy_ok(token: str, key: str) -> bool:
    """Guard on a fuzzy match: same numbers (locants, PEG / CI numbers) and the edit is not a
    chemical prefix or suffix. Spacing, hyphens and single-letter typos are allowed."""
    if re.findall(r"\d+", token) != re.findall(r"\d+", key):
        return False
    a, b = re.sub(r"[\s/-]+", " ", token), re.sub(r"[\s/-]+", " ", key)
    # Sulfate / sulfite / sulfide, chlorate / chloride: a one-letter edit, a different chemical.
    ends = [re.findall(r"(ate|ite|ide)s?\b", x) for x in (a, b)]
    if ends[0] and ends[1] and ends[0] != ends[1]:
        return False
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        for piece in (a[i1:i2], b[j1:j2]):
            piece = re.sub(r"[^a-z]", "", piece)
            if piece in CHEMICAL_AFFIXES or len(piece) > 3:
                return False
    return True


class Matcher:
    """Exact match first, then synonyms and bracket variants, then fuzzy matching."""

    def __init__(self, cosing: dict, cureskin: dict):
        self.cosing = cosing
        self.cureskin = cureskin
        self.vocab = set(cosing) | set(cureskin)
        self.vocab_list = sorted(self.vocab)
        self.cache: dict[str, tuple[str, str]] = {}
        self.fuzzy_scores: dict[str, float] = {}  # token -> score, for report/fuzzy_matches.csv

    def candidates(self, t: str):
        yield t
        if t in SYNONYMS:
            yield SYNONYMS[t]
        # Spelling variants: "phospho- lipids", "benzophenone – 3", "ceramide-3", "steareth 20",
        # "sodium metabisulphite". Only accepted when the result is in the vocabulary.
        yield re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", t)
        yield re.sub(r"\s*[-–]\s*", "-", t)
        yield t.replace("-", " ")
        yield re.sub(r"(?<=[a-z]) (?=\d)", "-", t)
        yield t.replace("sulph", "sulf")
        no_brackets = re.sub(r"\s*\([^)]*\)", "", t).strip()
        yield no_brackets
        for inner in re.findall(r"\(([^)]*)\)", t):
            yield inner.strip()
        for part in re.split(r"\s*[/\\]\s*", t):
            yield part
            if part in SYNONYMS:
                yield SYNONYMS[part]
        yield re.sub(r"[\(\)]", "", t).strip()

    def match(self, t: str) -> tuple[str, str]:
        """Return (canonical_key, method) where method is exact | variant | fuzzy | unmatched."""
        if t in self.cache:
            return self.cache[t]
        result = None
        for i, c in enumerate(self.candidates(t)):
            c = re.sub(r"\s+", " ", c).strip()
            c = SYNONYMS.get(c, c)
            if c in self.vocab:
                # "exact" only when the token itself is in the vocabulary; a synonym hit
                # (water -> aqua) is a variant even on the first candidate.
                result = (c, "exact" if i == 0 and c == t else "variant")
                break
        if result is None and len(t) >= 5:
            for key, score, _ in process.extract(t, self.vocab_list, scorer=fuzz.ratio,
                                                 score_cutoff=FUZZY_CUTOFF, limit=5):
                if fuzzy_ok(t, key):
                    result = (key, "fuzzy")
                    self.fuzzy_scores[t] = round(score, 1)
                    break
        if result is None:
            result = (t, "unmatched")
        self.cache[t] = result
        return result




# --------------------------------------------------------------------------- audit helpers
MANUAL = ROOT / "data" / "manual"
TODO_BRANDS = ["Minimalist", "The Derma Co", "Foxtale", "Pilgrim"]
TODO_CATEGORIES = ["Serum", "Moisturiser", "Sunscreen", "Cleanser"]


def write_ingredient_todo(products: pd.DataFrame) -> pd.DataFrame:
    """data/manual/todo_ingredients.csv: products a person should add an INCI list for."""
    todo = products[products.completeness.isin(["actives", "missing"])].copy()
    rank = lambda v, order: order.index(v) if v in order else len(order)  # noqa: E731
    todo["_b"] = todo.brand.apply(lambda b: rank(b, TODO_BRANDS))
    todo["_c"] = todo.category.apply(lambda c: rank(c, TODO_CATEGORIES))
    todo = todo.sort_values(["_b", "brand", "_c", "category", "name"])
    todo = todo.rename(columns={"completeness": "current_completeness"})[
        ["url", "brand", "name", "category", "current_completeness"]]
    MANUAL.mkdir(parents=True, exist_ok=True)
    todo.to_csv(MANUAL / "todo_ingredients.csv", index=False)
    return todo


def write_fuzzy_audit(fuzzy_counter: Counter, matcher: "Matcher") -> list[dict]:
    """report/fuzzy_matches.csv: every fuzzy match, for a human to check."""
    out = [{"token": t, "matched_key": k, "score": matcher.fuzzy_scores.get(t, ""), "count": n}
           for (t, k), n in sorted(fuzzy_counter.items(),
                                   key=lambda x: (matcher.fuzzy_scores.get(x[0][0], 0), x[0]))]
    pd.DataFrame(out, columns=["token", "matched_key", "score", "count"]).to_csv(
        REPORT / "fuzzy_matches.csv", index=False)
    return out


# Result of reading the 20 sampled products below by eye (re-check after a data refresh).
SPOT_CHECK_NOTE = (
    "Spot-check result (reviewed 2026-11-27 against each product's title and description "
    "text): 20 of 20 products had no wrong active. Every title active is named in the title, "
    "and every description active (0.5) comes from a sentence that says the product contains "
    "it (\"enriched with Mandelic Acid, Glycolic Acid and Salicylic Acid\", \"powered by 2% "
    "Niacinamide and 1% Cica Extract\"). One active is under-credited: \"3% AHA+BHA Foaming "
    "Face Wash\" names its acids only as AHA/BHA in the title, so they count at 0.5. One item "
    "is out of scope: \"Calming & Purifying Gentle Cleanser Mini🎁\" is a gift-size mini.")


def _names(actives: list, targeted: bool) -> str:
    return ", ".join(n for n, _, s in actives if (s == TITLE_STRENGTH) == targeted) or "–"


def named_actives_audit(rows: list[dict], legacy: dict, strengths: list[dict]) -> list[str]:
    """Audit section comparing the old named-actives rule with the title/description rule."""
    no_list = [p for p in rows if p["completeness"] in ("actives", "missing")]
    old_n = sum(len(legacy.get(p["id"], [])) for p in no_list)
    new_title = sum(1 for p in no_list for a in p["named_actives"] if a[2] == TITLE_STRENGTH)
    new_desc = sum(1 for p in no_list for a in p["named_actives"] if a[2] < TITLE_STRENGTH)
    old_products = sum(1 for p in no_list if legacy.get(p["id"]))
    new_products = sum(1 for p in no_list if p["named_actives"])
    no_evidence = sum(1 for cs in strengths if not cs)
    targeted = sum(1 for cs in strengths if any(v == 1 for v in cs.values()))
    lip = [p for p in no_list
           if p["category"] == "Lip care" and re.search(r"\bspf\b", p["name"].lower())]
    lip_rows = [f"| {p['brand']} | {p['name'].replace('|', '/')} | "
                f"{', '.join(n for n, _ in legacy.get(p['id'], [])) or '–'} | "
                f"{_names(p['named_actives'], True)} | {_names(p['named_actives'], False)} |"
                for p in lip]
    actives = [p for p in no_list if p["completeness"] == "actives"]
    sample = random.Random(20).sample(actives, min(20, len(actives)))
    sample_rows = [f"| {p['brand']} | {p['name'][:70].replace('|', '/')} | "
                   f"{_names(p['named_actives'], True)} | {_names(p['named_actives'], False)} |"
                   for p in sample]
    return [
        "## Named actives for products without a list (T2.2)", "",
        "Products without a full ingredient list get their key actives from the text. The old "
        "rule took any active mentioned anywhere in the title or description, so SPF lip balms "
        "were credited with Kojic Acid, Ceramides, Peptides and Hyaluronic Acid as targeted "
        "actives from their marketing copy. Now actives in the **title** count at strength 1.0 "
        "(targeted). The description counts only in sentences that say the product contains "
        "the active (*with, contains, enriched, powered by, formulated with*) and do not talk "
        "about pairing or alternatives (*unlike, instead of, pair, use with*), and only at "
        "strength 0.5: supporting evidence that is never shown as a targeted key active.", "",
        "| Products without a full list | Old rule | New rule |", "|---|---|---|",
        f"| Products with at least one named active | {old_products:,} | {new_products:,} |",
        f"| Named actives (product × active) | {old_n:,}, all at full strength | "
        f"{new_title + new_desc:,} ({new_title:,} from the title at 1.0, {new_desc:,} from the "
        "description at 0.5) |", "",
        f"After the change: {no_evidence:,} of {len(rows):,} products have no concern evidence; "
        f"{targeted:,} have at least one targeted (strength 1.0) concern.", "",
        "SPF lip balms without a full list:", "",
        "| Brand | Product | Old rule (all targeted) | Title (1.0) | Description (0.5) |",
        "|---|---|---|---|---|", *lip_rows, "",
        "Spot check: 20 random products with completeness `actives` (seeded sample).", "",
        "| Brand | Product | Title actives (1.0) | Description actives (0.5) |",
        "|---|---|---|---|", *sample_rows, "",
        SPOT_CHECK_NOTE or "Spot-check result: not reviewed for this build.", "",
    ]


# --------------------------------------------------------------------------- main
def main():
    random.seed(42)
    cosing = load_cosing()
    cureskin = load_cureskin()
    matcher = Matcher(cosing, cureskin)

    source, audit = load_brand_products()
    # Featured order: each product's position in its brand store, so brands interleave.
    position = Counter()
    for p in source:
        p["featured_rank"] = position[p["brand"]]
        position[p["brand"]] += 1

    method_counts = Counter()
    unmatched_counter = Counter()
    ingredient_usage = Counter()
    dropped = Counter()  # "prose" / "claim" tokens removed from ingredient fields
    fuzzy_counter = Counter()  # (token, key) -> uses, for report/fuzzy_matches.csv
    legacy_actives = {}  # product id -> actives under the old "anywhere in the text" rule
    rows = []
    for p in source:
        tokens, keys, prose, claims = [], [], [], []
        if p["ingredients_text"]:
            for piece in split_top_level(p["ingredients_text"]):
                parts, prose_bits, claim_bits = parse_piece(piece)
                prose += prose_bits
                claims += claim_bits
                dropped["prose"] += len(prose_bits)
                dropped["claim"] += len(claim_bits)
                for t in parts:
                    key, method = matcher.match(t)
                    method_counts[method] += 1
                    if method == "unmatched":
                        unmatched_counter[t] += 1
                    elif method == "fuzzy":
                        fuzzy_counter[(t, key)] += 1
                    if key not in keys:
                        keys.append(key)
                        tokens.append((key, method))
        n = len(tokens)
        n_unmatched = sum(1 for _, m in tokens if m == "unmatched")
        actives = []
        # A list copied by hand is a full list even when short (a single-ingredient oil).
        min_n = 1 if p.get("ingredients_source") == "manual" else 5
        if n >= min_n and n_unmatched / n <= 0.2:
            completeness = "complete"
        elif n - n_unmatched >= 5:
            # A partly matched list must still contain 5+ recognised ingredients. Otherwise it
            # is marketing text in the ingredient field and the restriction filter could not
            # check it, so it must not count as a full list.
            completeness = "partial"
        else:
            tokens = []
            actives = named_actives(p["name"], p["description"])
            legacy_actives[p["id"]] = named_actives_anywhere(f"{p['name']} {p['description']}")
            completeness = "actives" if actives else "missing"
        for k, m in tokens:
            if m != "unmatched":
                ingredient_usage[k] += 1
        rows.append({**p, "ingredients": [k for k, _ in tokens],
                     "unmatched": [k for k, m in tokens if m == "unmatched"],
                     "prose": prose if tokens else [], "claim_tokens": claims if tokens else [],
                     "named_actives": actives, "completeness": completeness})

    products = pd.DataFrame(rows)

    # ------------------------------------------------------------- ingredient vocabulary
    # Every ingredient found in a product list, plus CureSkin's India-relevant flagged list, so
    # users can avoid an ingredient (e.g. linalool) even before any product lists it.
    vocab_keys = sorted({k for p in rows for k in p["ingredients"] if k not in set(p["unmatched"])}
                        | set(cureskin))
    ing_rows = []
    for k in vocab_keys:
        cs = cosing.get(k, {})
        cu = cureskin.get(k, {})
        ing_rows.append({
            "key": k,
            "name": (cu.get("display_name") if isinstance(cu.get("display_name"), str)
                     else k.title()),
            "function": cs.get("function") or (cu.get("function") if isinstance(
                cu.get("function"), str) else ""),
            "cureskin_function": cu.get("function") if isinstance(cu.get("function"), str) else "",
            "eu_restriction": cs.get("restriction", ""),
            "cosing_ref": cs.get("ref", ""),
            "comedogenic": None if pd.isna(cu.get("comedogenic", float("nan")))
            else int(cu["comedogenic"]),
            "families": family_of_name(k, cs.get("function", ""), cu),
            "concerns": concerns_of_key(k),
            "product_count": ingredient_usage[k],
        })
    ingredients = pd.DataFrame(ing_rows)
    ing_lookup = {r["key"]: r for r in ing_rows}

    # Product-level families and concern evidence. From the full ingredient list when there is
    # one, otherwise from the actives named on the product (concerns only: families cannot be
    # checked without a full list). UV filters count for sun protection only in sunscreens or
    # products named SPF, because zinc oxide and titanium dioxide are also used as pigments.
    fams, evid, strengths = [], [], []
    for p in rows:
        f, e, cs = set(), {}, {}
        is_spf = p["category"] == "Sunscreen" or re.search(r"\bspf\b", p["name"].lower())
        sources = [(ing_lookup[k]["name"], ing_lookup[k]["concerns"], ing_lookup[k]["families"])
                   for k in p["ingredients"] if k in ing_lookup]
        # Named actives: title evidence keeps the reference strength (1.0 for a targeted
        # active), description-only evidence is capped at DESCRIPTION_STRENGTH (0.5), so only
        # title actives can count as "targeted" (strength 1) in the backend.
        sources += [(name, {c: min(s, cap) for c, s in concerns_of_key(key).items()}, [])
                    for name, key, cap in p["named_actives"]]
        if is_spf and not p["ingredients"]:
            sources.append(("SPF", {"sun": 1.0}, []))
        # Tokens outside the vocabulary still count for the restriction filter ("rose oil",
        # "fragrance (natural)"). Dropped prose and claim text is scanned too, to err on the
        # safe side: "allergen free fragrance" still means fragrance. family_of_unmatched
        # strips "<x> free" phrases itself, so "paraben free" never adds parabens.
        for t in p["unmatched"] + p["prose"] + p["claim_tokens"]:
            f.update(family_of_unmatched(t))
        for name, concerns, families in sources:
            f.update(families)
            for c, strength in concerns.items():
                if c == "sun" and not is_spf:
                    continue
                e.setdefault(c, []).append((strength, name))
                cs[c] = max(cs.get(c, 0), strength)
        fams.append(sorted(f))
        evid.append({c: [n for _, n in sorted(v, key=lambda x: -x[0])] for c, v in e.items()})
        strengths.append(cs)
    products["families"] = fams
    products["concern_evidence"] = evid
    products["concern_strength"] = strengths

    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.mkdir(parents=True, exist_ok=True)

    csv = products.drop(columns=["ingredients_text", "description", "prose",
                                  "claim_tokens"]).copy()
    for col in ["skin_types", "retailer_good_for", "claims", "ingredients", "unmatched",
                "families"]:
        csv[col] = csv[col].apply(lambda v: "; ".join(v))
    for col in ["concern_evidence", "concern_strength", "variants", "named_actives"]:
        csv[col] = csv[col].apply(json.dumps)
    csv.to_csv(OUT / "products.csv", index=False)
    ing_csv = ingredients.copy()
    ing_csv["families"] = ing_csv["families"].apply(lambda v: "; ".join(v))
    ing_csv["concerns"] = ing_csv["concerns"].apply(json.dumps)
    ing_csv.to_csv(OUT / "ingredients.csv", index=False)

    total_tokens = max(sum(method_counts.values()), 1)
    matched = total_tokens - method_counts["unmatched"]
    comp = products.completeness.value_counts().to_dict()
    with_list = comp.get("complete", 0) + comp.get("partial", 0)
    stats = {
        "built": date.today().isoformat(),
        "products": len(products),
        "brands": int(products.brand.nunique()),
        "ingredients": len(vocab_keys),
        "cosing_entries": len(cosing),
        "cureskin_entries": len(cureskin),
        "token_match_rate": round(100 * matched / total_tokens, 2),
        "with_ingredients_pct": round(100 * with_list / len(products), 2),
        "categories": products.category.value_counts().to_dict(),
        "price_min": float(products.price.min()), "price_max": float(products.price.max()),
        "price_median": float(products.price.median()),
        "stores": audit["stores"],
        "currency": "INR",
    }
    write_database(DB_PATH, rows, fams, evid, strengths, ing_rows, CONCERNS, FAMILIES, stats)

    # ------------------------------------------------------------- audit + manual sample
    listed = products[products.completeness.isin(["complete", "partial"])]
    sample = listed.sample(min(50, len(listed)), random_state=7)
    pd.DataFrame([{
        "id": p.id, "brand": p.brand, "name": p.name, "url": p.url,
        "n_ingredients": len(p.ingredients), "n_unmatched": len(p.unmatched),
        "unmatched_tokens": " | ".join(p.unmatched),
        "reviewer_errors_found": "", "reviewer_notes": ""} for p in sample.itertuples()
    ]).to_csv(REPORT / "manual_check_sample.csv", index=False)
    fuzzy_rows = write_fuzzy_audit(fuzzy_counter, matcher)
    todo = write_ingredient_todo(products)
    actives_lines = named_actives_audit(rows, legacy_actives, strengths)
    sample_tokens = int(sample.ingredients.apply(len).sum())
    sample_unmatched = int(sample.unmatched.apply(len).sum())

    pct = lambda v: f"{100 * v / len(products):.1f}%"  # noqa: E731
    lines = [
        "# Data audit — product and ingredient data (objectives O2 and O3)", "",
        f"Generated by `pipeline/build_data.py` on {date.today().isoformat()}.", "",
        "## Sources", "",
        "Products are read from each brand's official Indian online store (public Shopify "
        "catalogue feed plus the product page for the ingredient list), after checking "
        "robots.txt. Prices are the store's INR selling price on the fetch date.", "",
        "| Brand | Store | Fetched | Products in store | Kept |", "|---|---|---|---|---|",
        *[f"| {b} | {s['domain']} | {s['fetched']} | {s['raw']:,} | {s['kept']:,} |"
          for b, s in sorted(audit["stores"].items())], "",
        "## Product table (O2)", "",
        "| Step | Rows |", "|---|---|",
        f"| Products in all brand stores | {audit['raw_products']:,} |",
        f"| Removed: not a single face-care product (bundles, gifts, hair, body, make-up) | "
        f"{audit['out_of_scope']:,} |",
        f"| Removed: no price | {audit['no_price']:,} |",
        f"| Removed: duplicates (same brand + normalised name) | {audit['duplicates_removed']:,} |",
        f"| **Retained products** | **{len(products):,}** |", "",
        f"Target: at least 1,000 products retained → **{'met' if len(products) >= 1000 else 'not met'}** "
        f"({len(products):,}). Indian brand stores list far fewer face-care products than a "
        "multi-brand retailer; more brands can be added in `pipeline/fetch_brands.py`.", "",
        "| Ingredient information | Products | Share |", "|---|---|---|",
        f"| Full INCI list, complete | {comp.get('complete', 0):,} | {pct(comp.get('complete', 0))} |",
        f"| Full INCI list, partly matched | {comp.get('partial', 0):,} | {pct(comp.get('partial', 0))} |",
        f"| Key actives from name/description only | {comp.get('actives', 0):,} | {pct(comp.get('actives', 0))} |",
        f"| No ingredient information | {comp.get('missing', 0):,} | {pct(comp.get('missing', 0))} |", "",
        f"Target: ingredient list present for at least 95% of retained products → "
        f"**{100 * with_list / len(products):.1f}%, {'met' if with_list / len(products) >= .95 else 'not met'}**. "
        "Many brands do not publish the full INCI list online. Products without one are still "
        "matched to concerns through the actives they name, but are excluded whenever a user "
        "sets an ingredient restriction, because the restriction cannot be checked.", "",
        "| Category | Products |", "|---|---|",
        *[f"| {k} | {v:,} |" for k, v in products.category.value_counts().items()], "",
        "## Ingredient matching (O3)", "",
        f"Reference vocabulary: {len(cosing):,} EU CosIng INCI entries plus "
        f"{len(cureskin):,} CureSkin flagged ingredients.", "",
        "| Match method | Tokens | Share |", "|---|---|---|",
        *[f"| {k} | {method_counts[k]:,} | {100 * method_counts[k] / total_tokens:.2f}% |"
          for k in ["exact", "variant", "fuzzy", "unmatched"]], "",
        f"Tokens mapped to a reference entry: **{100 * matched / total_tokens:.2f}%**.", "",
        "Before matching, the parser removes text that is not an ingredient: "
        f"**{dropped['claim']:,} claims** (\"paraben free\", \"IFRA certified\", \"more details\") "
        f"and **{dropped['prose']:,} prose fragments removed** (sentences pasted into the "
        "ingredient field). Compound tokens such as `a (and) b` or `a & b` are split and each "
        "part is matched. Prose fragments and unmatched tokens are still scanned with keyword "
        "rules (`family_of_unmatched`), so a restricted ingredient outside the vocabulary, such "
        "as \"rose oil\", still triggers the restriction filter.", "",
        "*variant* = matched after a synonym (e.g. water → aqua), a spelling variant "
        "(hyphens, spacing, sulph → sulf) or after dropping bracketed common names. "
        f"*fuzzy* = RapidFuzz ratio ≥ {FUZZY_CUTOFF} and the `fuzzy_ok` guard: the numbers "
        "(locants, PEG and CI numbers) must be identical, and the edit must not be a chemical "
        "prefix or suffix (di-, tri-, iso-, methyl, -ate/-ite/-ide). Every fuzzy match is listed "
        f"in `report/fuzzy_matches.csv` ({len(fuzzy_rows)} distinct tokens) for review.", "",
        f"Manual-check sample: {len(sample)} random products with a list, {sample_tokens:,} "
        f"tokens, {sample_unmatched} unmatched. See `report/manual_check_sample.csv`.", "",
        "### Most frequent unmatched tokens", "",
        "| Token | Count |", "|---|---|",
        *[f"| {t.replace('|', '/')} | {v} |" for t, v in unmatched_counter.most_common(25)], "",
        *actives_lines,
        "## Manual ingredient lists (T2.1)", "",
        f"`data/manual/todo_ingredients.csv` lists the {len(todo):,} products that have no full "
        "ingredient list (completeness `actives` or `missing`), Minimalist, The Derma Co, "
        "Foxtale and Pilgrim first, serums, moisturisers, sunscreens and cleansers first within "
        "each brand. Lists copied from the pack or product page go into "
        f"`data/manual/ingredients.csv` (see `data/manual/README.md`); {audit['manual_lists']} "
        "manual lists are used in this build.", "",
        "## Sources considered and rejected", "",
        "- **Sephora US catalogue** (used in the mid-term prototype): real data, but not sold in "
        "India and priced in USD.",
        "- **Amazon, Flipkart, Myntra, Meesho, Nykaa prices**: their terms prohibit automated "
        "collection. The site links to a search for each product on these stores instead. Live "
        "prices need their official partner APIs (Amazon PA-API, Flipkart Affiliate API).",
        "- **Open Beauty Facts (India)**: few products with ingredient lists, no prices.", "",
    ]
    (REPORT / "data_audit.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"products={len(products)} brands={products.brand.nunique()} "
          f"ingredients={len(vocab_keys)} match={100 * matched / total_tokens:.2f}%")
    print("completeness", comp)
    print("categories", products.category.value_counts().to_dict())


if __name__ == "__main__":
    main()
