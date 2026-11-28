"""Unit tests for the data pipeline (pipeline/*.py)."""

import sys
from pathlib import Path

import pytest

PIPELINE = Path(__file__).resolve().parents[2] / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))

from sources import EXCLUDE, EXCLUDE_TYPES, category_of  # noqa: E402

# --------------------------------------------------------------------------- category_of
# (title, store product_type, expected category). Titles are real brand-store titles.
CATEGORY_CASES = [
    # Serum-cream textures are moisturisers (T2.3).
    ("Ashwagandha & Alpha Arbutin Melasma Serum Cream - 30g", "Face Cream", "Moisturiser"),
    ("Skin Renew Peptide Retinol Serum-Cream with Peptide & Retinol - 30 ml", "Face Serum",
     "Moisturiser"),
    # A title that says moisturiser beats a store product type of "Serum".
    ("2% Cica Exosomes Oil-Free Moisturizer - 100ml", "Serum", "Moisturiser"),
    # Massage / beauty oils are not face oils unless the title says face (T2.3).
    ("Provitamin D3 Massage Oil", "Skin Care", None),
    ("24K Gold Beauty Oil - 20 ml", "Face Oil", "Face oil"),  # store's own type says face
    ("Rosehip Beauty Face Oil", "", "Face oil"),
    ("Squalane 100% Face Oil", "Skin Care", "Face oil"),
    # SPF lip balms are lip care, not face sunscreen.
    ("Lip Balm SPF 30", "Skin Care", "Lip care"),
    ("Plushie Jelly Lip Balm SPF 50+", "Lip Balm", "Lip care"),
    # Peeling solutions filed under "Face Serum" are still exfoliators.
    ("25% AHA, 2% BHA, 5% PHA Peeling Solution", "Face Serum", "Exfoliator"),
    ("AHA PHA BHA 32% Face Peel", "Skin Care", "Exfoliator"),
    # Acid toners are toners.
    ("2% Salicylic BHA Hydrating Toner - 150ml", "Face Toner", "Toner"),
    # An AHA/BHA serum stays a serum.
    ("AHA BHA Exfoliating Serum", "", "Serum"),
    # "Orange Peel Extract" is an ingredient, not a peel.
    ("2% Vitamin C Gel Daily Face Wash with Rosehip & Orange Peel Extract - 80ml",
     "Face Cleanser", "Cleanser"),
    # Ordinary cases.
    ("1% Hyaluronic Acid Gel Sunscreen For Deep Hydration | SPF 50+ PA++++ - 45 gm", "Sunscreen",
     "Sunscreen"),
    ("Under Eye Cream for Dark Circles with Caffeine & Green Tea - 15 gm", "Under Eye Cream",
     "Eye care"),
    ("Marula Oil 05% Cleansing Oil", "Skin Care", "Cleanser"),
    ("Gentle Exfoliating Face Scrub for Blackheads & Tan Removal - 100 ml", "Face Scrub",
     "Exfoliator"),
    ("2% Sali-Cinamide Hydrocolloid Acne Patches - 36 Patches", "Acne Patch", "Spot treatment"),
    ("Watermelon Clay Mask", "Mask", "Mask"),
    ("Niacinamide 10% Face Serum", "Skin Care", "Serum"),
    ("Cica + Niacinamide Oil-Free Gel Moisturizer For Face", "Moisturiser", "Moisturiser"),
    ("Granactive Retinoid 2% Face Cream", "Skin Care", "Moisturiser"),
    ("Jade Roller - Face Massager", "", None),
]


@pytest.mark.parametrize("title,product_type,expected", CATEGORY_CASES)
def test_category_of(title, product_type, expected):
    assert category_of(title, product_type) == expected


# --------------------------------------------------------------------------- scope filter
# (title, store product_type): not single face-care products, so they must be filtered out.
OUT_OF_SCOPE_CASES = [
    ("100% Mineral Kids Sunscreen | SPF 30+ PA++++ | 75 ml", "Kid's Sunscreen"),
    ("Daily Exfoliating Bathing Bar with 1.5% AHAs, Walnut & Rice - 100 gm", ""),
    ("Ceramide & Vitamin B5 Delicate Cleanser", "Baby Care"),
    ("0.3% Glycolic Acid & Cherry Blossom Frizz Control Serum Creme", "Single"),
    ("Insta Tint! Lip, Cheek & Eye Tint", "Tint"),
    ("Eye Lash Curler", ""),
]


