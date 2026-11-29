"""QA tests for the data pipeline and the built data (read-only on generated files)."""

import csv
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))

import build_data  # noqa: E402
import fetch_brands  # noqa: E402
import merge_chrome_parts as mcp  # noqa: E402

import sources  # noqa: E402

DB = ROOT / "data" / "skincare.db"
PRODUCTS_CSV = ROOT / "data" / "processed" / "products.csv"
MANUAL = ROOT / "data" / "manual"
BRANDS = {"Minimalist", "Pilgrim", "Dot & Key", "Dr. Sheth's", "Foxtale", "Hyphen", "mCaffeine",
          "Plum", "Re'equil", "Deconstruct", "The Derma Co"}
CATEGORIES = {"Cleanser", "Exfoliator", "Eye care", "Face oil", "Lip care", "Mask", "Moisturiser",
              "Serum", "Spot treatment", "Sunscreen", "Toner"}
STATUSES = {"found", "image_only", "not_found", "page_error", "blocked", "out_of_scope"}


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def con():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    yield c
    c.close()


@pytest.fixture(scope="module")
def prods():
    return pd.read_csv(PRODUCTS_CSV, keep_default_na=False)


# --------------------------------------------------------------------------- built data
def test_unique_ids_and_urls(prods, con):
    assert prods.id.is_unique
    assert prods.url.is_unique
    rows = con.execute("SELECT id, url FROM products").fetchall()
    assert len({r["id"] for r in rows}) == len({r["url"] for r in rows}) == len(rows)


def test_prices_valid(con):
    for r in con.execute("SELECT id, price_inr, mrp_inr, effective_price FROM products"):
        assert r["price_inr"] > 0, r["id"]
        assert r["mrp_inr"] is None or r["mrp_inr"] > r["price_inr"], r["id"]
        assert r["effective_price"] == r["price_inr"], r["id"]


def test_urls_https_on_own_store(con):
    for r in con.execute("SELECT id, url, store FROM products"):
        parts = urlsplit(r["url"])
        assert parts.scheme == "https", r["id"]
        assert parts.hostname == r["store"], r["id"]
        assert parts.path.startswith("/products/"), r["id"]


def test_brands_and_categories(con):
    brands = {r[0] for r in con.execute("SELECT DISTINCT brand FROM products")}
    assert brands == BRANDS
    assert "Bare Anatomy" not in brands
    cats = {r[0] for r in con.execute("SELECT DISTINCT category FROM products")}
    assert cats <= CATEGORIES


def test_discontinued_not_in_catalogue(con):
    gone = {r["url"].strip() for r in read_csv(MANUAL / "discontinued.csv")}
    urls = {r[0] for r in con.execute("SELECT url FROM products")}
    assert not gone & urls


def test_manual_lists_give_full_lists(con):
    comp = {r["url"]: (r["completeness"], r["name"])
            for r in con.execute("SELECT url, completeness, name FROM products")}
    for r in read_csv(MANUAL / "ingredients.csv"):
        if r["url"] in comp:
            c, name = comp[r["url"]]
            if "patch" in name.lower():
                continue
            assert c in ("complete", "partial"), (r["url"], c)


def test_manual_ingredients_no_duplicate_urls():
    urls = [r["url"] for r in read_csv(MANUAL / "ingredients.csv")]
    assert not [u for u, n in Counter(urls).items() if n > 1]


def test_csv_and_db_agree(prods, con):
    db = {r["id"]: r["completeness"] for r in con.execute("SELECT id, completeness FROM products")}
    assert len(prods) == len(db)
    assert dict(zip(prods.id, prods.completeness, strict=True)) == db


def test_foreign_keys_and_label_order(con):
    def q(sql):
        return con.execute(sql).fetchall()

    assert not q("SELECT 1 FROM product_ingredients WHERE product_id NOT IN "
                 "(SELECT id FROM products)")
    assert not q("SELECT 1 FROM product_ingredients WHERE ingredient_id NOT IN "
                 "(SELECT id FROM ingredients)")
    assert not q("SELECT 1 FROM product_families WHERE product_id NOT IN (SELECT id FROM products)"
                 " OR family NOT IN (SELECT id FROM families)")
    assert not q("SELECT 1 FROM product_concerns WHERE product_id NOT IN (SELECT id FROM products)"
                 " OR concern NOT IN (SELECT id FROM concerns)")
    assert not q("SELECT 1 FROM ingredient_families WHERE family NOT IN (SELECT id FROM families)")
    # label order is 0..n-1 without gaps or repeats
    bad = q("SELECT product_id FROM product_ingredients GROUP BY product_id "
            "HAVING MIN(position) != 0 OR MAX(position) != COUNT(*) - 1 "
            "OR COUNT(DISTINCT position) != COUNT(*)")
    assert not bad


def test_fts_matches_products(con):
    n = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    assert con.execute("SELECT COUNT(*) FROM products_fts").fetchone()[0] == n
    assert con.execute("SELECT COUNT(DISTINCT product_id) FROM products_fts").fetchone()[0] == n


