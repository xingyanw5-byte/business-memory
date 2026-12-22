# Conditional rules

Send UTF-8 JSON to `BM preview` via stdin or `--file path`. In PowerShell use a single-quoted here-string and `$OutputEncoding = [Text.UTF8Encoding]::new($false)`. Keep real proposals outside the repository.

```json
{
  "project": "Harbor Support",
  "decision": "Refund status",
  "when": {"parcel": "received", "refund receipt": "absent"},
  "result": "Needs verification",
  "why": "Warehouse delivery alone cannot confirm a payment.",
  "example": {
    "text": "The warehouse received the parcel. No payment receipt is available.",
    "facts": {"parcel": "received", "refund receipt": "absent"}
  },
  "guards": [
    {"text": "Payment receipt confirmed.", "facts": {"refund receipt": "present"}, "expected": null},
    {"text": "Only delivery was mentioned.", "facts": {"parcel": "received"}, "expected": null}
  ]
}
```

- Conditions use string equality. All conditions must hold. Propose mutually exclusive branches separately. The example covers every condition. A guard's expected value is the correct result for the entire decision. Use null only when no rule should yield a result. Optional source and tags (up to 20) provide provenance and search terms.
- A ready preview returns a token. Duplicate means reuse the existing ID. For blocked, inspect conflicts and checks. When two conditions could both hold with different outcomes, add a genuine distinguishing fact or review whether to replace the old rule.
- To replace, include `"replace":["R_ID"]` in the new proposal. To retire, use a separate proposal such as `{"project":"Harbor Support","decision":"Refund status","retire":["R_ID"],"why":"Process ended"}`.
- Inspect impact.changes. Explain the old and proposed outcomes. Only for changes the user accepts, add the approved expectations to revise, for example `"revise":{"R_ID.0":null}`. Preview again. Never copy required_revision blindly to force a pass.
- Send the same JSON to `BM apply --token TOKEN` after approval. A token checks content and history, not identity. Exit code 2 indicates a blocked check, and 1 indicates an input or storage failure. Check the result before claiming success.
