# Team review rules (local — not in git)

Copy this file to `review-guidance/rules.md` on your machine (that directory is
gitignored). Add any other `.md` files under `review-guidance/` — they are all
loaded automatically unless you set `REVIEW_GUIDANCE_PATHS` to an explicit list.

Docker Compose mounts `./review-guidance` into `bot` and `web` at `/app/review-guidance`.

## Example conventions

- Flag missing tests on new public APIs as **Important**.
- Treat auth bypass or missing input validation on external endpoints as **Critical**.
- Require error handling on async I/O paths that call third-party APIs.