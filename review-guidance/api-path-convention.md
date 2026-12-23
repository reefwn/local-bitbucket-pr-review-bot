# BDMS API paths — review gate (robot / PR review)

## Applicability

The review prompt includes the Bitbucket **`repo_slug`**.

- **Skip this entire file** when `repo_slug` is listed in
  `review-guidance/dev/frontend-repositories.md`. Do not raise API path
  convention issues as Critical or Important on those frontend/portal
  repositories.
- **Apply** the rules below for backend services, helm, and other non-frontend
  repositories.

---

**When:** Any PR adds or changes HTTP routes (Nest `@Controller`, Express router, OpenAPI paths, helm `*_URL` env vars, or HTTP client URLs to bedee/corporate/merchant services).

**Reject** if any check below fails unless the PR documents an approved exception (ticket + owner sign-off).

## 1. Path shape

Full path must match:

```text
/{service-prefix}/[v{N}/]{audience}/{resource...}
```

| Part | Rule |
|------|------|
| `service-prefix` | Matches `GLOBAL_ENDPOINT` / Kong service name (e.g. `customer-profile`, `corporate-engine`). |
| `v{N}` | Only if this service already uses URI versioning (`enableVersioning(URI)`). If present, **audience comes after** `v{N}`. |
| `audience` | Must be an allowed segment (see §2). |
| `resource` | Controller path; no duplicate service prefix. |

**Reject examples:**

- `/{service}/customers/{id}` (no audience)
- `/{service}/auth/signup` (segment `auth` is not allowed)
- `/{service}/internal/v1/...` (version before audience)
- `/{service}/profile/...` when policy is `internal/profile` or a Kong segment

## 2. Allowed `audience` segments

Must be exactly one of:

`public` · `authen` · `corpauthen` · `admin` · `corpadmin` · `provider` · `merchant` · `internal`

Plus **exempt:** `health` (and documented ops paths like `metrics` if already used on that service).

Anything else → **reject** (treat as legacy unless PR migrates callers and removes old path).

## 3. Caller type vs segment

| Caller | Required segment |
|--------|-------------------|
| Browser / mobile app / public web via Kong | `public`, `authen`, `provider`, `admin`, `merchant`, or `corp*` as appropriate — **not** `internal` |
| Service-to-service (in-cluster, BFF→backend, worker→API) | `internal` (or existing versioned `v{N}/internal/...`) |
| Same behavior, two entrypoints | OK: `public/...` + `internal/...` sharing one use case; **reject** unscoped duplicate |

**Reject:** FE or portal env/constants pointing at `.../internal/...`.

## 4. Helm / env URL vars (`th-bdms-helm`, `value-*.yml`, service `.env`)

- Base URL = `http://{host}:{port}/{service-prefix}` only (no trailing resource).
- Code or env builds the rest: `/[v{N}/]{audience}/...`.
- **Reject:** base URL missing service prefix, or full path in env **and** same path appended in code.
- **Reject:** customer-profile (and similar) URLs still using legacy paths (`/customers/`, `/auth/`) without `internal/` or an allowed Kong segment when the route was migrated.

## 5. Versioned services

If the PR touches **corporate-engine** (or any service with `/v1/` in existing callers):

- Paths must use `.../{service-prefix}/v1/{audience}/...`.
- **Reject** new `.../v1/customers/...` or `.../employee/...` without `internal` (or correct audience) after `v1`.

## 6. Legacy / migration PRs

**Reject** if the owning service removes legacy routes but the PR does **not** update all consumers in the same release train (other services, helm env vars, tests).

**Accept** migration PRs only when:

- New paths use allowed segments, and
- Linked consumer/helm PRs exist or are listed in the description with merge order.

## 7. Quick review commands

- Grep new paths: `@Controller(`, `router.`, `` `/${...}` ``, `*_URL`, `http://.*-bdapp`.
- Flag: `customers/`, `auth/`, `old-`, missing `internal/`/`public/`/`authen/`/etc. right after prefix or after `v1/`.

## Robot verdict

| Result | Action |
|--------|--------|
| **Compliant** | Approve API path aspects; note version segment if applicable. |
| **Non-compliant** | **Request changes** — cite failing rule (§1–§6) and show expected path pattern. |
| **Unclear** | Ask: service name, caller (FE vs internal), whether service uses `/v1`. |

---

**One-line rule:** `/{service}/[vN/]{public|authen|provider|admin|merchant|internal|corp*}/resource` — never bare `/{service}/customers` or `/{service}/auth`; `internal` only for backends; `vN` before audience when versioning exists.