"""Small, hand-computed ledgers. Never import or run the submitted solver here."""

import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
NAMES = ("invoice", "ledger", "audit")


def read(name):
    return [json.loads(s) for s in (FIXTURES / name).read_text().splitlines()]


@dataclass
class Case:
    name: str
    rule: str
    streams: list
    gold: dict


def cases():
    a, b = [read(f"stream_public_{letter}.ndjson") for letter in "ab"]
    # In stream A, the first two rows are the plan and the 100 API calls.
    original = {n: read(f"expected/{n}.jsonl") for n in NAMES}
    yield Case(
        "original",
        "A:2 counted once, A:3 corrected by A:4, B:2 removed by B:3. Orion = 100 + 3 × 12.",
        [a, b],
        original,
    )
    for name, start, cents in [
        ("move_start", "01:00:01", 200),
        ("exact_start", "01:00:00", 100),
    ]:
        gold = deepcopy(original)
        change = dict(a[0], effective_at=f"2026-02-02T{start}Z")
        gold["audit"][5]["effective_date"] = "2026-02-02"
        if cents == 200:
            gold["ledger"][1].update(plan="starter", gross_cents=200)
            gold["invoice"][1]["subtotal_cents"] = 236
        yield Case(
            name,
            f"A:2 at 01:00:00 UTC vs A:1 effective {start}. Orion = {cents} + 36.",
            [[change, *a[1:]], b],
            gold,
        )

    extra = dict(a[1], event_id="u-orion-extra", units=7)
    gold = deepcopy(original)
    gold["ledger"][1].update(
        units=107, gross_cents=107, events=[a[1]["event_id"], extra["event_id"]]
    )
    gold["invoice"][1]["subtotal_cents"] = 143
    yield Case(
        "same_line",
        "B:6 adds seven calls to A:2. One API line, 107 + 36 cents.",
        [a, [*b, extra]],
        gold,
    )

    tomorrow = dict(
        extra, occurred_at="2026-02-03T01:00:00Z", arrived_at="2026-02-03T01:01:00Z"
    )
    gold = deepcopy(original)
    gold["ledger"].append(
        dict(
            gold["ledger"][1],
            bill_date="2026-02-03",
            gross_cents=7,
            units=7,
            events=[extra["event_id"]],
        )
    )
    gold["invoice"].append(
        dict(gold["invoice"][1], bill_date="2026-02-03", line_count=1, subtotal_cents=7)
    )
    yield Case(
        "next_day",
        "B:6 belongs to Feb 3. Feb 2 stays at 136 cents.",
        [a, [*b, tomorrow]],
        gold,
    )

    gold = deepcopy(original)
    gold["ledger"].insert(
        0,
        dict(
            gold["ledger"][1],
            account_id="acct_new",
            plan="starter",
            units=7,
            gross_cents=14,
            events=[extra["event_id"]],
        ),
    )
    gold["invoice"].insert(
        0,
        dict(
            gold["invoice"][1], account_id="acct_new", line_count=1, subtotal_cents=14
        ),
    )
    yield Case(
        "new_account",
        "B:6 has no plan. Seven calls at 2 cents each.",
        [a, [*b, dict(extra, account_id="acct_new")]],
        gold,
    )

    gold = deepcopy(original)
    gold["audit"][1]["duplicate_count"] = 2
    yield Case(
        "third_copy",
        "A:2, B:1 and B:6 share one ID. Count two duplicates.",
        [a, [*b, a[1]]],
        gold,
    )

    # Additional policy edges are independent of the original eight mutants.
    # Single stream, conflicting quantities, plan ties, UTC date and unordered corrections.
    stamp = "2026-02-02T01:00:00Z"
    plan = dict(a[0], event_id="p1", effective_at=stamp)
    upgrade = dict(plan, event_id="p2", plan="enterprise")
    usage = dict(
        a[2],
        event_id="u1",
        event_time="2026-02-01T20:00:00-05:00",
        arrived_at=stamp,
        quantity=4,
    )
    first = dict(a[3], event_id="c1", target_event_id="u1", corrected_quantity=6)
    second = dict(first, event_id="c2", corrected_quantity=8)
    sequence = [second, upgrade, dict(usage, quantity=9), plan, first, usage]
    gold = {
        "ledger": [
            dict(
                original["ledger"][2],
                events=["u1"],
                plan="enterprise",
                units=8,
                gross_cents=80,
            )
        ],
        "invoice": [dict(original["invoice"][1], line_count=1, subtotal_cents=80)],
        "audit": [
            dict(
                original["audit"][0],
                event_id="c1",
                target_event_id="u1",
                from_units=4,
                to_units=6,
            ),
            dict(
                original["audit"][0],
                event_id="c2",
                target_event_id="u1",
                from_units=6,
                to_units=8,
            ),
            dict(original["audit"][1], event_id="u1"),
            dict(original["audit"][5], event_id="p1", effective_date="2026-02-02"),
            dict(
                original["audit"][5],
                event_id="p2",
                effective_date="2026-02-02",
                plan="enterprise",
            ),
        ],
    }
    yield Case(
        "ties",
        "A:3 and A:6 resolve to 4. Corrections c1 then c2 give 8. Plan p2 applies at the UTC boundary. 8 × 10 cents.",
        [sequence],
        gold,
    )

    removed = dict(b[2], target_event_id="u1")
    yield Case(
        "deleted",
        "A:1 removes A:3. No correction or billing survives.",
        [[removed, first, usage]],
        {
            "ledger": [],
            "invoice": [],
            "audit": [dict(original["audit"][6], target_event_id="u1")],
        },
    )
    yield Case(
        "empty",
        "An empty input yields three empty files.",
        [[]],
        {n: [] for n in NAMES},
    )
