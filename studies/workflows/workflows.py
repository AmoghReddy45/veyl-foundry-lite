"""New one-function requests. Only the two visible examples go to the coding agents.
Rows are whitespace-separated integers. Semicolons separate records.
"""


def rows(text):
    return [[int(n) for n in row.split()] for row in text.split(";")]


def job(spec, visible, questions, audit, pick, why):
    return dict(
        policy=spec,
        visible=[(rows(x), y) for x, y in visible],
        pool=list(map(rows, questions)),
        audit=list(map(rows, audit)),
        boundary=pick,
        why=why,
    )


JOBS = {
    "seating": job(
        """Seat groups in a workshop of capacity 5. Rows [group,size] in given order. Positive size requests a place and zero cancels a waiting OR seated request. Ignore a positive request if that group is active. Cancelled groups can request anew at the tail. After each row scan all waiting groups oldest first, seating any that fit, skipping those too big without moving them. No partial seating or evictions. Return [number of occupied seats, sum of seated group IDs, first waiting ID or 0].""",
        [("1 3;2 2", [5, 3, 0]), ("7 4;3 3;7 0", [3, 3, 0])],
        [
            "1 4;2 2;3 1",
            "1 4;2 4;3 2;2 0;1 0",
            "1 2;1 3;4 4",
            "4 2;1 3;4 0;4 3;1 0",
            "4 5;3 3;1 1;2 2;4 0",
            "8 2;9 0;7 3;9 1",
        ],
        [
            "4 3;3 4;2 2;4 0;6 1",
            "9 5;6 2;5 3;6 0;6 4;9 0",
            "5 4;7 3;7 1;1 1",
            "2 5;7 1;3 2;1 1;2 0",
            "5 3;2 4;1 1;2 0;5 0;2 4",
            "3 4;6 2;2 3;8 1;3 0;9 1",
        ],
        0,
        "An older oversized request must not block one that fits.",
    ),
    "dispatch": job(
        """Dispatch parcels from node 1 to node 6. Rows [u,v,fee] update a directed graph in order. Nonnegative fee replaces the edge even if higher. Negative removes it. Consider simple paths only (never revisit a node). Choose minimum total fee, then FEWEST edges, then lexicographically smallest complete node sequence. Return that node sequence including both ends or [] when unreachable. Nodes are 1..6.""",
        [("1 2 4;2 6 1;1 6 7", [1, 2, 6]), ("1 5 1;6 5 1", [])],
        [
            "1 2 1;2 6 1;1 6 2",
            "1 2 1;2 6 1;1 2 -1",
            "1 4 1;4 6 2;1 2 2;2 6 1",
            "1 2 0;2 1 0;2 6 0",
            "1 6 1;1 6 8;1 2 3;2 6 1",
            "1 6 -1;1 3 2;3 6 9;1 6 0",
        ],
        [
            "1 2 0;2 3 0;3 6 1;1 5 1;5 6 0",
            "1 3 2;3 6 1;1 6 3;1 6 -1",
            "1 2 1;2 6 1;1 4 2;4 6 0;1 2 6",
            "1 2 4;2 5 1;5 6 1;1 3 0;3 4 1;4 6 5",
            "1 4 1;4 1 2;6 4 0",
            "1 6 3;1 6 0;1 3 0;3 6 0",
        ],
        0,
        "A direct route ties a lexicographically smaller detour.",
    ),
    "edits": job(
        """Apply edits to a numeric setting initially 0. Rows [op,n]. 1 assigns n, 2 undoes up to n actual changes, 3 redoes up to n changes, 4 saves a checkpoint (ignore n) that discards all undo history but preserves redo. Assigning the current value is a no-op, preserving redo. An actual assignment clears redo. Operations beyond available history do nothing. Return [current value, available undo count, available redo count].""",
        [("1 4;1 7;2 1", [4, 1, 1]), ("1 2;2 1;3 1", [2, 1, 0])],
        [
            "1 6;2 1;1 0;3 1",
            "1 2;1 3;2 1;4 0",
            "1 2;1 3;2 9;3 1",
            "1 2;1 2;1 2",
            "1 3;1 4;2 1;1 6",
            "1 9;4 0;2 1",
        ],
        [
            "1 2;1 3;1 4;2 2;4 0;3 1",
            "1 7;1 8;2 1;1 7",
            "1 8;1 0;2 3;3 4",
            "1 2;4 0;1 9;2 3",
            "1 9;1 1;1 8;2 2;1 7;3 1",
            "1 4;2 1;4 0;3 2;2 1",
        ],
        1,
        "Saving after an undo protects the current state while preserving redo.",
    ),
    "stock": job(
        """Manage stock lots. Rows [day,quantity,expiry] already in processing order with nondecreasing days. Before each row discard lots expiring on or before this day. Positive quantity adds a lot only if expiry > day. A negative quantity requests its magnitude, ignoring expiry. Fulfill in full using earliest expiry first, or reject the whole request without consuming anything. Zero just advances time. Return [remaining units, fulfilled units, rejected request count].""",
        [("1 5 4;2 -2 0", [3, 2, 0]), ("1 3 2;3 -1 0", [0, 0, 1])],
        [
            "1 4 2;2 -4 0",
            "1 4 8;2 2 4;3 -3 0;4 0 0",
            "1 2 3;1 -3 0;1 -2 0",
            "2 3 2;2 4 1",
            "1 3 4;1 2 4;2 -5 0",
            "1 -1 0;1 4 3;1 -1 0",
        ],
        [
            "2 4 8;3 3 5;3 -2 0;5 0 0",
            "1 3 6;2 -4 0;3 1 6;4 -4 0",
            "1 2 2;2 3 2;2 -1 0",
            "1 3 8;2 1 4;3 -4 0;4 -1 0",
            "1 2 4;2 3 7;4 -4 0;4 -2 0",
            "3 1 1;3 2 5;5 2 7;7 0 0",
        ],
        0,
        "An order on the expiration date cannot use that lot.",
    ),
    "queue": job(
        """Measure total active service time for tickets. Rows [minute,ticket,op] in arrival order, possibly late. Process by increasing minute. At equal minute process closes (3), then opens (1), then pauses (2), then resumes (4). Open only absent tickets, pause only active ones, resume only paused ones. Closing removes either kind. Ignore invalid transitions. Reopening starts fresh without erasing accrued time. Active intervals are half-open. Times range from 0 through 20. At minute 20 after events, report [total active minutes across all tickets, active ticket count, paused ticket count].""",
        [("2 1 1;8 1 3", [6, 0, 0]), ("3 4 1;6 4 2;10 4 4", [13, 1, 0])],
        [
            "1 7 1;4 7 1;4 7 3",
            "9 1 3;3 1 1",
            "2 1 1;4 1 2;5 1 3;9 1 1",
            "2 1 1;7 1 1;10 1 2",
            "1 2 4;7 2 2",
            "5 2 1;5 3 1;15 2 3",
        ],
        [
            "12 1 3;2 1 1;4 1 2;8 1 4;12 1 1",
            "3 2 1;4 2 4;4 2 2;9 2 2",
            "5 1 1;5 1 2;5 1 3;6 1 4",
            "1 7 1;2 8 1;4 7 2;6 7 3;15 7 1",
            "0 1 1;20 1 3;20 1 1",
            "9 2 4;2 2 2;1 2 1;3 2 2;5 4 3",
        ],
        0,
        "Closing and reopening simultaneously tests precedence.",
    ),
    "contest": job(
        """A contest log has [player,round,score] rows in arrival order. Last row for a player and round replaces previous scores for that pair. A negative score withdraws that round. Players need at least two remaining rounds. If at least three remain, drop exactly one lowest score before scoring. Rank by sum of retained scores descending, then smallest single retained score descending, then player ID ascending. Return all eligible player IDs in ranked order.""",
        [("1 1 5;1 2 4;2 1 9", [1]), ("2 1 8;2 2 1;1 1 3;1 2 4", [2, 1])],
        [
            "2 1 4;2 2 4;1 1 1;1 2 7",
            "2 1 4;2 2 2;2 1 -1",
            "2 1 8;2 1 4;2 2 1;1 1 6;1 2 1",
            "3 1 0;3 2 0",
            "1 1 3;1 2 3;1 3 3;2 1 4;2 2 3",
            "2 1 4;2 2 3;1 1 4;1 2 3",
        ],
        [
            "2 1 2;2 2 5;2 3 5;1 1 1;1 2 9",
            "1 1 4;1 2 3;1 2 -1;2 1 0;2 2 0",
            "3 1 1;3 2 1;3 3 1;3 4 6;1 1 4;1 2 3",
            "3 1 6;3 2 5;3 1 -1;3 1 1;1 1 3;1 2 3",
            "4 1 5;4 1 6;3 1 5;3 2 0;3 2 -1",
            "3 1 5;3 2 4;3 3 1;2 1 4;2 2 5",
        ],
        4,
        "A tied minimum is removed only once.",
    ),
    "monitor": job(
        """Sensor rows [minute,value] may arrive late. Use the last received value for each minute, then sort by minute. Start quiet. Two consecutive HIGH samples (value >= 8) raise one alert and latch it on. Two consecutive LOW samples (value <= 3) clear a latched alert. Consecutive means adjacent minutes with no gap. Middle values and gaps break streaks, never the latch. Return [number of alerts raised, number cleared, 1 if latched else 0].""",
        [("1 9;2 8", [1, 0, 1]), ("1 9;2 9;3 2;4 1", [1, 1, 0])],
        [
            "1 8;3 8",
            "1 9;2 8;2 2",
            "2 9;1 8;6 3;7 3",
            "1 9;2 9;3 9;4 9",
            "1 3;2 3;3 7;4 8",
            "0 8;1 8;2 3;4 3",
        ],
        [
            "0 8;1 9;3 8;4 8;7 3;8 2",
            "1 9;3 9;2 9;2 4",
            "1 9;2 8;3 2;4 5;5 1;6 9;7 9",
            "0 9;1 8;3 1;4 3;5 9;6 8",
            "4 9;1 9;2 3;3 9;3 0",
            "1 8;2 8;3 2;4 1;4 6;5 1",
        ],
        5,
        "A gap in the low streak leaves the alert latched.",
    ),
    "handoff": job(
        """At a depot each parcel starts unassigned. Rows [parcel,from_team,to_team] in given order request a handoff. Team 0 represents unassigned. Accept only when from_team matches current owner, destination differs, and the directed pair (from_team,to_team) has never been accepted before for this parcel. Accepted transfers to 0 are allowed. Only accepted rows change state and consume the pair. Return [accepted count, rejected count, sum of final owner IDs over all parcels].""",
        [("1 0 2;1 2 3", [2, 0, 3]), ("2 1 4;2 0 3", [1, 1, 3])],
        [
            "1 0 1;1 1 0;1 0 1",
            "2 0 1;3 0 1",
            "1 1 2;1 0 1;1 1 2",
            "3 0 0",
            "1 0 2;1 2 1;1 1 2",
            "1 0 3;1 3 3;2 0 0",
        ],
        [
            "1 0 4;1 4 1;1 1 4;1 4 1",
            "1 1 3;1 0 1;1 1 3;2 0 1;2 1 3",
            "5 0 3;5 3 0;5 0 2;5 2 3",
            "1 0 1;2 0 1;1 1 0;2 1 0;2 0 1",
            "4 0 2;4 2 2;4 3 1;4 2 1",
            "3 4 0;3 0 4;3 4 0;3 0 4;3 0 5",
        ],
        2,
        "A rejected handoff cannot consume a future transition.",
    ),
}
