# 0003: First scrape of a source is a silent baseline

**Status:** accepted, 2026-12-07

## Decision
The first successful scrape of a source stores every item but returns no IDs
to notify. `source_state.initialized` marks that it happened.

## Alternatives
- **Notify everything on the first run.** Users would get the whole feed
  (10+ old posts) the moment a source is added or the DB is reset.
- **Notify only posts newer than N hours.** Depends on `published_at` being
  correct, and on the server's clock and timezone.

## Why
Users subscribe to get *new* announcements. A flag is simple, needs no time
logic and is easy to test.

## Cost
- A post published between "source added" and "first scrape" is never sent.
- Resetting `source_state` (or the DB) re-baselines silently. That's intended,
  but must be remembered when debugging "why was nothing sent?".
