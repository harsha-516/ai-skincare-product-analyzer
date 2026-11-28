"""
Hand-built reference lists used by the ingredient module (report section 4.3.3).

These lists say which ingredient a product contains and what that ingredient is commonly
used for. They are associations for matching and explanation, not proof that a product
works for a person (gap G6 in the report).
"""

import re

CONCERNS = {
    "acne": "Breakouts and blemishes",
    "oiliness": "Oiliness and shine",
    "pores": "Visible pores",
    "dryness": "Dryness and dehydration",
    "redness": "Redness and sensitivity",
    "dark_spots": "Dark spots and pigmentation",
    "dullness": "Dullness and uneven texture",
    "ageing": "Fine lines and firmness",
    "dark_circles": "Dark circles and puffiness",
    "sun": "Sun protection",
}

# Ingredient families a user can choose to avoid (hard filter in module 4).
FAMILIES = {
    "fragrance": "Added fragrance (parfum)",
    "fragrance_allergens": "EU-listed fragrance allergens",
    "essential_oils": "Essential oils",
    "drying_alcohol": "Drying alcohols",
    "sulfates": "Sulfate surfactants (SLS, SLES)",
    "parabens": "Parabens",
    "silicones": "Silicones",
    "comedogenic": "Highly comedogenic (rating 3 or more)",
    "fungal_acne": "Fungal-acne (Malassezia) triggers",
    "pregnancy_caution": "Pregnancy caution",
    "chemical_filters": "Chemical (organic) UV filters",
    "strong_actives": "Strong actives (retinoids, AHA/BHA, benzoyl peroxide)",
}

# Actives that commonly irritate when started too fast. Lactic acid is left out because it
# is mostly used as a pH adjuster at low levels.
STRONG_ACTIVES = re.compile(
    r"^retinol$|^retinal$|^retinyl retinoate$|^hydroxypinacolone retinoate$|^adapalene$|"
    r"^glycolic acid$|^mandelic acid$|^salicylic acid$|^benzoyl peroxide$")

# Regex on the canonical (lower-case INCI) name -> concerns it is commonly used for, and a
# strength: 1.0 for a targeted active, 0.5 for a supporting ingredient (humectants, soothing
# plant extracts, emollients) that appears in most formulas and so should count for less.
ACTIVES = [
    (r"^salicylic acid$|^betaine salicylate$", ["acne", "oiliness", "pores"], 1.0),
    (r"salix alba.*bark extract", ["acne", "pores"], 0.5),
    (r"^niacinamide$", ["acne", "oiliness", "pores", "redness", "dark_spots"], 1.0),
    (r"^azelaic acid$|potassium azeloyl diglycinate", ["acne", "redness", "dark_spots"], 1.0),
    (r"^benzoyl peroxide$|^sulfur$|^sulphur$", ["acne"], 1.0),
    (r"melaleuca alternifolia", ["acne"], 0.5),
    (r"^zinc pca$|^zinc gluconate$", ["oiliness", "acne"], 1.0),
    (r"^kaolin$|^bentonite$|charcoal powder|^montmorillonite$", ["oiliness", "pores"], 1.0),
    (r"^retinol$|^retinal$|^retinyl retinoate$|^hydroxypinacolone retinoate$|^adapalene$",
     ["ageing", "acne", "dullness"], 1.0),
    (r"^retinyl palmitate$|^bakuchiol$", ["ageing", "dullness"], 0.5),
    (r"^ascorbic acid$|ascorbyl glucoside|ascorbyl phosphate|tetrahexyldecyl ascorbate|"
     r"ethyl ascorbic acid|ascorbyl tetraisopalmitate", ["dark_spots", "dullness"], 1.0),
    (r"^alpha-arbutin$|^arbutin$|^tranexamic acid$|^kojic acid$|^hexylresorcinol$",
     ["dark_spots"], 1.0),
    (r"glycyrrhiza glabra.*root extract", ["dark_spots", "redness"], 0.5),
    (r"^glycolic acid$|^lactic acid$|^mandelic acid$|^gluconolactone$|^lactobionic acid$",
     ["dullness", "pores"], 1.0),
    (r"^sodium hyaluronate$|^hyaluronic acid$|hydrolyzed hyaluronic acid|"
     r"sodium acetylated hyaluronate|^urea$|^polyglutamic acid$|^sodium polyglutamate$",
     ["dryness"], 1.0),
    (r"^glycerin$|^sodium pca$|^betaine$|^trehalose$|^propanediol$|^butylene glycol$",
     ["dryness"], 0.5),
    (r"^ceramide|^phytosphingosine$", ["dryness", "redness"], 1.0),
    (r"^cholesterol$|^squalane$|butyrospermum parkii", ["dryness"], 0.5),
    (r"centella asiatica|^madecassoside$|^asiaticoside$|^colloidal oatmeal$|"
     r"avena sativa.*kernel (flour|extract)", ["redness"], 1.0),
    (r"^panthenol$|^allantoin$|^bisabolol$|^beta-glucan$|camellia sinensis leaf extract|"
     r"^dipotassium glycyrrhizate$|aloe barbadensis", ["redness"], 0.5),
    (r"^palmitoyl (tripeptide|tetrapeptide|pentapeptide|hexapeptide)|acetyl hexapeptide|"
     r"copper tripeptide|^acetyl octapeptide", ["ageing"], 1.0),
    (r"^adenosine$|peptide", ["ageing"], 0.5),
    (r"^caffeine$|^phytonadione$", ["dark_circles"], 1.0),
    (r"^zinc oxide$|^titanium dioxide$|^butyl methoxydibenzoylmethane$|^homosalate$|"
     r"^ethylhexyl salicylate$|^octocrylene$|^ethylhexyl methoxycinnamate$|^benzophenone-3$|"
     r"bis-ethylhexyloxyphenol methoxyphenyl triazine|^ethylhexyl triazone$|"
     r"^diethylamino hydroxybenzoyl hexyl benzoate$|methylene bis-benzotriazolyl|"
     r"^drometrizole trisiloxane$|^terephthalylidene dicamphor sulfonic acid$|"
     r"^polysilicone-15$|^diethylhexyl butamido triazone$", ["sun"], 1.0),
]

