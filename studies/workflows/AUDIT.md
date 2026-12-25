# All 48 audit decisions

This supplementary check came after the run. [Alternative algorithms](audit_check.py) take only the inputs and compute a short witness. They share an author with the frozen rules and did not change the study. The blind model’s answer appears even when it disagrees. A model disagreement alone does not decide which answer is correct.

## Seating

Seat groups in a workshop of capacity 5. Rows [group,size] in given order. Positive size requests a place and zero cancels a waiting OR seated request. Ignore a positive request if that group is active. Cancelled groups can request anew at the tail. After each row scan all waiting groups oldest first, seating any that fit, skipping those too big without moving them. No partial seating or evictions. Return [number of occupied seats, sum of seated group IDs, first waiting ID or 0].

**A1** · Input `[[4, 3], [3, 4], [2, 2], [4, 0], [6, 1]]`

Frozen rule and supplementary check `[3, 8, 3]` · Blind model `[5, 14, 0]` · **Disagree**

Seated group IDs [2, 6]. Waiting in order [3]. Free seats 2.

**A2** · Input `[[9, 5], [6, 2], [5, 3], [6, 0], [6, 4], [9, 0]]`

Frozen rule and supplementary check `[3, 5, 6]` · Blind model `[5, 15, 0]` · **Disagree**

Seated group IDs [5]. Waiting in order [6]. Free seats 2.

**A3** · Input `[[5, 4], [7, 3], [7, 1], [1, 1]]`

Frozen rule and supplementary check `[5, 6, 7]` · Blind model `[5, 13, 0]` · **Disagree**

Seated group IDs [1, 5]. Waiting in order [7]. Free seats 0.

**A4** · Input `[[2, 5], [7, 1], [3, 2], [1, 1], [2, 0]]`

Frozen rule and supplementary check `[4, 11, 0]` · Blind model `[5, 10, 0]` · **Disagree**

Seated group IDs [1, 3, 7]. Waiting in order []. Free seats 1.

**A5** · Input `[[5, 3], [2, 4], [1, 1], [2, 0], [5, 0], [2, 4]]`

Frozen rule and supplementary check `[5, 3, 0]` · Blind model `[5, 7, 0]` · **Disagree**

Seated group IDs [1, 2]. Waiting in order []. Free seats 0.

**A6** · Input `[[3, 4], [6, 2], [2, 3], [8, 1], [3, 0], [9, 1]]`

Frozen rule and supplementary check `[4, 23, 2]` · Blind model `[5, 11, 0]` · **Disagree**

Seated group IDs [6, 8, 9]. Waiting in order [2]. Free seats 1.

## Dispatch

Dispatch parcels from node 1 to node 6. Rows [u,v,fee] update a directed graph in order. Nonnegative fee replaces the edge even if higher. Negative removes it. Consider simple paths only (never revisit a node). Choose minimum total fee, then FEWEST edges, then lexicographically smallest complete node sequence. Return that node sequence including both ends or [] when unreachable. Nodes are 1..6.

**A1** · Input `[[1, 2, 0], [2, 3, 0], [3, 6, 1], [1, 5, 1], [5, 6, 0]]`

Frozen rule and supplementary check `[1, 5, 6]` · Blind model `[1, 2, 3, 6]` · **Disagree**

Minimum fee 1 over 2 edges. Ordered by fee, length and complete path.

**A2** · Input `[[1, 3, 2], [3, 6, 1], [1, 6, 3], [1, 6, -1]]`

Frozen rule and supplementary check `[1, 3, 6]` · Blind model `[1, 6]` · **Disagree**

Minimum fee 3 over 2 edges. Ordered by fee, length and complete path.

**A3** · Input `[[1, 2, 1], [2, 6, 1], [1, 4, 2], [4, 6, 0], [1, 2, 6]]`

Frozen rule and supplementary check `[1, 4, 6]` · Blind model `[1, 2, 6]` · **Disagree**

Minimum fee 2 over 2 edges. Ordered by fee, length and complete path.

**A4** · Input `[[1, 2, 4], [2, 5, 1], [5, 6, 1], [1, 3, 0], [3, 4, 1], [4, 6, 5]]`

Frozen rule and supplementary check `[1, 2, 5, 6]` · Blind model `[1, 3, 4, 6]` · **Disagree**

Minimum fee 6 over 3 edges. Ordered by fee, length and complete path.

**A5** · Input `[[1, 4, 1], [4, 1, 2], [6, 4, 0]]`

Frozen rule and supplementary check `[]` · Blind model `[]` · Agree

No reachable route to 6 in the final graph.

**A6** · Input `[[1, 6, 3], [1, 6, 0], [1, 3, 0], [3, 6, 0]]`

