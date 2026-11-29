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
merge_chrome_parts: added 0 lists, 0 log rows; total lists 286, logged 478, left 0; left per brand none; status found 286, page_error 50, not_found 142; duplicates none; short lists squalane-100 (checked, real)
