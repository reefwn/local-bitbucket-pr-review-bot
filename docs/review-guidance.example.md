# Team review rules (local — not in git)

Copy this file to `review-guidance/rules.md` on your machine (that directory is
gitignored). Add any other `.md` files under `review-guidance/` — they are all
loaded automatically unless you set `REVIEW_GUIDANCE_PATHS` to an explicit list.

Docker Compose mounts `./review-guidance` into `bot` and `web` at `/app/review-guidance`.

## Shipped team rules (in git)

This repository tracks shared rules under `review-guidance/` (bind-mounted in
Compose). Notable files:

- `review-guidance/api-path-convention.md` — BDMS API path gate for **backend**
  PRs only.
- `review-guidance/dev/frontend-repositories.md` — Bitbucket `repo_slug` list
  where path-convention review is skipped.

Add private overrides under `review-guidance/local/` (gitignored).

## Example conventions

- Flag missing tests on new public APIs as **Important**.
- Treat auth bypass or missing input validation on external endpoints as **Critical**.
- Require error handling on async I/O paths that call third-party APIs.