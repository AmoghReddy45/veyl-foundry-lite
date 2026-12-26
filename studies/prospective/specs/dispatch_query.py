"""Dispatch query rotations"""

repo = "requests"
request = """A courier reuses a prepared GET for regional dispatch. Implement PreparedRequest.rotate_query(changes, *, protect=()) and Session.prepare_rotated(request, changes, *, protect=()). The latter first applies normal session preparation. Return a fresh PreparedRequest, leaving input, headers and session defaults independent. Parse the existing query preserving blanks and pair order. For each distinct key in changes (a list of string key, string-or-None pairs), replace ALL its values at the first old position by the changes for that key in order, ignoring entries up through its last None reset. Unknown keys append in first appearance order. Keys in protect ignore all changes. Names are decoded and case-sensitive. Encode with urlencode, preserve fragment, drop an empty query delimiter. Rotations must compose."""
axes = [
    ["p=1&x=2&p=3", "x=a+b&p=&q=%26", "p=1&P=2", "", "x=0&y=2"],
    [
        [["p", "5"]],
        [["x", None], ["n", "+"], ["x", "z"]],
        [["p", "2"], ["p", None], ["p", "b"]],
        [["p", None], ["x", None]],
        [["ñ", ""], ["p", ""]],
    ],
    [[], ["x"], ["p"]],
    [{}, {"lane": "south"}],
]
mutation = ["if k not in protect:", "if True:"]
anchor = ["https://hub.test/a?p=5&x=2#s", "https://hub.test/a?p=5&x=2#s", True, True]


def exercise(case):
    from requests import Session, Request

    q, changes, protect, defaults = case
    s = Session()
    s.params = defaults.copy()
    r = Request("GET", "https://hub.test/a?" + q + "#s", headers={"X-Hub": "a"})
    p = s.prepare_request(r)
    before = p.url
    a = s.prepare_rotated(r, changes, protect=protect)
    b = p.rotate_query(changes, protect=protect)
    b.headers["X-Hub"] = "b"
    return [
        a.url,
        b.rotate_query([], protect=protect).url,
        p.url == before and s.params == defaults,
        p.headers["X-Hub"] == "a" and a.headers["X-Hub"] == "a",
    ]


def install():
    from urllib.parse import urlsplit, parse_qsl, urlencode
    from requests import Session, PreparedRequest

    def rotate(self, changes, *, protect=()):
        obj = self.copy()
        url = urlsplit(self.url)
        pairs = parse_qsl(url.query, keep_blank_values=True)
        repl = {}
        for k, v in changes:
            if k not in protect:
                if v is None:
                    repl[k] = []
                else:
                    repl.setdefault(k, []).append((k, v))
        out = []
        seen = set()
        for k, v in pairs:
            if k not in repl:
                out.append((k, v))
            elif k not in seen:
                out.extend(repl[k])
            seen.add(k)
        for k, values in repl.items():
            if k not in seen:
                out.extend(values)
        obj.url = url._replace(query=urlencode(out)).geturl()
        return obj

    PreparedRequest.rotate_query = rotate
    Session.prepare_rotated = lambda self, request, changes, *, protect=(): (
        self.prepare_request(request).rotate_query(changes, protect=protect)
    )
