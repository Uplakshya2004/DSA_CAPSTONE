"""
delivery_scheduler.py - Greedy scheduling strategies + route optimisation.

Data structures : heapq priority queue (priority / deadline ordering),
                  dict cache (DistanceOracle) so every Dijkstra run is reused,
                  list for the tour.
Strategies      : priority  - serve most urgent priority first (heap)
                  deadline  - Earliest-Deadline-First (heap)
                  nearest   - Nearest-Neighbour greedy
                  balanced  - greedy distance weighted by priority
                  nn+2opt   - nearest neighbour improved by 2-opt local search
                  optimal   - brute force (only for <= 8 stops, quality baseline)
"""
import csv
import heapq
import itertools
from dataclasses import dataclass, field

from shortest_path import INF, dijkstra, reconstruct_path
from graph import GraphError

SPEED_KMPH = 40.0       # average vehicle speed
SERVICE_MIN = 5.0       # minutes spent at every stop


@dataclass
class Delivery:
    id: int
    location: str
    priority: int = 3            # 1 = most urgent ... 5 = least urgent
    deadline: float = None       # minutes after leaving the depot (None = no deadline)

    def __post_init__(self):
        if not isinstance(self.priority, int) or not 1 <= self.priority <= 5:
            raise GraphError("Priority must be an integer from 1 (urgent) to 5.")
        if self.deadline is not None and self.deadline <= 0:
            raise GraphError("Deadline must be a positive number of minutes.")


class DistanceOracle:
    """Caches one Dijkstra run per source: dist(a, b) and path(a, b) in O(1) after warm-up."""

    def __init__(self, graph):
        self.graph = graph
        self._cache = {}

    def _run(self, src):
        if src not in self._cache:
            self._cache[src] = dijkstra(self.graph, src)
        return self._cache[src]

    def dist(self, a, b):
        return self._run(a)[0][b]

    def path(self, a, b):
        return reconstruct_path(self._run(a)[1], a, b)


@dataclass
class Plan:
    strategy: str
    order: list
    total_km: float
    full_path: list
    arrivals: dict = field(default_factory=dict)   # delivery id -> minutes
    late: list = field(default_factory=list)       # ids that miss their deadline
    unreachable: list = field(default_factory=list)
    finish_min: float = 0.0

    def summary(self):
        stops = " -> ".join(f"#{d.id}:{d.location}" for d in self.order) or "(no reachable stops)"
        lines = [f"[{self.strategy}] distance = {self.total_km:.1f} km, "
                 f"finish = {self.finish_min:.0f} min, late deliveries = {len(self.late)}",
                 f"   order : {stops}",
                 f"   route : {' > '.join(self.full_path)}"]
        if self.late:
            lines.append(f"   LATE  : {self.late}")
        if self.unreachable:
            lines.append(f"   UNREACHABLE (skipped): "
                         f"{[(d.id, d.location) for d in self.unreachable]}")
        return "\n".join(lines)


# ----------------------------------------------------------------- helpers
def _loc(x):
    return x if isinstance(x, str) else x.location


def tour_cost(oracle, depot, order, return_to_depot=True):
    stops = [depot] + [_loc(d) for d in order] + ([depot] if return_to_depot else [])
    return sum(oracle.dist(a, b) for a, b in zip(stops, stops[1:]))


def split_reachable(oracle, depot, deliveries):
    ok, bad = [], []
    for d in deliveries:
        (ok if oracle.dist(depot, d.location) < INF else bad).append(d)
    return ok, bad


# --------------------------------------------------------------- strategies
def order_by_priority(deliveries):
    """Min-heap keyed by (priority, deadline, id): O(n log n)."""
    heap = [(d.priority, d.deadline if d.deadline is not None else INF, d.id, d)
            for d in deliveries]
    heapq.heapify(heap)
    return [heapq.heappop(heap)[3] for _ in range(len(heap))]


def order_by_deadline(deliveries):
    """Earliest Deadline First using a min-heap: O(n log n)."""
    heap = [(d.deadline if d.deadline is not None else INF, d.priority, d.id, d)
            for d in deliveries]
    heapq.heapify(heap)
    return [heapq.heappop(heap)[3] for _ in range(len(heap))]


def order_nearest(oracle, depot, deliveries, balanced=False):
    """Greedy: always go to the closest remaining stop. O(n^2) with cached distances.
    balanced=True multiplies distance by (1 + 0.25*(priority-1)) so urgent stops look closer."""
    remaining, order, cur = list(deliveries), [], depot
    while remaining:
        def score(d):
            w = 1 + 0.25 * (d.priority - 1) if balanced else 1.0
            return oracle.dist(cur, d.location) * w, d.id
        nxt = min(remaining, key=score)
        remaining.remove(nxt)
        order.append(nxt)
        cur = nxt.location
    return order