CHEMICAL_FILTERS = re.compile(
    r"^avobenzone$|^butyl methoxydibenzoylmethane$|^homosalate$|^octisalate$|"
    r"^ethylhexyl salicylate$|^octocrylene$|^octinoxate$|^ethylhexyl methoxycinnamate$|"
    r"^oxybenzone$|^benzophenone-3$|bis-ethylhexyloxyphenol methoxyphenyl triazine|"
    r"^ethylhexyl triazone$|^diethylamino hydroxybenzoyl hexyl benzoate$|"
    r"methylene bis-benzotriazolyl|^drometrizole trisiloxane$|"
    r"^terephthalylidene dicamphor sulfonic acid$|^polysilicone-15$")
# The same filter names found anywhere inside a raw (unmatched) token, because stores run
# several names together ("ethylhexyl salicylate ethylhexyl triazone"). Hyphens and spaces are
# interchangeable, and a few trade / old names are added.
CHEMICAL_FILTER_ANYWHERE = re.compile(
    "|".join(r"\b" + re.sub(r"[- ]", r"[- ]?", alt.strip("^$")) + r"\b"
             for alt in CHEMICAL_FILTERS.pattern.split("|"))
    + r"|\boctyl methoxycinnamate\b|\boctyl salicylate\b|\bbemotrizinol\b|\bbisoctrizole\b|"
      r"\btinosorb\b|\buvinul\b|\bensulizole\b|\becamsule\b|\bmexoryl\b")

# The 26 fragrance allergens listed in Annex III of EU Regulation 1223/2009.
EU_ALLERGENS = {
    "amyl cinnamal", "amylcinnamyl alcohol", "anise alcohol", "benzyl alcohol",
    "benzyl benzoate", "benzyl cinnamate", "benzyl salicylate", "cinnamal", "cinnamyl alcohol",
    "citral", "citronellol", "coumarin", "eugenol", "farnesol", "geraniol", "hexyl cinnamal",
    "hydroxycitronellal", "hydroxyisohexyl 3-cyclohexene carboxaldehyde", "isoeugenol",
    "alpha-isomethyl ionone", "butylphenyl methylpropional", "limonene", "linalool",
    "methyl 2-octynoate", "evernia prunastri extract", "evernia furfuracea extract",
}

DRYING_ALCOHOLS = {"alcohol", "alcohol denat", "alcohol denat.", "ethanol", "isopropyl alcohol",
                   "sd alcohol", "sd alcohol 40", "sd alcohol 40-b", "denatured alcohol",
                   "methanol"}

