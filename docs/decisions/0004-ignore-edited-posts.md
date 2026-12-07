# 0004: Edited posts are ignored

**Status:** accepted, 2026-12-07

## Decision
Announcements are inserted with
`ON CONFLICT (source_id, external_id) DO NOTHING RETURNING id`. A stored row is
never updated, and only truly new rows are notified.

## Alternatives
- **Upsert with a content hash, no re-notify.** Keeps stored text current but
  adds `content_hash` / `updated_at` columns and more logic.
- **Upsert and re-notify on change.** Users get spammed by typo fixes.

## Why
- Simplest correct dedup; `RETURNING` gives exactly the new IDs to queue.
- Safe when two scraper pods overlap during a rolling update: the unique
  constraint decides, and only one pod gets each new ID.
- The link always points to the live post, so users see the current text.

## Cost
- Stored title and summary can go stale. Matters if keyword matching ever runs
  on old rows, or if an edit adds a keyword after the first scrape.
- Revisit if users report missed "updated" announcements.