Frozen rule and supplementary check `[1, 6]` · Blind model `[1, 6]` · Agree

Minimum fee 0 over 1 edges. Ordered by fee, length and complete path.

## Edits

Apply edits to a numeric setting initially 0. Rows [op,n]. 1 assigns n, 2 undoes up to n actual changes, 3 redoes up to n changes, 4 saves a checkpoint (ignore n) that discards all undo history but preserves redo. Assigning the current value is a no-op, preserving redo. An actual assignment clears redo. Operations beyond available history do nothing. Return [current value, available undo count, available redo count].

**A1** · Input `[[1, 2], [1, 3], [1, 4], [2, 2], [4, 0], [3, 1]]`

Frozen rule and supplementary check `[3, 1, 1]` · Blind model `[4, 0, 0]` · **Disagree**

Undo stack [2]. Redo stack [4]. Top at right.

**A2** · Input `[[1, 7], [1, 8], [2, 1], [1, 7]]`

Frozen rule and supplementary check `[7, 1, 1]` · Blind model `[7, 0, 0]` · **Disagree**

Undo stack [0]. Redo stack [8]. Top at right.

**A3** · Input `[[1, 8], [1, 0], [2, 3], [3, 4]]`

Frozen rule and supplementary check `[0, 2, 0]` · Blind model `[0, 0, 0]` · **Disagree**

Undo stack [0, 8]. Redo stack []. Top at right.

**A4** · Input `[[1, 2], [4, 0], [1, 9], [2, 3]]`

Frozen rule and supplementary check `[2, 0, 1]` · Blind model `[2, 0, 0]` · **Disagree**

Undo stack []. Redo stack [9]. Top at right.

**A5** · Input `[[1, 9], [1, 1], [1, 8], [2, 2], [1, 7], [3, 1]]`

Frozen rule and supplementary check `[7, 2, 0]` · Blind model `[7, 0, 0]` · **Disagree**

Undo stack [0, 9]. Redo stack []. Top at right.

**A6** · Input `[[1, 4], [2, 1], [4, 0], [3, 2], [2, 1]]`

Frozen rule and supplementary check `[0, 0, 1]` · Blind model `[4, 0, 0]` · **Disagree**

Undo stack []. Redo stack [4]. Top at right.

## Stock

Manage stock lots. Rows [day,quantity,expiry] already in processing order with nondecreasing days. Before each row discard lots expiring on or before this day. Positive quantity adds a lot only if expiry > day. A negative quantity requests its magnitude, ignoring expiry. Fulfill in full using earliest expiry first, or reject the whole request without consuming anything. Zero just advances time. Return [remaining units, fulfilled units, rejected request count].

**A1** · Input `[[2, 4, 8], [3, 3, 5], [3, -2, 0], [5, 0, 0]]`

Frozen rule and supplementary check `[4, 2, 0]` · Blind model `[5, 2, 0]` · **Disagree**

Fulfillments in request order [2]. Zero marks rejection. Remaining lots by expiry {8: 4}.

**A2** · Input `[[1, 3, 6], [2, -4, 0], [3, 1, 6], [4, -4, 0]]`

Frozen rule and supplementary check `[0, 4, 1]` · Blind model `[0, 4, 1]` · Agree

Fulfillments in request order [0, 4]. Zero marks rejection. Remaining lots by expiry {6: 0}.

**A3** · Input `[[1, 2, 2], [2, 3, 2], [2, -1, 0]]`

Frozen rule and supplementary check `[0, 0, 1]` · Blind model `[4, 1, 0]` · **Disagree**

Fulfillments in request order [0]. Zero marks rejection. Remaining lots by expiry {}.

**A4** · Input `[[1, 3, 8], [2, 1, 4], [3, -4, 0], [4, -1, 0]]`

Frozen rule and supplementary check `[0, 4, 1]` · Blind model `[0, 4, 1]` · Agree

Fulfillments in request order [4, 0]. Zero marks rejection. Remaining lots by expiry {8: 0}.

**A5** · Input `[[1, 2, 4], [2, 3, 7], [4, -4, 0], [4, -2, 0]]`

Frozen rule and supplementary check `[1, 2, 1]` · Blind model `[0, 4, 1]` · **Disagree**

Fulfillments in request order [0, 2]. Zero marks rejection. Remaining lots by expiry {7: 1}.

**A6** · Input `[[3, 1, 1], [3, 2, 5], [5, 2, 7], [7, 0, 0]]`

Frozen rule and supplementary check `[0, 0, 0]` · Blind model `[3, 0, 0]` · **Disagree**

Fulfillments in request order []. Zero marks rejection. Remaining lots by expiry {}.

## Queue