# Common spellings -> the name used in CosIng.
SYNONYMS = {
    "water": "aqua", "eau": "aqua", "purified water": "aqua", "deionized water": "aqua",
    "distilled water": "aqua", "fragrance": "parfum", "perfume": "parfum",
    "fragrance (parfum)": "parfum", "parfum (fragrance)": "parfum", "aroma": "parfum",
    "flavor": "aroma", "vitamin e": "tocopherol", "vitamin c": "ascorbic acid",
    "vitamin b3": "niacinamide", "vitamin b5": "panthenol", "pro-vitamin b5": "panthenol",
    "d-panthenol": "panthenol", "dl-panthenol": "panthenol", "hyaluronic acid": "hyaluronic acid",
    "alcohol denat": "alcohol denat.", "denatured alcohol": "alcohol denat.",
    "sd alcohol 40": "alcohol denat.", "sd alcohol 40-b": "alcohol denat.",
    "shea butter": "butyrospermum parkii butter", "aloe vera": "aloe barbadensis leaf juice",
    "glycerine": "glycerin", "vegetable glycerin": "glycerin",
    "tea tree oil": "melaleuca alternifolia leaf oil", "iron oxides": "ci 77491",
    "avobenzone": "butyl methoxydibenzoylmethane", "octisalate": "ethylhexyl salicylate",
    "octinoxate": "ethylhexyl methoxycinnamate", "oxybenzone": "benzophenone-3",
    "witch hazel": "hamamelis virginiana water",
    "ceramide 3": "ceramide np", "ceramide 6 ii": "ceramide ap", "ceramide 1": "ceramide eop",
    # Found in the fuzzy-match audit (report/fuzzy_matches.csv): spellings that fuzzy matching
    # got wrong ("ethyl ascorbic acid" -> diethyl ascorbic acid) or could not reach.
    "ethyl ascorbic acid": "3-o-ethyl ascorbic acid", "titanium oxide": "titanium dioxide",
    "1,3-butylene glycol": "butylene glycol", "1,3 butylene glycol": "butylene glycol",
    "1,2 hexanediol": "1,2-hexanediol", "dexpanthenol": "panthenol", "d panthenol": "panthenol",
    "octyl methoxycinnamate": "ethylhexyl methoxycinnamate",
    "n-butyl resorcinol": "4-butylresorcinol", "butyl resorcinol": "4-butylresorcinol",
    "cica extract": "centella asiatica extract",
    "capric caprylic triglycerides": "caprylic/capric triglyceride",
    "caprylic capric triglycerides": "caprylic/capric triglyceride",
}


# --------------------------------------------------------------------------- unmatched tokens
# Keyword rules for ingredient tokens that did not match the reference vocabulary, so the
# restriction filter still sees e.g. "rose oil" or "fragrance (natural)". Deliberately
# conservative in the safe direction: a false family only hides a product from users who
# avoid that family, a missed one shows them a product they asked to avoid.

# "paraben free", "fragrance-free", "free from essential oils" are claims, not ingredients.
CLAIM_PHRASE = re.compile(
    r"\bfree\s+(from|of)\b[^,.;]*|[\w-]+(\s+&\s+[\w-]+)*[\s-]+free\b|\bfree\b")

ESSENTIAL_OIL_PLANTS = (
    r"rose|lavender|lavandin|tea tree|eucalyptus|peppermint|spearmint|mint|lemon|lemongrass|"
    r"lime|orange|sweet orange|bitter orange|mandarin|tangerine|grapefruit|bergamot|neroli|"
    r"rosemary|geranium|ylang[- ]ylang|jasmine|chamomile|patchouli|sandalwood|clove|cinnamon|"
    r"frankincense|myrrh|palmarosa|cedarwood|juniper|basil|thyme|citronella|vetiver|"
    r"clary sage|sage|fennel|cypress|tulsi|holy basil|lemon balm|ginger|turmeric|"
    # Latin genera that are only used as fragrant (volatile) oils in skincare
    r"lavandula|melaleuca|mentha|citrus|rosmarinus|pelargonium|cananga|jasminum|santalum|"
    r"cymbopogon|boswellia|eugenia caryophyllus|syzygium|cinnamomum|ocimum|salvia|"
    r"rosa damascena|rosa centifolia|pogostemon|cupressus|juniperus|thymus|anthemis|"
    r"chamomilla|matricaria")
