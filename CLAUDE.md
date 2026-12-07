# CLAUDE.md: UniWA Alerts + Rewind
 
Context for Claude Code. Read this first in every session.
 
## How to help me (most important)
 
I'm Stylianos Spanos, a 3rd-year Informatics & Computer Engineering student at UniWA (Athens) and co-lead of GDG on Campus UniWA. This is a **solo learning project** for SRE / infrastructure / platform internships (Google SRE, CERN IT, NVIDIA). I must be able to explain every line in an interview.
 
- **Teach, don't do.** Explain concepts, trade-offs and the "why". Review my code and manifests, and point out bugs and security issues.
- **Do not write Kubernetes YAML, Helm templates or the Go controller (Rewind) unless I ask explicitly.** For Python services, prefer hints, small snippets and reviews over full files.
- Suggest the **next small step**. Don't dump whole files or scaffold large parts of the repo unprompted.
- When I make a design choice, remind me to record it in `docs/decisions/` (what, alternatives, why).
- Keep costs low: k3d locally; EC2 only at the end, shut down when idle.
My background: Python (FastAPI, SQLAlchemy, pytest), AWS + Terraform, Docker, GitHub Actions, PostgreSQL, Linux, some Go and C. I'm learning Kubernetes with k3d.
 
## The project
 
**UniWA Alerts:** a small multi-service app that sends students new university announcements on Telegram, filtered by what each user follows. It runs on Kubernetes with real users (GDG members first, target 30+).
 
**Rewind:** my own Go controller that records every cluster change and, when an alert fires, ranks recent changes as likely causes. Separate repo, generic (knows nothing about UniWA Alerts).
 
**Phase 3:** an AI on-call agent using Rewind, logs and metrics, behind strict guardrails. Only after everything else is done.
 
Interview story: *"I ran a real service for students on Kubernetes and built change-aware incident tooling for it."*
 
## Sources (decided)
 
| Source | Status | How |
| --- | --- | --- |
| ice.uniwa.gr (department site) | **v1** | WordPress RSS: `https://ice.uniwa.gr/feed/`. Dedup key = post ID from `<guid>` (`?p=27279`). Categories come from the feed; category list via `/wp-json/wp/v2/categories`. |
| eClass course announcements | v2, maybe | Open eClass per-course RSS (`/modules/announcements/rss.php?c=<COURSE>`). **Open courses only.** Never store users' UniWA passwords. Check whether a per-user feed token exists; ask the eClass admin before automating any login. |
| Academic email | Out of scope | Per-user credentials; doesn't fit a multi-user service. |
 
Scraping rules: one request per source every ~5 min, conditional requests (`If-Modified-Since` / `ETag`), clear User-Agent with contact info, respect robots.txt and terms.
 
## Architecture
 
```
ice.uniwa.gr feed → scraper → Postgres (announcements)
                        └→ Redis Stream (announcement_id only)
                                 → notifier → matches subscriptions → Telegram
Telegram user → webhook → api → Postgres (users, subscriptions)
```
 
| Service | Role | Replicas |
| --- | --- | --- |
| `scraper` | Polls sources, `INSERT … ON CONFLICT (source_id, external_id) DO NOTHING RETURNING id`, `XADD` new IDs | **1** (Deployment, long-running loop). More would double load on the site. Must still be safe if two overlap briefly (rolling update): the unique constraint handles it. |
| `notifier` | `XREADGROUP` → load announcement → match → send → `XACK` | 1+ (consumer group) |
| `api` | Telegram webhook: `/start`, `/follow`, `/unfollow`, `/list`, `/delete`. Verifies Telegram `secret_token` header. | 2+ with HPA (user-facing) |
| `web` | Optional settings page | — |
| PostgreSQL | Users, subscriptions, announcements, deliveries | StatefulSet + PVC |
| Redis | Streams queue | Deployment/StatefulSet |
 
