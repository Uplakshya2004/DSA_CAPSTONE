"""
shortest_path.py - Shortest-path algorithms.

dijkstra        : binary heap (heapq)   O((V + E) log V)   <- used by the system
dijkstra_array  : plain array scan      O(V^2)             <- baseline for comparison
bellman_ford    : edge relaxation       O(V * E)           <- baseline / cross-check
"""
import heapq

INF = float("inf")


def dijkstra(graph, source, target=None):
    """Single-source shortest paths using a min-heap with lazy deletion.
    Stops early when `target` is settled. Returns (dist, prev)."""
    source = graph.resolve(source)
    if target is not None:
        target = graph.resolve(target)
    dist = {v: INF for v in graph.adj}
    dist[source] = 0.0
    prev = {}
    heap = [(0.0, source)]
    done = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue                      # stale heap entry
        done.add(u)
        if u == target:
            break
        for v, w in graph.adj[u].items():
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                prev[v] = u
                heapq.heappush(heap, (nd, v))
    return dist, prev


def dijkstra_array(graph, source):
    """O(V^2) Dijkstra: finds the next node by scanning all unvisited nodes."""
    source = graph.resolve(source)
    dist = {v: INF for v in graph.adj}
    dist[source] = 0.0
    prev, visited = {}, set()
    for _ in range(len(dist)):
        u, best = None, INF
        for v, d in dist.items():
            if v not in visited and d < best:
                u, best = v, d
        if u is None:
            break                          # remaining nodes unreachable
        visited.add(u)
        for v, w in graph.adj[u].items():
            if best + w < dist[v]:
                dist[v] = best + w
                prev[v] = u
    return dist, prev


def bellman_ford(graph, source):
    """Bellman-Ford with early exit. Returns (dist, prev)."""
    source = graph.resolve(source)
    dist = {v: INF for v in graph.adj}
    dist[source] = 0.0
    prev = {}
    edges = graph.edges()
    for _ in range(len(dist) - 1):
        changed = False
        for u, v, w in edges:
            if dist[u] + w < dist[v]:
                dist[v], prev[v], changed = dist[u] + w, u, True
            if dist[v] + w < dist[u]:
                dist[u], prev[u], changed = dist[v] + w, v, True
        if not changed:
            break
    return dist, prev


def reconstruct_path(prev, source, target):
    """Walk the predecessor map backwards. Returns [] if target is unreachable."""
    if source == target:
        return [source]
    if target not in prev:
        return []
    path = [target]
    while path[-1] != source:
        path.append(prev[path[-1]])
    path.reverse()
    return path


def shortest_path(graph, source, target):
    """Return (distance_km, [path]); (inf, []) when no route exists."""
    source, target = graph.resolve(source), graph.resolve(target)
    dist, prev = dijkstra(graph, source, target)
    if dist[target] == INF:
        return INF, []
    return dist[target], reconstruct_path(prev, source, target)