@pytest.mark.parametrize("title,product_type", OUT_OF_SCOPE_CASES)
def test_out_of_scope(title, product_type):
    assert EXCLUDE.search(title) or EXCLUDE_TYPES.search(product_type)


def test_tinted_products_stay_in_scope():
    # "tint" excludes colour cosmetics but must not catch "tinted" sunscreens or lip balms.
    assert not EXCLUDE.search("Korean White Lotus Tinted Sunscreen SPF 50+ PA++++")


# --------------------------------------------------------------------------- bundles
from sources import is_bundle  # noqa: E402


@pytest.mark.parametrize("title", [
    "Tinted Glow Protection | Cherry Lip Balm - 4.5gm & 3% Niacinamide Sunscreen SPF 50+ PA++++ "
    "- 45ml",
    "Sun + Lip Care Duo with Natural Lip Balm - 4.5 gm & 3% Niacinamide Sunscreen - 45 ml",
    "Hydrating Moisturizer (100 gm) + 3% Niacinamide Featherlight Fluid Sunscreen (45 ml) Combo",
    "Lip Balm SPF 50 | Matte Sunscreen",
])
def test_two_product_bundles_are_excluded(title):
    assert is_bundle(title)


@pytest.mark.parametrize("title", [
    "Plushie Jelly Lip Balm SPF 50+",
    "Ceramides + 2% Kojic Acid Tinted Lip Balm (Cherry) | SPF 50 PA++++ | 10 gm",
    "1% Hyaluronic Acid Gel Sunscreen For Deep Hydration | SPF 50+ PA++++ - 45 gm",
    "2 in 1 Moisturizer & Sunscreen | SPF 50 PA++++",
    "2% Salicylic Acid Gel Face Wash with Salicylic Acid & Witch Hazel - 100ml",
])
def test_single_products_are_not_bundles(title):
    assert not is_bundle(title)


# --------------------------------------------------------------------------- parser
import build_data as bd  # noqa: E402


def test_split_top_level_keeps_locant_commas_and_brackets():
    assert bd.split_top_level("aqua, 1,2-hexanediol, glycerin") == [
        "aqua", " 1,2-hexanediol", " glycerin"]
    assert bd.split_top_level("parfum (a, b), aqua; glycerin • niacinamide") == [
        "parfum (a, b)", " aqua", " glycerin ", " niacinamide"]


@pytest.mark.parametrize("raw,expected", [
    ("  Niacinamide 5%* ", "niacinamide"),
    ("Ingredients: Aqua", "aqua"),
    ("Zinc Oxide (nano)", "zinc oxide"),
    ("may contain (+/-): CI 77491", "ci 77491"),
    ("Organic Aloe Barbadensis Leaf Juice®", "aloe barbadensis leaf juice"),
])
def test_clean_token(raw, expected):
    assert bd.clean_token(raw) == expected


def test_parse_piece():
    assert bd.parse_piece("fragrance*. *ifra certified") == (["fragrance"], [], ["ifra certified"])
    assert bd.parse_piece("c14-22 alcohols (and) c12-20 alkyl glucoside")[0] == [
        "c14-22 alcohols", "c12-20 alkyl glucoside"]
    assert bd.parse_piece("paraben free")[0] == []
    assert bd.parse_piece("1,3. butylene glycol")[0] == ["1,3-butylene glycol"]
    tokens, prose, _ = bd.parse_piece("which helps to reduce excess oil on the skin surface")
    assert tokens == [] and prose


# --------------------------------------------------------------------------- matcher
@pytest.fixture(scope="module")
def matcher():
    vocab = {k: {"function": "", "restriction": "", "ref": ""} for k in [
        "aqua", "glycerin", "niacinamide", "butylene glycol", "3-o-ethyl ascorbic acid",
        "diethyl ascorbic acid", "ethylhexylglycerin", "polyacrylate-33", "steareth-20",
        "sodium metabisulfite", "sodium metabisulfate", "peg-40 hydrogenated castor oil",
        "ceramide np", "phospholipids", "titanium dioxide"]}
    return bd.Matcher(vocab, {})