Key design decisions:
- **Scrape everything, filter in the notifier.** Subscriptions = source, category, or keyword.
- **Greek normalisation** on both sides before keyword match: lowercase, strip accents, final ς → σ (`alerts_core/text.py`, unit-tested first).
- **Queue carries only the ID.** Postgres is the source of truth.
- **First scrape of a source is a silent baseline:** rows stored, nothing notified (no archive flood). `source_state.initialized` tracks it.
- **Edited posts are ignored:** `DO NOTHING` never updates a stored row.
- **Conditional requests:** `source_state` keeps `etag` / `last_modified`; they're saved in the same transaction as the new rows. No DB connection is held during the HTTP fetch.
- **Empty feed = error** (`EmptyFeed`), never "0 new posts": catches silent upstream breakage (chaos scenario 9).
- **Exactly-once-ish delivery:** `deliveries` row (unique `announcement_id, chat_id`, status `pending` → `sent`) before/after Telegram call; `XACK` only after sending; reclaim stuck messages with `XAUTOCLAIM`. The pending→crash window is an at-least-once vs at-most-once trade-off. I decide and document it.
- Telegram 429 → respect `retry_after`, exponential backoff with jitter.
- Delivery latency SLI = `sent_at − published_at` from `deliveries`.
- Local dev for the `api` webhook: Telegram polling mode or a `cloudflared` tunnel; real webhook once on EC2 with Ingress + TLS.
Every service: config via env vars, JSON logs to stdout, `/healthz` + `/ready`, Prometheus `/metrics`, graceful SIGTERM shutdown, no in-memory state.
 
Privacy: store only Telegram chat ID + subscriptions; `/delete` erases the user; short GDPR note.
 
## Tech choices
 
- Python 3.12+, **uv workspace** (`pyproject.toml` per package + root `uv.lock`; no `requirements.txt`).
- FastAPI, Pydantic, `pydantic-settings`, `structlog`, `prometheus-client`.
- SQLAlchemy 2.0 async + **asyncpg**; Alembic (`alembic init -t async`). Speed isn't the reason; at this scale it doesn't matter.
- `httpx` + `feedparser` for scraping; `redis-py` for Streams; plain `httpx` against the Telegram Bot API (no wrapper library).
- pytest, pytest-asyncio, respx (mock HTTP). Tests never hit ice.uniwa.gr; use `tests/fixtures/ice_feed.xml`. DB integration tests run only when `TEST_DATABASE_URL` is set (they drop all tables: use `alerts_test`, never `alerts`).
- ruff (lint + format). Greek-letter "ambiguous character" rules (RUF001–003) are disabled.
- Docker multi-stage, non-root; GitHub Actions → GHCR.
- k3d (1 server + 2 agents) → later k3s on 2–3 EC2 nodes via Terraform.
- kube-prometheus-stack (Prometheus, Grafana, Alertmanager), Traefik Ingress, Helm.
- Rewind: Go, `client-go` informers, `pgx`.
## Repo layout
 
```
uniwa-alerts/
├── pyproject.toml            # uv workspace root (members: packages/*, services/*)
├── uv.lock
├── docker-compose.yml        # local dev: postgres (host port 5433) + redis + services
├── Makefile
├── alembic.ini               # no URL inside; migrations/env.py reads DATABASE_URL
├── .env / .env.example       # .env is gitignored
├── packages/alerts-core/     # shared code, import name: alerts_core
│   └── src/alerts_core/      # settings, logs, db, models, text (later: ops)
├── migrations/               # Alembic; runs once as a k8s Job / Helm hook, never on service start
├── services/
│   ├── scraper/src/scraper/  # main, settings, fetch, scrape, store, plaintext, sources/{base,ice}.py (later: queue)
│   ├── notifier/src/notifier/# main, consumer, matcher, telegram
│   └── api/src/api/          # main, routes/{webhook,health}.py, commands
├── deploy/{k8s,helm/uniwa-alerts,terraform}/
├── observability/            # dashboards, alert rules, slos.md
├── chaos/                    # failure-scenario scripts
├── docs/{BRIEF.md,decisions/}
└── .github/workflows/
rewind/                       # separate repo
oncall-agent/                 # separate repo (phase 3)
```
 
Conventions:
- Name modules by purpose. **No `utils.py` / `helpers.py`.** Shared code only if 2+ services need it.
- Build images from the repo root: `docker build -f services/<svc>/Dockerfile .`
- In Docker: `uv sync --frozen --no-dev --package <svc>`.
- `sources/` is an interface: a new source = one new file returning announcements in the same shape.
- Config: `DATABASE_URL`, `LOG_LEVEL` (shared, `CoreSettings`); `SCRAPER_*` (scraper only). `SCRAPER_USER_AGENT` is required and must carry contact info.