# Plant name, optionally a plant part that is distilled (not seed/kernel/fruit carrier oils),
# then "oil". "rosehip oil" and "rose hip seed oil" do not match.
ESSENTIAL_OIL = re.compile(
    rf"\b({ESSENTIAL_OIL_PLANTS})\b[\w\s()-]{{0,40}}?\b(flower|leaf|leaves|peel|bark|herb|"
    rf"wood|root|rind|essential)?\s*oil\b|\bessential oils?\b")
CARRIER_PART = re.compile(r"\b(seed|kernel|nut|fruit|hip|germ)\s+oil\b|\band\b")


def _has_essential_oil(t: str) -> bool:
    # Judge each "<plant> ... oil" span on its own, so "rose oil (and) almond seed oil" still
    # counts, while "rose hip seed oil" or "orange extract (and) jojoba oil" do not.
    return any(not CARRIER_PART.search(m.group(0)) for m in ESSENTIAL_OIL.finditer(t))


def family_of_unmatched(token: str) -> list[str]:
    """Ingredient families for one raw, unmatched ingredient token (keyword rules)."""
    t = CLAIM_PHRASE.sub(" ", token.lower())
    f = set()
    if re.search(r"fragrance|parfum|perfume|\baroma\b", t):
        f.add("fragrance")
    if _has_essential_oil(t):
        f.add("essential_oils")
    if "paraben" in t:
        f.add("parabens")
    if SULFATE.search(t):
        f.add("sulfates")
    if is_drying_alcohol(t):
        f.add("drying_alcohol")
    if SILICONE.search(t):
        f.add("silicones")
    if CHEMICAL_FILTER_ANYWHERE.search(t):
        f.add("chemical_filters")
    flat = t.replace("-", " ")
    if any(a in flat for a in _ALLERGEN_NAMES):
        f.add("fragrance_allergens")
    return sorted(f)


# --------------------------------------------------------------------------- family rules
# Shared by family_of_name (vocabulary entries) and family_of_unmatched (raw tokens), so an
# ingredient gets at least the same families whether or not it matched the vocabulary.

# Other names for EU allergens (aldehyde spellings, old trade names).
ALLERGEN_ALIASES = {"hexyl cinnamaldehyde", "amyl cinnamaldehyde", "cinnamaldehyde", "lyral",
                    "lilial", "oakmoss", "treemoss", "isomethyl ionone"}
_ALLERGEN_NAMES = sorted({a.replace("-", " ") for a in EU_ALLERGENS | ALLERGEN_ALIASES})

# Alcohols that are NOT drying (ethanol-type) alcohols: fatty alcohols (emollients), aromatic
# preservative / fragrance alcohols (benzyl, phenethyl, cinnamyl, anise), polyvinyl alcohol (a
# film former), phenoxyethanol and the ethanolamines.
NOT_DRYING_ALCOHOL = re.compile(
    r"\b(cetyl|stearyl|cetearyl|\w*tearyl|ceto\w*|behenyl|arachidyl|myristyl|lauryl|oleyl|"
    r"isostearyl|lanolin|batyl|brassica|coconut|lignoceryl|octyldodecyl|c\d+(?:[- ]\d+)?|"
    r"polyvinyl|benzyl|phen\w*|cinnam\w*|anise)\b.*\balcohols?\b|phenoxy ?ethanol|ethanolamine")
DRYING_ALCOHOL = re.compile(
    r"^(sd )?alcohol( denat\.?)?$|alcohol denat|denatured (ethyl )?alcohol|\bsd alcohol\b|"
    r"isopropyl alcohol|\bethanol\b|\bethyl alcohol\b|^methanol$")
_PARTS = re.compile(r"\s*(?:\(and\)|\band\b|&|,|/|\+)\s*")


def _alcohol_parts(t: str) -> list[str]:
    return [x.strip(" .()") for x in _PARTS.split(t) if re.search(r"alcohol|ethanol|denat", x)]


def is_drying_alcohol(t: str) -> bool:
    """An ethanol-type alcohol (alcohol denat., SD alcohol, isopropyl alcohol...) in a name."""
    return t.strip() in DRYING_ALCOHOLS or any(
        DRYING_ALCOHOL.search(x) and not NOT_DRYING_ALCOHOL.search(x) for x in _alcohol_parts(t))


