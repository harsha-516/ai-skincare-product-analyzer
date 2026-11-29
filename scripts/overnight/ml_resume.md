You are resuming the AI photo-analysis work after a restart. Nobody is watching overnight.

1. Read D:\Friends\HArsha\PRJ1\ai-skincare-product-analyzer\docs\AI_MODEL_PLAN.md fully.
2. Work only in the git worktree D:\Friends\HArsha\PRJ1\ai-skincare-ai-photo on branch
   feature/ai-photo-analysis. Check `git log`, `git status` and the files in ml/,
   frontend/public/models/, models/ and report/ to see which tasks of section 7 are already done.
   Do not redo finished work.
3. Carry on from the first unfinished task, following section 0 exactly (local git identity,
   no Co-Authored-By lines, no push, no merge, pytest + ruff before each commit,
   python -I for downloaded files, never trust_remote_code).
4. Never touch the main repo folder's data/manual/, data/skincare.db or
   docs/CHROME_INGREDIENTS_PLAN.md.
5. Skip the manual browser check in section 5 for now (other sessions are using Chrome).
6. If you need something only the user can do (a dataset that needs a login, a decision, a file
   over 95 MB), do not wait: write exactly what is needed to
   D:\Friends\HArsha\PRJ1\ai-skincare-ai-photo\ml\NEEDS_USER.md, finish every task that does
   not depend on it, then stop.
7. At the end write a short status (what is done, numbers, what is left) to
   D:\Friends\HArsha\PRJ1\ai-skincare-ai-photo\ml\STATUS.md.
