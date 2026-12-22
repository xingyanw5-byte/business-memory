# Reference notes

KB and BM share a local plaintext SQLite database in `~/.business-memory`. Set BUSINESS_MEMORY_HOME to an independent data directory for other stores. Keep it outside source control. Project names provide logical separation within one user's database.

## Preview a note

```json
{
  "project": "Harbor Support",
  "kind": "Workflows",
  "title": "Return follow-up",
  "body": "Check order status first, then confirm the refund with the payment provider.",
  "source": "Confirmed by the project owner",
  "tags": ["refund", "returns"]
}
```

Use Profile, Preferences, Business knowledge, Corrections, Workflows or Time limits. For executable conditions, use BM instead. Add optional start and until dates in YYYY-MM-DD format only when known. Both endpoints are inclusive in local time. Do not assume a collection date is the effective date.

1. Check for related notes. Send UTF-8 JSON to `KB preview` through stdin or `--file path`. On PowerShell set `$OutputEncoding = [Text.UTF8Encoding]::new($false)`.
2. For an approved ready preview pass the same JSON to `KB apply --token TOKEN`. Tokens detect stale proposals and cannot prove consent. A duplicate references the existing entry. Resolve blocked entries before retrying.
3. A replacement adds `"replace":"K_ID"` to the complete new note. Changes are immediate within one project. To retire, preview and apply `{"retire":"K_ID","reason":"Process ended"}`. Check for semantic conflicts even when titles differ. Expiration never revives older versions.
4. Use `KB report ID --event "stable-id"` to record a confirmed repeat once per event. Use a sanitized unique ID. Counts belong to the current version. Do not infer past counts or count lookups.

## Inspection

- `KB overview` distinguishes active, inactive (scheduled and expired) and archived_versions (replaced or retired). To include scheduled and expired entries use `KB find --project "name" --include-inactive`. Use timeline or BM history for older versions.
- `KB export` writes an offline HTML snapshot of current entries. Refresh it after edits and date changes. `KB backup` creates and checks an independent SQLite copy. Both are private.
