# Billing replay contract · revision 2

Input is one or more UTF-8 NDJSON streams. A stream may be empty. Accept repeated `--input` flags and write the three files under `--output`. See [A](fixtures/stream_public_a.ndjson) and [B](fixtures/stream_public_b.ndjson) for the field shapes. All supplied timestamps include a timezone. All dates, comparisons and day differences use UTC. Quantities and monetary values are integers. Every rule here concerns this teaching example.

## State transitions

1. Read all events. Group globally by event ID. Keep one representative and record the number of additional copies in a single duplicate audit row, including on conflicting payloads. For a conflict, keep the lexicographically smallest compact serialization of the raw event using Python `json.dumps(row, sort_keys=True, separators=(",", ":"))`. This artificial tie break makes the exercise deterministic. An actual billing service would need an explicit conflict policy.
2. Accept the legacy `type`, `occurred_at`, `units`, `corrected_units` shape and the newer `event_type`, `event_time`, `quantity`, `corrected_quantity` shape. A plan change supplies `effective_at`.
3. A tombstone supersedes all corrections to its usage. Drop that usage and emit only the earliest applicable tombstone by time then ID. Ignore corrections and tombstones with unknown targets. For surviving usage, apply corrections in ascending event time then ascending ID. Audit each transition, recording previous and new units.
4. At usage time choose the latest effective plan for that account, including equality. Break equal effective times by greatest event ID. Default to starter. Audit all plan changes, even unused ones.
5. Charge on the usage date. For surviving usage arriving on a later UTC date, audit the date difference in days.

| Cents per unit | API call | Storage GB day | Seat day |
|---|---:|---:|---:|
| starter | 2 | 15 | 120 |
| growth | 1 | 12 | 90 |
| enterprise | 1 | 10 | 70 |

## Artifact contract

The linked examples specify field names and types. Do not add or omit fields. Use UTF-8 JSON objects with unique sorted keys, one per line, no blank records. Whitespace between tokens may vary between implementations. Repeating the same logical input in any stream or row order must yield identical bytes for each artifact. An empty result is a zero-byte file.

- [ledger.jsonl](fixtures/expected/ledger.jsonl) groups by billing date, account, service and plan. Sort by those fields in that order. Sum units and gross cents. Sort contributing event IDs.
- [invoice.jsonl](fixtures/expected/invoice.jsonl) has one USD invoice per account per billing date. Sort by billing date then account. Count ledger lines and sum their gross cents.
- [audit.jsonl](fixtures/expected/audit.jsonl) records the five event kinds illustrated in the fixture. Sort by kind then event ID.

Only well-formed inputs with known plans and services, nonnegative integral quantities, and the event shapes above are in scope. This exercise omits taxation, rounding, partial failures and live posting.