def only_non_drying_alcohols(t: str) -> bool:
    """Every alcohol in the name is certainly not a drying one (fatty, benzyl, phenethyl...)."""
    parts = _alcohol_parts(t)
    return bool(parts) and all(NOT_DRYING_ALCOHOL.search(x) for x in parts)


SULFATE = re.compile(
    r"(lauryl|laureth|myreth|coco|cocoyl|cetearyl|trideceth|pareth|lauryl ether|alkyl)"
    r"[- ]sul(f|ph)ate\b|\bsl(e)?s\b")
SILICONE = re.compile(
    r"methicone|siloxane|dimethiconol|silsesquioxane|siloxysilicate|polysilicone|silylate|"
    r"\w*silane\b|\bsilicones?\b")
# Seeds that are steam-distilled for an essential oil (parsley, coriander, fennel, carrot...).
SEED_ESSENTIAL_OIL = re.compile(
    r"\b(carum|coriandrum|foeniculum|daucus carota|pimpinella|cuminum|elettaria|apium|"
    r"anethum|parsley|coriander|fennel|carrot|cumin|cardamom|anise|aniseed)\b.*\bseed oil\b")
# Fixed (carrier) oils, some of which CosIng also lists with a perfuming function.
CARRIER_OIL = re.compile(
    r"\b(cocos nucifera|glycine soja|zea mays|helianthus|olea europaea|prunus|simmondsia|"
    r"ricinus|argania|persea|sesamum|carthamus|oryza|vitis vinifera|macadamia|butyrospermum|"
    r"mineral|paraffinum|coconut|soybean|corn|sunflower|olive|almond|jojoba|castor|argan|"
    r"avocado|sesame|rice bran|grape ?seed)\b")


def _is_essential_oil_name(key: str, function_text: str) -> bool:
    if not re.search(r"\boils?\b", key):
        return False
    if _has_essential_oil(key) or SEED_ESSENTIAL_OIL.search(key):
        return True
    if CARRIER_OIL.search(key):
        return False
    fragrant = re.search(r"perfum|fragranc|aromatic|essential", function_text, re.I)
    return bool(fragrant) and not re.search(
        r"\b(seed|kernel|nut|fruit|germ|hip|bran)\s+oil\b|butter", key)


# Reference rows that are scraped page fragments ('"value":"oil free', 'slug:"...') or claims
# ("alcohol free", "no mineral oil"), not ingredient names. They are left out of the vocabulary.
JUNK_KEY = re.compile(r"[\"{}\[\]$|\\]|^[_\w]+:|^no\s|\bfree\b")


def is_junk_reference_key(key: str) -> bool:
    return bool(JUNK_KEY.search(key))


def family_of_name(key: str, cosing_function: str, cureskin_row: dict) -> list[str]:
    """Ingredient families for one canonical ingredient name.

    The keyword rules of family_of_unmatched always apply, plus CosIng functions and the
    CureSkin flags. CureSkin's drying-alcohol flag is not applied when every alcohol in the name
    is certainly not a drying one (fatty alcohols, benzyl / phenethyl / polyvinyl alcohol).
    """
    f = set(family_of_unmatched(key))
    t = CLAIM_PHRASE.sub(" ", key)
    fn = (cosing_function or "").upper()
    cu_fn = cureskin_row.get("function")
    cu_fn = cu_fn if isinstance(cu_fn, str) else ""
    if key in ("parfum", "aroma", "fragrance") or cureskin_row.get("fragrance") == 1:
        f.add("fragrance")
    if key in EU_ALLERGENS or cureskin_row.get("eu_allergen") == 1:
        f.add("fragrance_allergens")
    if _is_essential_oil_name(t, f"{fn} {cu_fn}"):
        f.add("essential_oils")
    if (cureskin_row.get("alcohol_type") == "drying" and t.strip()
            and not only_non_drying_alcohols(t)):
        f.add("drying_alcohol")
    co = cureskin_row.get("comedogenic")
    if isinstance(co, (int, float)) and co == co and co >= 3:
        f.add("comedogenic")
    if cureskin_row.get("fa_trigger") == 1:
        f.add("fungal_acne")
    if cureskin_row.get("pregnancy_caution") == 1:
        f.add("pregnancy_caution")
    if CHEMICAL_FILTERS.search(key):
        f.add("chemical_filters")
    if STRONG_ACTIVES.search(key):
        f.add("strong_actives")
    return sorted(f)