def test_chrome_log_consistent_with_ingredients():
    log = read_csv(MANUAL / "chrome_log.csv")
    assert {r["status"] for r in log} <= STATUSES
    log_urls = [r["url"] for r in log]
    assert len(log_urls) == len(set(log_urls))
    found = {r["url"] for r in log if r["status"] == "found"}
    ing = {r["url"] for r in read_csv(MANUAL / "ingredients.csv")}
    assert found - ing == set()
    assert ing - found == set()


def test_todo_is_actives_and_missing(prods):
    todo = read_csv(MANUAL / "todo_ingredients.csv")
    expected = set(prods[prods.completeness.isin(["actives", "missing"])].url)
    assert {r["url"] for r in todo} == expected
    assert len(todo) == len(expected)
    by_url = dict(zip(prods.url, prods.completeness, strict=True))
    assert all(by_url[r["url"]] == r["current_completeness"] for r in todo)


# --------------------------------------------------------------------------- parse helpers
def parse(piece):
    return build_data.parse_piece(piece)[0]


def test_split_top_level_nested_and_locants():
    s = "Water, Glycerin (and) Sodium [Hyaluronate, Extra], 1,2-Hexanediol; Tocopherol • Aqua"
    assert build_data.split_top_level(s) == [
        "Water", " Glycerin (and) Sodium [Hyaluronate, Extra]", " 1,2-Hexanediol",
        " Tocopherol ", " Aqua"]
    build_data.split_top_level("a (b, c")  # unbalanced bracket does not crash
    assert build_data.split_top_level("") == [""]
    assert build_data.split_top_level("a)), b") == ["a))", " b"]


def test_clean_token_noise():
    c = build_data.clean_token
    assert c("  Niacinamide 10% ") == "niacinamide"
    assert c("May Contain (+/-): CI 77891") == "ci 77891"
    assert c("Parfum*") == "parfum"
    assert c("Zinc Oxide (nano)") == "zinc oxide"
    assert c("Phenoxyethanol.") == "phenoxyethanol"
    assert c("Aqua Water") == "aqua water"
    assert c("Water -") == "water"


def test_parse_piece_compound_and_ampersand():
    assert parse("C14-22 Alcohols (and) C12-20 Alkyl Glucoside") == [
        "c14-22 alcohols", "c12-20 alkyl glucoside"]
    assert parse("Glycerin & Water") == ["glycerin", "water"]
    assert parse("Tocopherol") == ["tocopherol"]
    assert parse("") == []
    assert parse("   ") == []


def test_parse_piece_trailing_sentences_and_claims():
    ing, prose, claims = build_data.parse_piece("Fragrance*. *IFRA certified")
    assert ing == ["fragrance"] and claims == ["ifra certified"]
    ing, prose, claims = build_data.parse_piece("Paraben free")
    assert ing == [] and claims == ["paraben free"]
    ing, prose, _ = build_data.parse_piece("Phenoxyethanol. This formula helps skin glow")
    assert ing == ["phenoxyethanol"] and prose


def test_parse_piece_locant_typo_and_percent():
    assert parse("1,3. Butylene Glycol") == ["1,3-butylene glycol"]
    assert parse("Salicylic Acid 2%") == ["salicylic acid"]
    assert parse("Water (Aqua)") == ["water (aqua)"]


def test_parse_piece_unicode_dashes():
    # an en/em dash is not an ASCII hyphen; it must not crash and should keep the token
    for dash in ("–", "—", "−"):
        out = parse(f"PEG{dash}40 Hydrogenated Castor Oil")
        assert out and out[0].startswith("peg")
    assert parse("Glycerin -") == ["glycerin"]


def test_parse_piece_drops_prose():
    ing, prose, _ = build_data.parse_piece("which helps to reduce the look of pores")
    assert ing == [] and prose


def test_manual_label():
    m = sources.MANUAL_LABEL
    assert m.sub("", "Ingredients: Water, Glycerin") == "Water, Glycerin"
    assert m.sub("", "Full Ingredients List - Water, Glycerin") == "Water, Glycerin"
    assert m.sub("", "ALL INGREDIENTS: Water") == "Water"
    assert m.sub("", "Complete Ingredient: Water") == "Water"
    assert m.sub("", "Water, Ingredients: x") == "Water, Ingredients: x"
    assert m.sub("", "Ingredientsx Water") == "Ingredientsx Water"


INCI = ("Water, Glycerin, Propanediol, Niacinamide, Sodium Hyaluronate, Phenoxyethanol, "
        "Ethylhexylglycerin, Xanthan Gum")


def test_best_ingredient_list():
    best = sources.best_ingredient_list
    assert best([]) is None
    assert best(["Water, Glycerin", "Great for all skin"]) is None
    assert best([f"Ingredients: {INCI}"]) == INCI
    short = "Water, Glycerin, Propanediol, Niacinamide, Phenoxyethanol, Xanthan Gum"
    assert best([short, "Full Ingredients - " + INCI]) == INCI
    assert best([INCI + ". This serum gives a glow to your face"]) == INCI
    assert "&amp;" not in best([INCI.replace("Water", "Water &amp; Aqua")])


