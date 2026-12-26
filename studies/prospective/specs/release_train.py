"""Release train planning across prerelease gates"""

repo = "semver"
request = """Add semver.release_train(base, events, *, channel='rc') taking a version string or Version, and Version.release_train(events, *, channel='rc'). Consume a one-shot iterable of event strings and return a list of Version objects, one after each event. Keep the input unchanged. major/minor/patch always bump that numeric component with standard lower-component reset and clear metadata, even on prereleases. stage on a stable version first increments patch and sets channel.1. On a prerelease keep the numeric core and use channel.1, except a current prerelease exactly channel.N increments its decimal counter. ship strips prerelease/build. undo reverts the last non-undo step, removing it from history, staying at the base if empty. Unknown events raise ValueError with the offending event as sole arg."""
axes = [
    ["1.2.3", "1.0.0-rc.2+job", "0.1.0-beta.9", "2.3.0+job", "1.2.0-rc.hotfix"],
    [
        ["stage", "ship"],
        ["stage", "stage", "undo"],
        ["major", "minor", "patch"],
        ["undo", "stage", "undo", "undo"],
        ["ship", "stage", "undo"],
        ["minor", "oops"],
    ],
    ["rc", "beta", "preview"],
]
mutation = ["if history:cur=history.pop()", "if False:cur=history.pop()"]
anchor = [["1.2.4-rc.1", "1.2.4"], True, True]


def exercise(case):
    import semver as s

    base, events, channel = case
    obj = s.Version.parse(base)
    try:
        a = s.release_train(base, iter(events), channel=channel)
        b = obj.release_train(iter(events), channel=channel)
        return [
            [str(x) for x in a],
            all(isinstance(x, s.Version) for x in a)
            and list(map(str, a)) == list(map(str, b)),
            str(obj) == base,
        ]
    except ValueError as e:
        return ["invalid", e.args[0]]


def install():
    import semver as s

    def train(base, events, *, channel="rc"):
        cur = s.Version.parse(base) if isinstance(base, str) else base
        history = []
        out = []
        for event in events:
            if event == "undo":
                if history:
                    cur = history.pop()
            else:
                history.append(cur)
                if event in ("major", "minor", "patch"):
                    cur = getattr(cur, "bump_" + event)()
                elif event == "ship":
                    cur = cur.finalize_version()
                elif event == "stage":
                    if not cur.prerelease:
                        cur = cur.bump_patch()
                    parts = (cur.prerelease or "").split(".")
                    n = (
                        int(parts[1]) + 1
                        if len(parts) == 2
                        and parts[0] == channel
                        and parts[1].isdigit()
                        else 1
                    )
                    cur = s.Version(
                        cur.major, cur.minor, cur.patch, channel + "." + str(n)
                    )
                else:
                    raise ValueError(event)
            out.append(cur)
        return out

    s.release_train = s.Version.release_train = train
