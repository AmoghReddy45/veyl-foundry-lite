"""Earliest arrival with layovers and parallel departures"""

repo = "networkx"
request = """Implement networkx.window_path(G, source, target, *, start=0, transfer=0, deadline=None) also importable from networkx.algorithms.shortest_paths. In a directed graph or multigraph, each edge departs at the integer 'depart' and takes nonnegative integer 'duration'. Return (arrival, path as node list). Wait as needed. First departure >= start, subsequent departures >= prior arrival + transfer. Ignore cancelled edges, require arrival <= deadline when given. Simple paths only. Optimize for earliest arrival, then fewest edges, then lexicographic node sequence (nodes are strings). source==target arrives at start if in time. Missing nodes raise NodeNotFound, impossible raises NetworkXNoPath. Do not mutate."""
axes = [
    [
        [["s", "a", 0, 2], ["a", "t", 2, 2], ["s", "t", 1, 6]],
        [["s", "b", 0, 1], ["s", "a", 0, 2], ["b", "t", 3, 1], ["a", "t", 3, 1]],
        [["s", "a", 0, 5], ["s", "a", 2, 1], ["a", "t", 3, 2]],
        [["s", "t", 5, 2, 1], ["s", "x", 1, 1], ["x", "t", 5, 0]],
    ],
    [0, 1, 3],
    [0, 1, 2],
    [None, 4, 1],
    ["t", "s", "absent"],
]
mutation = ["if edge.get('cancelled')", "if False"]
anchor = [4, ["s", "a", "t"]]


def exercise(case):
    import networkx as nx
    from networkx.algorithms.shortest_paths import window_path

    edges, start, transfer, deadline, target = case
    g = nx.MultiDiGraph()
    for a, b, t, d, *cancel in edges:
        g.add_edge(a, b, depart=t, duration=d, cancelled=bool(cancel))
    try:
        r = nx.window_path(
            g, "s", target, start=start, transfer=transfer, deadline=deadline
        )
        assert window_path is nx.window_path
        return list(r)
    except (nx.NodeNotFound, nx.NetworkXNoPath) as e:
        return type(e).__name__


def install():
    import networkx as nx

    def path(G, source, target, *, start=0, transfer=0, deadline=None):
        if source not in G or target not in G:
            raise nx.NodeNotFound
        outcomes = []

        def walk(nodes, time):
            if deadline is not None and time > deadline:
                return
            if nodes[-1] == target:
                outcomes.append((time, len(nodes), nodes))
                return
            for _, dest, edge in G.out_edges(nodes[-1], data=True):
                if edge.get("cancelled") or dest in nodes:
                    continue
                if edge["depart"] >= time + (transfer if len(nodes) > 1 else 0):
                    walk(nodes + [dest], edge["depart"] + edge["duration"])

        walk([source], start)
        if not outcomes:
            raise nx.NetworkXNoPath
        end, _, route = min(outcomes)
        return end, route

    nx.window_path = nx.algorithms.shortest_paths.window_path = path
