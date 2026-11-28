You are resuming an ingredient-collection worker after a restart. Other sessions run at the
same time on other brands. Your brands are given in the prompt that sent you here.

Read docs/CHROME_INGREDIENTS_PLAN.md fully and follow its rules (sections 4, 5, 8), with these
changes:

1. Work ONLY on your brands, in the order given. Never touch other brands' products.
2. Do NOT write to data/manual/ingredients.csv, data/manual/chrome_log.csv,
   data/manual/chrome_progress.md or docs/CHROME_INGREDIENTS_PLAN.md. For each brand write only
   to your own files in data/manual/parts/ (create them if missing):
   - <slug>_ingredients.csv  header: url,ingredients,checked_by,checked_on  (found lists only)
   - <slug>_log.csv          header: url,brand,status,note,checked_on        (every product)
   - <slug>_notes.md         brand notes from step 4.1, and at the end one progress line as in
                             step 4.3. If notes already exist, read them and follow them.
3. Skip any url already in data/manual/chrome_log.csv or in your own <slug>_log.csv. If every
   product of your brands is already logged, go straight to step 9.
4. For each product do step 4.2, one page at a time, and write the result straight away with
   Python's csv module. Never batch writes up.
5. Copy lists exactly as written. If text is cut off, use screenshot + zoom. If unsure it is the
   full list, log not_found with a note rather than guess.
6. Never accept cookies, allow notifications, sign in, add to cart, type into a form, or try to
   get past a CAPTCHA or block. Follow section 8.
7. Open and use only your own new browser tab. If browser actions fail with "Couldn't determine
   which page", wait 10 seconds and retry once; if it keeps failing after 3 tries, write a line
   "<date> <brand>: stopped, browser not responding" to your <slug>_notes.md and stop.
8. Keep context small: read the list with JS innerText or find + read_page on one element, not
   full get_page_text; screenshots at scale 0.5 only when needed. If your context gets above
   about 70%, run /compact and carry on.
9. When your brands are done, run: python pipeline/merge_chrome_parts.py
   and write its output summary as the last line of each of your <slug>_notes.md files.
