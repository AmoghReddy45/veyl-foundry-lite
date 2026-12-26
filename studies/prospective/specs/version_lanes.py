"""Choose rollout artifacts per compatible minor line"""

repo = "semver"
request = """Add semver.rollout_lanes(base, versions, *, preview=False, limit=2) with base string or Version and matching Version.rollout_lanes(versions, *, preview=False, limit=2). Accept a one-pass iterable of strings or Version instances. Ignore invalid version strings. Keep only candidates of the same major with precedence strictly greater than base (ignore build metadata for precedence). If base major is 0 restrict to its minor too. Exclude prereleases unless preview is true. Within each surviving minor choose greatest precedence. Ties prefer no build metadata then lexicographically smallest full version string. Return a list of Version objects sorted by minor descending, truncated to limit. Negative limit raises ValueError. Keep existing comparison semantics."""
axes = [
    ["1.0.0", "0.1.0", "1.1.0-rc.1", "1.0.0+a"],
    [
        ["1.1.0", "1.0.1", "2.0.0"],
        ["1.2.3+z", "1.2.3+a", "1.2.3"],
        ["0.1.1", "0.2.0", "0.1.2-rc.2"],
        ["1.1.0-rc.2", "bad", "1.0.0+b"],
        ["1.9.0", "1.10.0", "1.7.0"],
    ],
    [False, True],
    [2, 0, 1, -1, 3],
]
mutation = ["if not preview and v.prerelease:", "if False:"]
anchor = [["1.1.0", "1.0.1"], True]


def exercise(case):
    import semver as s

    base, versions, preview, limit = case
    v = s.Version.parse(base)
    opts = {"preview": preview, "limit": limit}
    try:
        a = s.rollout_lanes(base, iter(versions), **opts)
        b = v.rollout_lanes(
            (s.Version.parse(x) if x != "bad" else x for x in versions), **opts
        )
        return [
            list(map(str, a)),
            all(isinstance(item, s.Version) for item in a)
            and list(map(str, a)) == list(map(str, b)),
        ]
    except ValueError:
        return "invalid"


def install():
    import semver as s

    def lanes(base, versions, *, preview=False, limit=2):
        if limit < 0:
            raise ValueError
        if isinstance(base, str):
            base = s.Version.parse(base)
        by = {}
        for v in versions:
            try:
                v = s.Version.parse(v) if isinstance(v, str) else v
            except ValueError:
                continue
            if not preview and v.prerelease:
                continue
            if (
                v <= base
                or v.major != base.major
                or base.major == 0
                and v.minor != base.minor
            ):
                continue
            by.setdefault(v.minor, []).append(v)
        result = []
        for k in sorted(by, reverse=True)[:limit]:
            best = max(by[k])
            result.append(
                min(
                    [v for v in by[k] if v == best],
                    key=lambda v: (bool(v.build), str(v)),
                )
            )
        return result

    s.rollout_lanes = s.Version.rollout_lanes = lanes