def test_same_store():
    assert fetch_brands.same_store("https://a.com/x", "https://www.a.com/y")
    assert fetch_brands.same_store("https://www.a.com/x", "https://a.com/y")
    assert not fetch_brands.same_store("https://a.com/x", "https://b.com/x")
    assert not fetch_brands.same_store("https://a.com/x", "https://a.com.evil.io/x")
    assert fetch_brands.same_store("https://A.com/x", "https://a.COM/y")


# --------------------------------------------------------------------------- merge_chrome_parts
@pytest.fixture
def merge_env(tmp_path, monkeypatch):
    parts = tmp_path / "parts"
    parts.mkdir()
    paths = {"MANUAL": tmp_path, "PARTS": parts, "ING": tmp_path / "ingredients.csv",
             "LOG": tmp_path / "chrome_log.csv", "TODO": tmp_path / "todo_ingredients.csv",
             "PROGRESS": tmp_path / "chrome_progress.md"}
    for k, v in paths.items():
        monkeypatch.setattr(mcp, k, v)
    mcp.append(paths["TODO"], ["url", "brand"],
               [{"url": f"https://s.com/products/{i}", "brand": "B"} for i in "abcdef"])
    return parts


def write(path, cols, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def u(i):
    return f"https://s.com/products/{i}"


def test_merge_chrome_parts(merge_env, capsys):
    parts = merge_env
    lst = "Water, Glycerin, Niacinamide, Phenoxyethanol, Xanthan Gum, Propanediol"
    log = [
        {"url": u("a"), "brand": "B", "status": "found", "note": "", "checked_on": "d"},
        {"url": u("a"), "brand": "B", "status": "found", "note": "dup", "checked_on": "d"},
        {"url": u("b"), "brand": "B", "status": "found", "note": "", "checked_on": "d"},  # no list
        {"url": u("c"), "brand": "B", "status": "not_found", "note": "", "checked_on": "d"},
        {"url": u("d"), "brand": "B", "status": "weird", "note": "", "checked_on": "d"},
        {"url": u("zzz"), "brand": "B", "status": "found", "note": "", "checked_on": "d"},
    ]
    ing = [{"url": u("a"), "ingredients": lst, "checked_by": "t", "checked_on": "d"},
           {"url": u("a"), "ingredients": lst + ", Extra", "checked_by": "t", "checked_on": "d"},
           {"url": u("e"), "ingredients": lst, "checked_by": "t", "checked_on": "d"}]
    write(parts / "s_log.csv", mcp.LOG_COLS, log)
    write(parts / "s_ingredients.csv", mcp.ING_COLS, ing)
    (parts / "s_notes.md").write_text("note one", encoding="utf-8")

    assert mcp.main() == 1  # problems reported
    out = capsys.readouterr().out
    assert "logged found but no list: " + u("b") in out
    assert "bad status 'weird'" in out
    assert "url not in todo: " + u("zzz") in out
    assert "list without a 'found' log row: " + u("e") in out
    assert [r["url"] for r in read_csv(mcp.LOG)] == [u("a"), u("c")]  # duplicate not repeated
    assert [r["url"] for r in read_csv(mcp.ING)] == [u("a")]
    assert "<!-- merged s_notes.md -->" in mcp.PROGRESS.read_text(encoding="utf-8")

    # second run adds nothing and does not repeat notes
    mcp.main()
    assert len(read_csv(mcp.LOG)) == 2 and len(read_csv(mcp.ING)) == 1
    assert mcp.PROGRESS.read_text(encoding="utf-8").count("merged s_notes.md") == 1


def test_merge_chrome_parts_blank_list(merge_env):
    parts = merge_env
    write(parts / "s_log.csv", mcp.LOG_COLS,
          [{"url": u("a"), "brand": "B", "status": "found", "note": "", "checked_on": "d"}])
    write(parts / "s_ingredients.csv", mcp.ING_COLS,
          [{"url": u("a"), "ingredients": "  ", "checked_by": "t", "checked_on": "d"}])
    assert mcp.main() == 1
    assert not mcp.ING.exists() or read_csv(mcp.ING) == []
    assert not mcp.LOG.exists() or read_csv(mcp.LOG) == []


def test_parse_piece_bracketed_and_without_spaces():
    assert parse("Mineral Oil (&) Ethylene/Propylene/Styrene Copolymer") == [
        "mineral oil", "ethylene/propylene/styrene copolymer"]
    assert parse("Hydrogenated Lecithin(and) Cetyl PG Hydroxyethyl Palmitamide") == [
        "hydrogenated lecithin", "cetyl pg hydroxyethyl palmitamide"]
    assert parse("Citrus Limon (Lemon) Fruit Extract (and)Acer Saccharum Extract") == [
        "citrus limon (lemon) fruit extract", "acer saccharum extract"]
