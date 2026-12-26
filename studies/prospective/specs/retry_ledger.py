"""Retry ledger with an elapsed budget"""

repo = "requests"
request = """Add Response.retry_ledger(*, budget, limit=30) plus requests.retry_ledger(response, *, budget, limit=30) for offline backfill planning. Walk response.history then response in order. Record a dict with waits (integer seconds), spent and stop. On 429, 502, 503 or 504, take an ASCII decimal Retry-After after trimming whitespace, otherwise use 1,2,4,... by retry position (even a header advances the position). Clamp each to limit. On 3xx reset the backoff to 1 without a wait. On any other status stop immediately with stop equal to that status integer. If adding a wait exceeds budget stop with 'budget' without consuming it. Equal is allowed. If exhausted normally stop is None. Reject negative limit or budget with ValueError before traversal. Never sleep, send or mutate."""
axes = [
    [
        [503, 429],
        [429, 302, 502, 503],
        [503, 200, 429],
        [301, 504, 429, 503],
        [502, 502, 502, 502],
        [200],
        [429, 404],
    ],
    [None, " 04 ", "-2", "1.5", "0"],
    [10, 1, 0, 3, -1],
    [30, 2, 0, -1],
]
mutation = ["n=0 # reset", "n=n # reset"]
anchor = [{"waits": [1, 2], "spent": 3, "stop": None}, True, True]


def exercise(case):
    import requests

    codes, header, budget, limit = case
    responses = []
    for i, code in enumerate(codes):
        r = requests.Response()
        r.status_code = code
        if header is not None and i % 2 == 0:
            r.headers["Retry-After"] = header
        responses.append(r)
    r.history = responses[:-1]

    def call(fn):
        try:
            return fn(budget=budget, limit=limit)
        except ValueError:
            return "invalid"

    a = call(r.retry_ledger)
    b = call(lambda **kw: requests.retry_ledger(r, **kw))
    return [a, a == b, [v.status_code for v in r.history + [r]] == codes]


def install():
    import requests

    def build(response, *, budget, limit=30):
        if min(budget, limit) < 0:
            raise ValueError
        waits = []
        n = 0
        stop = None
        for r in list(response.history) + [response]:
            if 300 <= r.status_code < 400:
                n = 0  # reset
                continue
            if r.status_code not in (429, 502, 503, 504):
                stop = r.status_code
                break
            text = r.headers.get("Retry-After", "").strip()
            delay = min(
                limit, int(text) if text.isascii() and text.isdecimal() else 2**n
            )
            n += 1
            if sum(waits) + delay > budget:
                stop = "budget"
                break
            waits.append(delay)
        return dict(waits=waits, spent=sum(waits), stop=stop)

    requests.retry_ledger = build
    requests.Response.retry_ledger = build