def two_opt(oracle, depot, order, return_to_depot=True):
    """2-opt local search: reverse a segment whenever it shortens the tour.
    O(1) delta evaluation, O(n^2) per sweep."""
    t = [depot] + list(order) + ([depot] if return_to_depot else [])
    n, k = len(t), len(order)
    d = lambda a, b: oracle.dist(_loc(a), _loc(b))
    improved = True
    while improved:
        improved = False
        for i in range(1, k):
            for j in range(i + 1, k + 1):
                a, b, c = t[i - 1], t[i], t[j]
                nxt = t[j + 1] if j + 1 < n else None
                old = d(a, b) + (d(c, nxt) if nxt is not None else 0)
                new = d(a, c) + (d(b, nxt) if nxt is not None else 0)
                if new < old - 1e-9:
                    t[i:j + 1] = reversed(t[i:j + 1])
                    improved = True
    return t[1:1 + k]


def order_optimal(oracle, depot, deliveries, return_to_depot=True):
    """Brute force over all permutations - O(n!) - quality baseline for tiny inputs."""
    if len(deliveries) > 8:
        raise GraphError("Brute-force optimum is limited to 8 stops (n! growth).")
    best, best_cost = list(deliveries), INF
    for perm in itertools.permutations(deliveries):
        c = tour_cost(oracle, depot, perm, return_to_depot)
        if c < best_cost:
            best, best_cost = list(perm), c
    return best


STRATEGIES = ["priority", "deadline", "nearest", "balanced", "nn+2opt", "optimal"]


# --------------------------------------------------------------- evaluation
def build_plan(oracle, depot, order, strategy, unreachable=(), return_to_depot=True):
    """Turn a stop order into a Plan: legs, full node path, arrival times, lateness."""
    full, total, clock, arrivals, late = [depot], 0.0, 0.0, {}, []
    cur = depot
    for d in order:
        leg = oracle.dist(cur, d.location)
        total += leg
        clock += leg / SPEED_KMPH * 60
        arrivals[d.id] = clock
        if d.deadline is not None and clock > d.deadline:
            late.append(d.id)
        clock += SERVICE_MIN
        full += oracle.path(cur, d.location)[1:]
        cur = d.location
    if return_to_depot and order:
        total += oracle.dist(cur, depot)
        clock += oracle.dist(cur, depot) / SPEED_KMPH * 60
        full += oracle.path(cur, depot)[1:]
    return Plan(strategy, list(order), total, full, arrivals, late, list(unreachable), clock)


def plan_deliveries(graph, depot, deliveries, strategy="nn+2opt", return_to_depot=True,
                    oracle=None):
    """Main entry point used by the menu, tests and benchmarks."""
    if strategy not in STRATEGIES:
        raise GraphError(f"Unknown strategy '{strategy}'. Choose from {STRATEGIES}.")
    depot = graph.resolve(depot)
    for d in deliveries:
        d.location = graph.resolve(d.location)
    oracle = oracle or DistanceOracle(graph)
    reachable, unreachable = split_reachable(oracle, depot, deliveries)
    if strategy == "priority":
        order = order_by_priority(reachable)
    elif strategy == "deadline":
        order = order_by_deadline(reachable)
    elif strategy == "nearest":
        order = order_nearest(oracle, depot, reachable)
    elif strategy == "balanced":
        order = order_nearest(oracle, depot, reachable, balanced=True)
    elif strategy == "nn+2opt":
        order = two_opt(oracle, depot, order_nearest(oracle, depot, reachable), return_to_depot)
    else:
        order = order_optimal(oracle, depot, reachable, return_to_depot)
    return build_plan(oracle, depot, order, strategy, unreachable, return_to_depot)


def compare_strategies(graph, depot, deliveries, return_to_depot=True):
    oracle = DistanceOracle(graph)
    names = [s for s in STRATEGIES if s != "optimal" or len(deliveries) <= 8]
    return [plan_deliveries(graph, depot, deliveries, s, return_to_depot, oracle) for s in names]


def load_deliveries(path):
    """deliveries.csv: id,location,priority,deadline_min (deadline may be blank)."""
    out = []
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dl = row.get("deadline_min", "").strip()
                out.append(Delivery(int(row["id"]), row["location"].strip(),
                                    int(row["priority"]), float(dl) if dl else None))
    except FileNotFoundError:
        raise GraphError(f"File not found: {path}")
    except (KeyError, ValueError) as e:
        raise GraphError(f"Malformed deliveries file ({e}).")
    return out
