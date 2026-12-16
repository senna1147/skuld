# Migrations

One-off fixes for machines that already run Skuld. A fresh install never runs them:
the installer marks every existing migration as done (`skuld migrate --seed`).

- Name: `<unix-timestamp>.sh` (`date +%s`), so they run in the order they were written.
- Run by `skuld migrate` (and by `skuld update`) as the user, with `bash -euo pipefail`
  and `SKULD_PATH` set.
- Done markers live in `~/.local/state/skuld/migrations/<name>`.
- Exit status 75 means "not now": the migration stays pending and the run continues.
  Any other non-zero status stops the run so the problem is seen.
- A migration must be safe to run twice and must only touch the user and state layers.
