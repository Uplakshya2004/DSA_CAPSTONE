"""performance.py - runtime measurement helpers (Phase 3)."""
import time

from graph import Graph
from shortest_path import dijkstra, dijkstra_array, bellman_ford
from delivery_scheduler import DistanceOracle, Delivery, order_nearest, two_opt, tour_cost


def best_time_ms(fn, repeats=7):
    best = float("inf")
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        best = min(best, (time.perf_counter() - t0) * 1000)
    return best


def benchmark_shortest_path(sizes, avg_degree=3, seed=1, bf_limit=1000):
    """Heap-Dijkstra vs array-Dijkstra vs Bellman-Ford. Also checks they agree."""
    rows = []
    for n in sizes:
        g = Graph.random_graph(n, avg_degree, seed)
        src = "L0"
        d1, _ = dijkstra(g, src)
        d2, _ = dijkstra_array(g, src)
        agree = all(abs(d1[k] - d2[k]) < 1e-9 for k in d1)
        row = {"n": n, "edges": g.num_roads,
               "heap_ms": best_time_ms(lambda: dijkstra(g, src)),
               "array_ms": best_time_ms(lambda: dijkstra_array(g, src)),
               "bf_ms": None, "agree": agree}
        if n <= bf_limit:
            d3, _ = bellman_ford(g, src)
            row["agree"] = agree and all(abs(d1[k] - d3[k]) < 1e-9 for k in d1)
            row["bf_ms"] = best_time_ms(lambda: bellman_ford(g, src), repeats=1)
        rows.append(row)
    return rows


def benchmark_scheduling(stop_counts, graph_size=400, seed=7):
    """Nearest-neighbour vs NN + 2-opt for growing numbers of stops."""
    import random
    g = Graph.random_graph(graph_size, 3, seed)
    rnd = random.Random(seed)
    rows = []
    for k in stop_counts:
        locs = rnd.sample(g.locations()[1:], k)
        ds = [Delivery(i + 1, l) for i, l in enumerate(locs)]
        o = DistanceOracle(g)
        for l in ["L0"] + locs:               # warm the cache so we time only scheduling
            o.dist(l, "L0")
        nn_ms = best_time_ms(lambda: order_nearest(o, "L0", ds))
        order = order_nearest(o, "L0", ds)
        opt_ms = best_time_ms(lambda: two_opt(o, "L0", order), repeats=1)
        better = two_opt(o, "L0", order)
        a, b = tour_cost(o, "L0", order), tour_cost(o, "L0", better)
        rows.append({"stops": k, "nn_ms": nn_ms, "nn_km": a,
                     "twoopt_ms": opt_ms, "twoopt_km": b,
                     "saving_pct": 100 * (a - b) / a if a else 0.0})
    return rows


def format_sp_table(rows):
    out = [f"{'V':>6} {'E':>6} {'Heap (ms)':>11} {'Array (ms)':>11} {'BellmanFord (ms)':>17}  results agree",
           "-" * 70]
    for r in rows:
        bf = f"{r['bf_ms']:.2f}" if r["bf_ms"] is not None else "skipped"
        out.append(f"{r['n']:>6} {r['edges']:>6} {r['heap_ms']:>11.3f} {r['array_ms']:>11.3f} "
                   f"{bf:>17}  {r['agree']}")
    return "\n".join(out)


def format_sched_table(rows):
    out = [f"{'Stops':>6} {'NN (ms)':>9} {'NN km':>9} {'2-opt (ms)':>11} {'2-opt km':>9} {'Saving %':>9}",
           "-" * 60]
    for r in rows:
        out.append(f"{r['stops']:>6} {r['nn_ms']:>9.3f} {r['nn_km']:>9.1f} {r['twoopt_ms']:>11.2f} "
                   f"{r['twoopt_km']:>9.1f} {r['saving_pct']:>9.1f}")
    return "\n".join(out)
