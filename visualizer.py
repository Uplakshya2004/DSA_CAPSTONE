"""visualizer.py - draw the network, optimised routes and benchmark charts (matplotlib)."""
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _layout(graph):
    names = graph.locations()
    if names and all(n in graph.coords for n in names):
        return dict(graph.coords)
    r = max(1, len(names))
    return {n: (math.cos(2 * math.pi * i / r), math.sin(2 * math.pi * i / r))
            for i, n in enumerate(names)}


def draw_network(graph, route=None, stops=None, depot=None, title="Delivery network",
                 path="outputs/network.png"):
    """route = list of nodes (full path), stops = locations in visiting order."""
    pos = _layout(graph)
    fig, ax = plt.subplots(figsize=(9, 7))
    small = graph.num_locations <= 15
    for u, v, w in graph.edges():
        (x1, y1), (x2, y2) = pos[u], pos[v]
        ax.plot([x1, x2], [y1, y2], color="#b0b0b0", lw=1, zorder=1)
        if small:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2, f"{w:g}", fontsize=7, color="#555",
                    ha="center", va="center",
                    bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.8))
    if route and len(route) > 1:
        for a, b in zip(route, route[1:]):
            ax.annotate("", xy=pos[b], xytext=pos[a], zorder=3,
                        arrowprops=dict(arrowstyle="-|>", color="#d62728", lw=2.2,
                                        shrinkA=9, shrinkB=9, connectionstyle="arc3,rad=0.08"))
    stop_set = set(stops or [])
    ys = [p[1] for p in pos.values()]
    offset = 0.035 * ((max(ys) - min(ys)) or 1)
    for n, (x, y) in pos.items():
        color = "#2ca02c" if n == depot else "#ff7f0e" if n in stop_set else "#1f77b4"
        ax.scatter([x], [y], s=380 if small else 60, color=color, ec="black", zorder=4)
        if small or n in stop_set or n == depot:       # label big graphs only where it matters
            ax.text(x, y - offset, n, fontsize=9 if small else 7, ha="center", va="top",
                    zorder=5, weight="bold")
    for i, n in enumerate(stops or [], 1):
        x, y = pos[n]
        ax.text(x, y, str(i), color="white", fontsize=9, weight="bold",
                ha="center", va="center", zorder=6)
    ax.set_title(title, fontsize=13, weight="bold")
    ax.axis("off")
    ax.legend(handles=[
        plt.Line2D([], [], marker="o", ls="", color="#2ca02c", mec="k", label="Depot"),
        plt.Line2D([], [], marker="o", ls="", color="#ff7f0e", mec="k", label="Delivery stop (visit #)"),
        plt.Line2D([], [], marker="o", ls="", color="#1f77b4", mec="k", label="Other location"),
        plt.Line2D([], [], color="#d62728", lw=2.2, label="Optimised route")],
        loc="best", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def plot_shortest_path_benchmark(rows, path="outputs/benchmark_shortest_path.png"):
    fig, ax = plt.subplots(figsize=(8, 5))
    ns = [r["n"] for r in rows]
    ax.plot(ns, [r["heap_ms"] for r in rows], "o-", label="Dijkstra (heap) O((V+E) log V)")
    ax.plot(ns, [r["array_ms"] for r in rows], "s-", label="Dijkstra (array) O(V^2)")
    bf = [(r["n"], r["bf_ms"]) for r in rows if r["bf_ms"] is not None]
    if bf:
        ax.plot(*zip(*bf), "^-", label="Bellman-Ford O(VE)")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Number of locations (V)"); ax.set_ylabel("Runtime (ms)")
    ax.set_title("Shortest-path scalability"); ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    return path


def plot_scheduling_benchmark(rows, path="outputs/benchmark_scheduling.png"):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.5))
    ks = [r["stops"] for r in rows]
    a1.plot(ks, [r["nn_km"] for r in rows], "o-", label="Nearest neighbour")
    a1.plot(ks, [r["twoopt_km"] for r in rows], "s-", label="NN + 2-opt")
    a1.set_xlabel("Delivery stops"); a1.set_ylabel("Route length (km)")
    a1.set_title("Route quality"); a1.grid(alpha=0.3); a1.legend()
    a2.plot(ks, [r["nn_ms"] for r in rows], "o-", label="Nearest neighbour O(n^2)")
    a2.plot(ks, [r["twoopt_ms"] for r in rows], "s-", label="2-opt (per run)")
    a2.set_yscale("log"); a2.set_xlabel("Delivery stops"); a2.set_ylabel("Runtime (ms)")
    a2.set_title("Scheduling cost"); a2.grid(alpha=0.3, which="both"); a2.legend()
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    return path


def plot_strategy_comparison(plans, path="outputs/strategy_comparison.png"):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    names = [p.strategy for p in plans]
    km = [p.total_km for p in plans]
    bars = ax.bar(names, km, color="#1f77b4")
    for b, p in zip(bars, plans):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(),
                f"{p.total_km:.0f} km\n{len(p.late)} late", ha="center", va="bottom", fontsize=8)
    ax.set_ylabel("Total distance (km)"); ax.set_title("Scheduling strategies compared")
    ax.set_ylim(0, max(km) * 1.2 if km else 1)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
    return path
