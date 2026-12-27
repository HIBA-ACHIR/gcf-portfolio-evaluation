# Contributing

1. Branch from `main`: `git switch -c feature/short-description`.
2. Make small commits with imperative messages, such as `Add disbursement check`.
3. Run `ruff check .`, `pytest` and, if results change, `gcfeval run`; commit the
   regenerated `reports/`.
4. Open a pull request and fill in the template. CI must pass before merging.
5. If `main` moved, run `git fetch` and `git rebase origin/main`, resolve conflicts, and
   regenerate `reports/` instead of merging it by hand.
