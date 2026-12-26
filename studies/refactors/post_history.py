"""Link both exploratory locks to the published original result and its receipt."""

from ledger import git
from parents import ROOT, read, require


def check():
    prev = read(ROOT / "timeline.json")["selection"]
    prefix = "studies/refactors/"
    for rev, names, hidden in [
        ("544b0131b8b75ebe06b912a03a60a98079795a1a", ["design.json"], "records"),
        (
            "5cc8667ee912cbcc98c69f376e4530e87992405e",
            ["records/manifest.json", "TABLES.md"],
            "diagnostic",
        ),
        (
            "27ccecd8090b767bfe746bb97c3645753d870578",
            ["CHALLENGE.md", "challenge-lock.json"],
            "diagnostic",
        ),
        (
            "8d4266e1ecef9d936a9d9d9322c8cd0e912eb3d6",
            ["challenge-receipt.json"],
            "diagnostic",
        ),
        (
            "17d232e59eade31394556e8fe25402c90321fc64",
            [
                "diagnostic/outcomes.json",
                "diagnostic/questions.json",
                "diagnostic/projections.json",
                "TRANSFER_PLAN.md",
                "transfer-lock.json",
            ],
            "transfer",
        ),
        (
            "f3605e322d2a2e20b0a91bc9abf4c3b7306f78de",
            ["transfer-receipt.json"],
            "transfer",
        ),
    ]:
        require(git("rev-parse", rev + "^").decode().strip() == prev, "parent drift")
        for name in names:
            require(
                git("show", rev + ":" + prefix + name) == (ROOT / name).read_bytes(),
                name + " drift",
            )
        require(not git("ls-tree", "--name-only", rev, "--", hidden), "early results")
        prev = rev
    git("merge-base", "--is-ancestor", prev, "HEAD")
    print("Both exploratory commitments and selections follow the primary result.")


if __name__ == "__main__":
    check()