@pytest.mark.parametrize("token,key,method", [
    ("niacinamide", "niacinamide", "exact"),
    ("water", "aqua", "variant"),                          # synonym
    ("glycerin (vegetable)", "glycerin", "variant"),       # bracket dropped
    ("1,3-butylene glycol", "butylene glycol", "variant"),
    ("ethyl ascorbic acid", "3-o-ethyl ascorbic acid", "variant"),  # not diethyl (fuzzy audit)
    ("ceramide-3", "ceramide np", "variant"),
    ("steareth 20", "steareth-20", "variant"),
    ("phospho- lipids", "phospholipids", "variant"),
    ("sodium metabisulphite", "sodium metabisulfite", "variant"),
    ("ethylhexylglycerine", "ethylhexylglycerin", "fuzzy"),
    ("polyacrylate -33", "polyacrylate-33", "variant"),
    ("completely unknown thing", "completely unknown thing", "unmatched"),
])
def test_matcher(matcher, token, key, method):
    assert matcher.match(token) == (key, method)


@pytest.mark.parametrize("token,key", [
    ("peg-60 hydrogenated castor oil", "peg-40 hydrogenated castor oil"),  # numbers differ
    ("diethyl ascorbic acid", "3-o-ethyl ascorbic acid"),                   # di- prefix
    ("ethyl ascorbic acids", "diethyl ascorbic acid"),
    ("sodium metabisulfite", "sodium metabisulfate"),                       # -ite vs -ate
])
def test_fuzzy_guard_rejects_different_chemicals(token, key):
    assert not bd.fuzzy_ok(token, key)


@pytest.mark.parametrize("token,key", [
    ("ethylhexylglycerine", "ethylhexylglycerin"),
    ("c12-15 alkyl benzoat", "c12-15 alkyl benzoate"),
    ("dimethicone cross polymer", "dimethicone crosspolymer"),
    ("aluminium starch octenylsuccinate", "aluminum starch octenylsuccinate"),
])
def test_fuzzy_guard_allows_typos(token, key):
    assert bd.fuzzy_ok(token, key)


def test_fuzzy_match_with_wrong_number_is_unmatched(matcher):
    assert matcher.match("peg-60 hydrogenated castor oil")[1] == "unmatched"


# --------------------------------------------------------------------------- families
from reference import family_of_name, family_of_unmatched, is_junk_reference_key  # noqa: E402


@pytest.mark.parametrize("token,family", [
    ("fragrance (natural)", "fragrance"),
    ("rose oil", "essential_oils"),
    ("lavandula angustifolia (lavender) flower oil", "essential_oils"),
    ("propylparaben", "parabens"),
    ("sodium lauryl sulfate", "sulfates"),      # "sulfate" spelling (was missed: sulph?ate)
    ("sodium laureth sulphate", "sulfates"),
    ("sodium lauryl ether sulfate", "sulfates"),
    ("sodium coco-sulfate", "sulfates"),
    ("alcohol denat.", "drying_alcohol"),
    ("sd alcohol 40-b", "drying_alcohol"),
    ("isopropyl alcohol", "drying_alcohol"),
    ("alcohol denat (and) benzyl alcohol", "drying_alcohol"),
    ("linalool", "fragrance_allergens"),
    ("alpha-isomethyl ionone", "fragrance_allergens"),
    ("hexyl cinnamaldehyde", "fragrance_allergens"),
    ("trimethylsiloxysilicate", "silicones"),
    ("dimethicone crosspolyme", "silicones"),
    # Dr. Sheth's lip balm: two UV filter names run together in one token.
    ("ethylhexyl salicylate ethylhexyl triazone", "chemical_filters"),
    ("avobenzone (and) octocrylene", "chemical_filters"),
    ("homosalate", "chemical_filters"),
])
def test_family_of_unmatched_flags(token, family):
    assert family in family_of_unmatched(token)


