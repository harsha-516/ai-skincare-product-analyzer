2026-11-28 Minimalist: found 36, image_only 0, not_found 0, page_error 0, blocked 0, out_of_scope 0, left 0 (Squalane is a single-ingredient product, flagged short but real)
2026-11-28 The Derma Co: found 99, image_only 0, not_found 3, page_error 17, blocked 0, out_of_scope 0, left 0 (3 not_found: eye cream list identical to snail face wash; SPF kojic lip balm list cut off; neither verified; 3-niacinamide foaming wash mixed list)
2026-11-28 Foxtale: found 35, image_only 0, not_found 15, page_error 20, blocked 0, out_of_scope 0, left 0 (most not_found pages have no Full Ingredient List section; some redirect to home)
2026-11-28 Pilgrim: found 0, image_only 0, not_found 65, page_error 0, blocked 0, out_of_scope 0, left 0 (pages show key ingredients only; no full INCI list found on any of 65 pages checked)
2026-11-28 Hyphen: found 31, image_only 0, not_found 5, page_error 5, blocked 0, out_of_scope 0, left 0 (5 pages 404 (3 Charms balms, mango lipscreen, Charms orchid); some pages list no full INCI; sunscreen/cleanser shades may share lists)

<!-- merged bareanatomy_notes.md -->
# bareanatomy notes

## Status (2026-11-28) - stopped, waiting for user
- robots.txt (bareanatomy.com): allows all; no Disallow for /products/.
- Every bareanatomy.com product URL tried (hyaluronic serum, retinol night cream, 10% vitamin C serum) redirects to innovist.com.
- Hyaluronic serum: lands on innovist.com home (= page_error rule).
- Retinol night cream: lands on innovist.com/products/retinol-night-cream, titled "Chemist at Play" (another brand's storefront). Not logged: unclear whether this counts as the brand's own page.
- No rows written to bareanatomy_log.csv or bareanatomy_ingredients.csv yet.

<!-- merged deconstruct_notes.md -->
# Deconstruct (thedeconstruct.in) - notes
- robots.txt: `User-agent: *` Allow: / ; product pages allowed.
- Full list sits in a closed `<details>` block titled "PRODUCT INGREDIENTS" (below the description). It is in the DOM when collapsed: read with `find` / `read_page` (text cut at ~100 chars) or JS `textContent` of the `<details>` (full text).

<!-- merged dotandkey_notes.md -->
# dotandkey notes

## 4.1 notes (step 4.1)
- robots.txt: `User-agent: *` allows `/`; no `/products/` disallow. ClaudeBot allowed. Proceeding.
- Product page: under the "Ingredients" tab (pdp-scroll-tabs) there is an accordion "Hero Ingredients" and a "See Full Ingredients" button (ref text). Click it to expand. Read with find/read_page.
- Some products show a notice "ingredient list is currently undergoing a transition" instead of a list: log not_found.
- CORRECTION: the list IS in the DOM (body text, under the See Full Ingredients section, followed by the transition notice). Read it with JS `document.body.innerText` (collapse whitespace, search for the text starting "Aqua,"), in chunks of ~350 chars because tool output truncates. Do NOT rely on leaf-element searches (lists sit in non-leaf nodes). Notice text is only a trailing note, not the list.

<!-- merged drsheths_notes.md -->
# drsheths notes

<!-- merged mcaffeine_notes.md -->
# mCaffeine notes

Robots (mcaffeine.com/robots.txt): User-agent * allows / and /products/ (only cart, checkout, account, orders, admin, search, collections filter params disallowed). No block on product pages.

## Where the list is (checked on first products, 2026-11-28)
- Product page has tabs (Offers / Details / FBT / Reviews / FAQ's). Clicking Details and FAQ's adds no ingredient text.
- Page text, DOM and JSON-LD contain no INCI list ("Aqua," / "Phenoxyethanol" etc. absent). Only nav menu "SHOP BY INGREDIENT" matches the word.
- Product gallery has only the front photo (no back-of-pack image).
- Checked: 2% Salicylic Acid Serum, Green Tea 15% Vit C Serum, Anti-Ageing Night Cream, Daily Glow Sunscreen -> all not_found.
- Accordions on product page (face wash): Description, Why should you buy it?, How to use it? -> no Ingredients accordion, no INCI text.
- Face wash "ingredients" text is marketing blurb (e.g. "White Water Lily ... soothing") -> not a full list.
- Checked all 35 mCaffeine products (text/DOM search for INCI terms, Details/FAQ/accordions, product gallery images). No full list found on any product page -> all not_found.

## Progress
2026-11-28 mCaffeine: found 0, image_only 0, not_found 35, page_error 0, blocked 0, out_of_scope 0, left 0. Brand done; caveat: no list anywhere on site as checked, a person should eyeball 2-3 pages.

<!-- merged plum_notes.md -->
# Plum (plumgoodness.com) - notes
- robots.txt: `User-agent: *` Allow: / ; product pages allowed. Robots also asks agents to use UCP/MCP for shopping actions; this run only reads product pages, no shopping actions.
- Full list is in an "Ingredients" section (with a "Key ingredients" block above it). List text starts with `Aqua,` and ends with the preservatives (e.g. `Disodium EDTA`). Read with `find` / `read_page`, or get_page_text for the section if cut off.

<!-- merged reequil_notes.md -->
# reequil notes

## Where the list is (step 4.1)
- robots.txt: allows /products/ for all agents. Shopify store, redirects to www.reequil.com.
- Product page: "All Ingredients" block (h2 + text). Full list is in the DOM as a <p> starting with AQUA; read with JS textContent (not cut off). Not needed to click.
- Text is complete (ends with the last preservative, not truncated).

## Progress
2026-11-28 Re'equil: found 21, page_error 1 (gift 6gm sunscreen URL redirects to home), left 0. Mini and gift variants show the same list as full size. Acne gel list starts with Neopentyl Glycol Diheptanoate (no Aqua first on page).