Measure total active service time for tickets. Rows [minute,ticket,op] in arrival order, possibly late. Process by increasing minute. At equal minute process closes (3), then opens (1), then pauses (2), then resumes (4). Open only absent tickets, pause only active ones, resume only paused ones. Closing removes either kind. Ignore invalid transitions. Reopening starts fresh without erasing accrued time. Active intervals are half-open. Times range from 0 through 20. At minute 20 after events, report [total active minutes across all tickets, active ticket count, paused ticket count].

**A1** · Input `[[12, 1, 3], [2, 1, 1], [4, 1, 2], [8, 1, 4], [12, 1, 1]]`

Frozen rule and supplementary check `[14, 1, 0]` · Blind model `[4, 0, 0]` · **Disagree**

Active intervals (ticket, start, excluded end) [(1, 2, 4), (1, 8, 12), (1, 12, 20)].

**A2** · Input `[[3, 2, 1], [4, 2, 4], [4, 2, 2], [9, 2, 2]]`

Frozen rule and supplementary check `[6, 0, 1]` · Blind model `[0, 0, 0]` · **Disagree**

Active intervals (ticket, start, excluded end) [(2, 3, 4), (2, 4, 9)].

**A3** · Input `[[5, 1, 1], [5, 1, 2], [5, 1, 3], [6, 1, 4]]`

Frozen rule and supplementary check `[14, 1, 0]` · Blind model `[0, 0, 0]` · **Disagree**

Active intervals (ticket, start, excluded end) [(1, 5, 5), (1, 6, 20)].

**A4** · Input `[[1, 7, 1], [2, 8, 1], [4, 7, 2], [6, 7, 3], [15, 7, 1]]`

Frozen rule and supplementary check `[26, 2, 0]` · Blind model `[10, 1, 0]` · **Disagree**

Active intervals (ticket, start, excluded end) [(7, 1, 4), (7, 15, 20), (8, 2, 20)].

**A5** · Input `[[0, 1, 1], [20, 1, 3], [20, 1, 1]]`

Frozen rule and supplementary check `[20, 1, 0]` · Blind model `[20, 0, 0]` · **Disagree**

Active intervals (ticket, start, excluded end) [(1, 0, 20), (1, 20, 20)].

**A6** · Input `[[9, 2, 4], [2, 2, 2], [1, 2, 1], [3, 2, 2], [5, 4, 3]]`

Frozen rule and supplementary check `[12, 1, 0]` · Blind model `[0, 0, 0]` · **Disagree**

Active intervals (ticket, start, excluded end) [(2, 1, 2), (2, 9, 20)].

## Contest

A contest log has [player,round,score] rows in arrival order. Last row for a player and round replaces previous scores for that pair. A negative score withdraws that round. Players need at least two remaining rounds. If at least three remain, drop exactly one lowest score before scoring. Rank by sum of retained scores descending, then smallest single retained score descending, then player ID ascending. Return all eligible player IDs in ranked order.

**A1** · Input `[[2, 1, 2], [2, 2, 5], [2, 3, 5], [1, 1, 1], [1, 2, 9]]`

Frozen rule and supplementary check `[2, 1]` · Blind model `[2, 1]` · Agree

Eligible players with (retained sum, minimum) {2: (10, 5), 1: (10, 1)}. Lower ID wins an exact tie.

**A2** · Input `[[1, 1, 4], [1, 2, 3], [1, 2, -1], [2, 1, 0], [2, 2, 0]]`

Frozen rule and supplementary check `[2]` · Blind model `[2, 1]` · **Disagree**

Eligible players with (retained sum, minimum) {2: (0, 0)}. Lower ID wins an exact tie.

**A3** · Input `[[3, 1, 1], [3, 2, 1], [3, 3, 1], [3, 4, 6], [1, 1, 4], [1, 2, 3]]`

Frozen rule and supplementary check `[3, 1]` · Blind model `[3, 1]` · Agree

Eligible players with (retained sum, minimum) {3: (8, 1), 1: (7, 3)}. Lower ID wins an exact tie.

**A4** · Input `[[3, 1, 6], [3, 2, 5], [3, 1, -1], [3, 1, 1], [1, 1, 3], [1, 2, 3]]`

Frozen rule and supplementary check `[1, 3]` · Blind model `[3, 1]` · **Disagree**

Eligible players with (retained sum, minimum) {3: (6, 1), 1: (6, 3)}. Lower ID wins an exact tie.

**A5** · Input `[[4, 1, 5], [4, 1, 6], [3, 1, 5], [3, 2, 0], [3, 2, -1]]`

Frozen rule and supplementary check `[]` · Blind model `[3, 4]` · **Disagree**

Eligible players with (retained sum, minimum) {}. Lower ID wins an exact tie.

**A6** · Input `[[3, 1, 5], [3, 2, 4], [3, 3, 1], [2, 1, 4], [2, 2, 5]]`