Local dev:
- Port 5432 on this machine belongs to a system PostgreSQL service. The compose DB is on **5433**; don't touch the system one.
- `make db` → `make migrate` → `make scrape`. `make test`, `make lint`, `make fmt`.
- Reset: data only `TRUNCATE announcements, source_state RESTART IDENTITY`; schema `alembic downgrade base && make migrate`; everything `make db-reset` (deletes the volume, including `alerts_test`).
## Build order (thin vertical slices)
 
1. **Now (Dec):** `alerts-core` (settings, db, models, text) + migrations + `scraper` for ice.uniwa.gr + Postgres in docker-compose. JSON logs, `/healthz`, `/metrics`.
   - Done: alerts-core, Alembic (first migration), scraper loop with conditional requests, JSON logs, SIGTERM shutdown, tests (unit + DB integration).
   - Left: `git init`, `/healthz` + `/metrics`, scraper Dockerfile, check `robots.txt`.
2. Deploy that slice to **k3d by hand** (Postgres StatefulSet, scraper Deployment, ConfigMap, Secret, probes, limits). Break it on purpose.
3. Redis + `notifier` (Telegram to me only). Compose first, then cluster.
4. `api` + sign-ups/subscriptions. Launch to GDG members.
5. Helm chart, NetworkPolicies (default deny), HPA on `api`, Prometheus/Grafana, SLOs ("99% of new announcements delivered within 10 min", "API availability 99.5%"), CI to GHCR.
6. **Rewind** (weeks 5–7): informers → diffs → Postgres → `/timeline`, `/suspects` → Grafana annotations. Failure-scenario scripts.
7. AI agent + guardrails (weeks 8–10). Finish 1–6 first.
8. k3s on EC2 with Terraform; README with diagram, results table, demo GIF (week 11).
## Rewind: notes to keep honest
 
- Read-only ClusterRole (get/list/watch). **RBAC can't limit Secrets to metadata:** list/watch on `secrets` exposes values to the controller. Use metadata-only informers (`k8s.io/client-go/metadata`) so values never enter the process, document the trade-off, make Secret watching optional.
- `managedFields` gives the **field manager** (e.g. `kubectl-client-side-apply`, `helm`), not the human user. Real identity needs API server audit logs.
- `/suspects` ranking: same service > same namespace > cluster-wide; change type (image, config, resources, network); time proximity; default window 15 min.
- Evaluation is self-graded (I inject the failures). Add a naive baseline ("most recent change wins") and some unplanned real incidents.
- Leader election via `Lease` if it ever runs with more than one replica.
## Failure scenarios (chaos/)
 
1 bad image tag (notifier) · 2 wrong Redis URL in ConfigMap · 3 memory limit too low (scraper OOMKilled) · 4 deleted/misnamed Service · 5 NetworkPolicy blocks api → Postgres · 6 Secret rotated with wrong DB password · 7 replicas scaled to 0 · 8 bad readiness probe path · 9 upstream HTML/feed changes (scraper silently finds nothing) · 10 Telegram rate limiting (queue backs up) · 11 Postgres PVC full · 12 node drained/killed · 13 CPU limit too low under load · 14 wrong timezone/env causing duplicate notifications · 15 prompt injection in logs (agent only)
 
Each: a script that injects, waits, records the result.
 
## Phase 3 agent guardrails
 
Read-only RBAC for the agent; action allow-list (`rollout undo`, `scale`, `rollout restart`); human Approve/Reject in Telegram/Discord; separate executor with narrow write permissions; logs treated as untrusted data (truncated, delimited, never instructions), tested with malicious log lines; full audit log.
 
## CV metrics to collect
 
- Rewind: root cause in top 3 for X/N scenarios; median query time; vs baseline.
- Agent: correct diagnosis X/N; median time to diagnosis; correct action X/N; prompt-injection attempts blocked X/10; zero unsafe actions.
- App/platform: real users; SLO compliance over a month; p95/p99 delivery latency; recovery time when a node dies.
 
