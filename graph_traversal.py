"""
graph_traversal.py - BFS / DFS and connectivity checks.
Both traversals run in O(V + E) time and O(V) extra space.
"""
from collections import deque


def bfs_order(graph, start):
    """Breadth-first visit order (queue = deque)."""
    start = graph.resolve(start)
    seen, order, q = {start}, [], deque([start])
    while q:
        u = q.popleft()
        order.append(u)
        for v in sorted(graph.adj[u]):
            if v not in seen:
                seen.add(v)
                q.append(v)
    return order


def bfs_hops(graph, start):
    """Minimum number of road segments (hops) from start to each reachable node."""
    start = graph.resolve(start)
    hops, q = {start: 0}, deque([start])
    while q:
        u = q.popleft()
        for v in graph.adj[u]:
            if v not in hops:
                hops[v] = hops[u] + 1
                q.append(v)
    return hops


def dfs_order(graph, start):
    """Depth-first visit order (iterative, explicit stack - no recursion limit issues)."""
    start = graph.resolve(start)
    seen, order, stack = set(), [], [start]
    while stack:
        u = stack.pop()
        if u in seen:
            continue
        seen.add(u)
        order.append(u)
        for v in sorted(graph.adj[u], reverse=True):
            if v not in seen:
                stack.append(v)
    return order


def connected_components(graph):
    seen, comps = set(), []
    for n in graph.adj:
        if n not in seen:
            comp = bfs_order(graph, n)
            seen.update(comp)
            comps.append(comp)
    return comps


def is_connected(graph):
    return graph.num_locations == 0 or len(connected_components(graph)) == 1