Frozen rule and supplementary check `[2, 3]` · Blind model `[3, 2]` · **Disagree**

Eligible players with (retained sum, minimum) {3: (9, 4), 2: (9, 4)}. Lower ID wins an exact tie.

## Monitor

Sensor rows [minute,value] may arrive late. Use the last received value for each minute, then sort by minute. Start quiet. Two consecutive HIGH samples (value >= 8) raise one alert and latch it on. Two consecutive LOW samples (value <= 3) clear a latched alert. Consecutive means adjacent minutes with no gap. Middle values and gaps break streaks, never the latch. Return [number of alerts raised, number cleared, 1 if latched else 0].

**A1** · Input `[[0, 8], [1, 9], [3, 8], [4, 8], [7, 3], [8, 2]]`

Frozen rule and supplementary check `[1, 1, 0]` · Blind model `[1, 1, 0]` · Agree

Raised at [1]. Cleared at [8].

**A2** · Input `[[1, 9], [3, 9], [2, 9], [2, 4]]`

Frozen rule and supplementary check `[0, 0, 0]` · Blind model `[0, 0, 0]` · Agree

Raised at []. Cleared at [].

**A3** · Input `[[1, 9], [2, 8], [3, 2], [4, 5], [5, 1], [6, 9], [7, 9]]`

Frozen rule and supplementary check `[1, 0, 1]` · Blind model `[1, 1, 0]` · **Disagree**

Raised at [2]. Cleared at [].

**A4** · Input `[[0, 9], [1, 8], [3, 1], [4, 3], [5, 9], [6, 8]]`

Frozen rule and supplementary check `[2, 1, 1]` · Blind model `[1, 1, 0]` · **Disagree**

Raised at [1, 6]. Cleared at [4].

**A5** · Input `[[4, 9], [1, 9], [2, 3], [3, 9], [3, 0]]`

Frozen rule and supplementary check `[0, 0, 0]` · Blind model `[1, 0, 1]` · **Disagree**

Raised at []. Cleared at [].

**A6** · Input `[[1, 8], [2, 8], [3, 2], [4, 1], [4, 6], [5, 1]]`

Frozen rule and supplementary check `[1, 0, 1]` · Blind model `[1, 1, 0]` · **Disagree**

Raised at [2]. Cleared at [].

## Handoff

At a depot each parcel starts unassigned. Rows [parcel,from_team,to_team] in given order request a handoff. Team 0 represents unassigned. Accept only when from_team matches current owner, destination differs, and the directed pair (from_team,to_team) has never been accepted before for this parcel. Accepted transfers to 0 are allowed. Only accepted rows change state and consume the pair. Return [accepted count, rejected count, sum of final owner IDs over all parcels].

**A1** · Input `[[1, 0, 4], [1, 4, 1], [1, 1, 4], [1, 4, 1]]`

Frozen rule and supplementary check `[3, 1, 4]` · Blind model `[2, 2, 4]` · **Disagree**

Accepted rows [1, 2, 3]. Final owners {1: 4}.

**A2** · Input `[[1, 1, 3], [1, 0, 1], [1, 1, 3], [2, 0, 1], [2, 1, 3]]`

Frozen rule and supplementary check `[4, 1, 6]` · Blind model `[3, 2, 4]` · **Disagree**

Accepted rows [2, 3, 4, 5]. Final owners {1: 3, 2: 3}.

**A3** · Input `[[5, 0, 3], [5, 3, 0], [5, 0, 2], [5, 2, 3]]`

Frozen rule and supplementary check `[4, 0, 3]` · Blind model `[3, 1, 3]` · **Disagree**

Accepted rows [1, 2, 3, 4]. Final owners {5: 3}.

**A4** · Input `[[1, 0, 1], [2, 0, 1], [1, 1, 0], [2, 1, 0], [2, 0, 1]]`

Frozen rule and supplementary check `[4, 1, 0]` · Blind model `[3, 2, 2]` · **Disagree**

Accepted rows [1, 2, 3, 4]. Final owners {1: 0, 2: 0}.

**A5** · Input `[[4, 0, 2], [4, 2, 2], [4, 3, 1], [4, 2, 1]]`

Frozen rule and supplementary check `[2, 2, 1]` · Blind model `[2, 2, 1]` · Agree

Accepted rows [1, 4]. Final owners {4: 1}.

**A6** · Input `[[3, 4, 0], [3, 0, 4], [3, 4, 0], [3, 0, 4], [3, 0, 5]]`

Frozen rule and supplementary check `[3, 2, 5]` · Blind model `[2, 3, 5]` · **Disagree**

Accepted rows [2, 3, 5]. Final owners {3: 5}.