@pytest.mark.parametrize("token,family", [
    ("paraben free", "parabens"),
    ("fragrance-free", "fragrance"),
    ("sls free", "sulfates"),
    ("rose hip seed oil", "essential_oils"),
    ("orange extract (and) jojoba oil", "essential_oils"),
    ("phenoxy ethanol", "drying_alcohol"),       # preservative, not ethanol
    ("cetearyl alcohol", "drying_alcohol"),      # fatty alcohol
    ("benzyl alcohol", "drying_alcohol"),        # preservative / allergen
    ("triethanolamine", "drying_alcohol"),
    ("ethylhexylglycerin", "chemical_filters"),
    ("salicylic acid", "chemical_filters"),
    ("silica", "silicones"),
])
def test_family_of_unmatched_no_false_flag(token, family):
    assert family not in family_of_unmatched(token)


def test_family_of_name_drying_alcohol_review():
    drying = {"alcohol_type": "drying"}
    # CureSkin marks these "drying"; they are not ethanol-type alcohols.
    for key in ["benzyl alcohol", "polyvinyl alcohol", "cetearyl alcohol", "batyl alcohol",
                "c14 22 alcohol", "phenethyl alcohol", "phenoxy ethanol", "lanolin alcohol",
                "caprylhydroxamic acid (and) phenethyl alcohol"]:
        assert "drying_alcohol" not in family_of_name(key, "", drying), key
    # Real drying alcohols keep the flag, with or without CureSkin's flag.
    for key in ["alcohol", "alcohol denat.", "ethanol", "isopropyl alcohol", "sd alcohol 40 b",
                "denatured ethyl alcohol"]:
        assert "drying_alcohol" in family_of_name(key, "", {}), key
    # Unsure cases keep CureSkin's flag (under-flagging is the dangerous direction).
    assert "drying_alcohol" in family_of_name("n butyl alcohol", "", drying)
    # Benzyl alcohol is still a fragrance allergen.
    assert "fragrance_allergens" in family_of_name("benzyl alcohol", "PERFUMING", drying)


def test_family_of_name_essential_oils():
    # Rows with only a CureSkin function, which the CosIng-only rule missed.
    assert "essential_oils" in family_of_name("bergamot oil", "", {"function": "Fragrance"})
    assert "essential_oils" in family_of_name("mentha piperita (peppermint) oil", "", {})
    assert "essential_oils" in family_of_name("carum petroselinum seed oil", "",
                                              {"function": "Fragrance, Perfuming"})
    assert "essential_oils" in family_of_name("aniba rosodora wood oil", "",
                                              {"function": "Astringent, Fragrance"})
    # Carrier oils that CosIng lists as perfuming are not essential oils.
    for key in ["cocos nucifera oil", "glycine soja oil", "zea mays oil",
                "helianthus annuus seed oil"]:
        assert "essential_oils" not in family_of_name(key, "FRAGRANCE, PERFUMING", {}), key


def test_family_of_name_other_families():
    assert family_of_name("parfum", "PERFUMING", {}) == ["fragrance"]
    assert "silicones" in family_of_name("cyclopentasiloxane", "", {})
    assert "silicones" in family_of_name("polysilicone-15", "", {})
    assert "chemical_filters" in family_of_name("polysilicone-15", "", {})
    assert "sulfates" in family_of_name("ammonium laureth sulfate", "", {})
    assert "parabens" in family_of_name("methylparaben", "PRESERVATIVE", {})
    assert "comedogenic" in family_of_name("isopropyl myristate", "", {"comedogenic": 5})
    assert family_of_name("glycerin", "HUMECTANT", {}) == []


@pytest.mark.parametrize("key", ['"value":"alcohol free', "alcohol free", "no mineral oil",
                                 'slug:"plum green tea alcohol free toner 200 ml',
                                 "oil & make up|paraben", 'option_display_name:"retinol"'])
def test_junk_reference_keys(key):
    assert is_junk_reference_key(key)


@pytest.mark.parametrize("key", ["alcohol denat.", "1,2-hexanediol", "peg/ppg-18/18 dimethicone",
                                 "caprylic/capric triglyceride", "parfum (fragrance)"])
