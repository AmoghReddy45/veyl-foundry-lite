"""Service regions with per-owner reach and excluded nodes"""

repo = "networkx"
request = """Add networkx.dispatch_regions(G, depots, *, radius=None, closed=()) and export the same callable from networkx.algorithms.shortest_paths. For directed or undirected simple/multi graphs assign every node to the nearest reachable depot along outgoing paths with nonnegative 'cost' defaulting to 1. Exclude closed nodes including depots from routes. Ignore absent depots. A depot reaches itself at zero unless closed. If multiple depots tie at the minimum, include all once in input order (even via zero-cost edges). Return a dict in graph node order mapping to (distance, list of depot names) or (None, []) if unreachable, closed or past an inclusive radius. Keep inputs unmodified."""
axes = [
    [
        [["a", "z", 2], ["b", "z", 1]],
        [["a", "z", 1], ["b", "z", 1], ["z", "x", 0]],
        [["a", "x", 0], ["x", "b", 0], ["a", "x", 2], ["b", "z", 1]],
        [["x", "a", 1], ["x", "b", 1], ["z", "x", 1]],
    ],
    [["a", "b"], ["b", "a", "b"], ["unknown", "b"]],
    [None, 0, 1],
    [[], ["a"], ["x"]],
    [True, False],
]
mutation = [
    "[k for k,d in costs.items() if d.get(v)==best]",
    "[k for k,d in costs.items() if d.get(v)==best][:1]",
]
anchor = [["a", 0, ["a"]], ["b", 0, ["b"]], ["x", None, []], ["z", 1, ["b"]]]


def exercise(case):
    import networkx as nx
    from networkx.algorithms.shortest_paths import dispatch_regions

    edges, depots, radius, closed, directed = case
    g = nx.MultiDiGraph() if directed else nx.MultiGraph()
    g.add_nodes_from("abxz")
    for a, b, w in edges:
        g.add_edge(a, b, cost=w)
    result = nx.dispatch_regions(g, iter(depots), radius=radius, closed=closed)
    assert dispatch_regions is nx.dispatch_regions and len(g) == 4
    return [[k, *v] for k, v in result.items()]


def install():
    import networkx as nx

    def regions(G, depots, *, radius=None, closed=()):
        graph = G.subgraph([v for v in G if v not in closed])
        costs = {
            v: nx.single_source_dijkstra_path_length(graph, v, weight="cost")
            for v in dict.fromkeys(depots)
            if v in G and v not in closed
        }
        result = {}
        for v in G:
            best = min((d[v] for d in costs.values() if v in d), default=None)
            if best is None or radius is not None and best > radius:
                result[v] = (None, [])
            else:
                result[v] = (best, [k for k, d in costs.items() if d.get(v) == best])
        return result

    nx.dispatch_regions = nx.algorithms.shortest_paths.dispatch_regions = regions
