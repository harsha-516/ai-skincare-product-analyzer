# dotandkey notes

## 4.1 notes (step 4.1)
- robots.txt: `User-agent: *` allows `/`; no `/products/` disallow. ClaudeBot allowed. Proceeding.
- Product page: under the "Ingredients" tab (pdp-scroll-tabs) there is an accordion "Hero Ingredients" and a "See Full Ingredients" button (ref text). Click it to expand. Read with find/read_page.
- Some products show a notice "ingredient list is currently undergoing a transition" instead of a list: log not_found.
- CORRECTION: the list IS in the DOM (body text, under the See Full Ingredients section, followed by the transition notice). Read it with JS `document.body.innerText` (collapse whitespace, search for the text starting "Aqua,"), in chunks of ~350 chars because tool output truncates. Do NOT rely on leaf-element searches (lists sit in non-leaf nodes). Notice text is only a trailing note, not the list.

2026-11-29 Dot & Key: found 23, image_only 0, not_found 3, page_error 0, blocked 0, out_of_scope 0, left 0