def test_real_reference_keys(key):
    assert not is_junk_reference_key(key)


# --------------------------------------------------------------------------- named actives
def test_named_actives_title_and_description():
    title = "Natural Lip Balm for Chapped Lips | SPF 50 PA++++"
    desc = ("Meet our lip balm with SPF 50. It helps fade lip pigmentation in 30 days. "
            "Enriched with Kojic Acid, Ceramides and Tri-Peptides for soft lips.")
    got = {n: s for n, _, s in bd.named_actives(title, desc)}
    assert got == {"Kojic Acid": 0.5, "Ceramides": 0.5, "Peptides": 0.5}


def test_named_actives_title_wins():
    got = {n: s for n, _, s in bd.named_actives(
        "2% Kojic Acid Lip Balm", "Formulated with Kojic Acid and Hyaluronic Acid.")}
    assert got == {"Kojic Acid": 1.0, "Hyaluronic Acid": 0.5}


@pytest.mark.parametrize("sentence", [
    "Unlike retinol, it is gentle on skin.",
    "Pair it with our Vitamin C serum for best results.",
    "Use with a niacinamide serum.",
    "Use it instead of salicylic acid cleansers.",
    "Fades dark spots like kojic acid does.",      # no containment cue
])
def test_named_actives_ignore_non_containment_sentences(sentence):
    assert bd.named_actives("Daily Moisturiser", sentence) == []


def test_built_products_respect_named_active_strengths():
    """In the built CSV, only title actives can give a targeted (1.0) concern."""
    import json

    import pandas as pd

    csv = Path(__file__).resolve().parents[2] / "data" / "processed" / "products.csv"
    products = pd.read_csv(csv)
    lip = products[products.name.str.contains("Barrier Repair Hydrating Lip Balm", regex=False)]
    assert len(lip)
    for r in lip.itertuples():
        # "sun" is 1.0 from SPF in the name; no active in the title, so nothing else is 1.0.
        strengths = json.loads(r.concern_strength)
        assert strengths.get("sun") == 1.0
        assert all(s <= 0.5 for c, s in strengths.items() if c != "sun")
    sheth = products[products.name.str.contains("Ceramide & Vitamin C Lip Balm", regex=False)]
    assert len(sheth) and all("chemical_filters" in f for f in sheth.families)
    assert not products.name.str.contains("Cherry Lip Balm - 4.5gm &", regex=False).any()


# --------------------------------------------------------------------------- manual lists
def test_manual_label_strips_only_a_leading_label():
    from sources import MANUAL_LABEL

    assert MANUAL_LABEL.sub("", "Ingredients: Squalane") == "Squalane"
    assert MANUAL_LABEL.sub("", "Full ingredients list - Aqua, Glycerin") == "Aqua, Glycerin"
    assert MANUAL_LABEL.sub("", "Squalane, Retinal") == "Squalane, Retinal"


def test_hand_copied_lists_count_as_full_lists():
    """Lists in data/manual/ingredients.csv are full lists even with no water or preservative
    (anhydrous serums) or a single ingredient (pure oils)."""
    import csv

    import pandas as pd

    root = PIPELINE.parent
    with (root / "data" / "manual" / "ingredients.csv").open(encoding="utf-8") as f:
        manual = {r["url"] for r in csv.DictReader(f) if r["ingredients"].strip()}
    products = pd.read_csv(root / "data" / "processed" / "products.csv")
    built = products[products.url.isin(manual)]
    assert len(built) > 0
    # Acne patches list device materials (hydrocolloid) that the matcher cannot verify, so the
    # restriction filter correctly treats them as unchecked.
    built = built[~built.name.str.contains("Patch", case=False)]
    not_full = built[~built.completeness.isin(["complete", "partial"])]
    assert not_full.empty, not_full[["name", "completeness"]].to_string()


# --------------------------------------------------------------------------- fetch_brands
def test_same_store_rejects_cross_domain_redirect():
    from fetch_brands import same_store

    assert same_store("https://bareanatomy.com/products.json", "https://www.bareanatomy.com/x")
    assert not same_store("https://bareanatomy.com/products.json", "https://innovist.com/")
