# Smart Delivery Route Optimizer - Short Report

## Phase 1 - Problem and data-structure selection
**Problem:** a depot must serve several delivery locations over a road network. We need the
shortest path between locations and a visiting order that is short and respects priorities and deadlines.

| Need | Structure | Reason |
|---|---|---|
| Locations and roads | Graph as adjacency list (hash map of hash maps) | O(V+E) space, O(1) average road lookup, fast neighbour iteration for sparse road networks |
| Next closest node in Dijkstra | Binary min-heap (`heapq`) | O(log V) extract-min instead of an O(V) scan |
| Urgent deliveries first | Min-heap keyed by (priority, deadline, id) | O(n log n) ordering |
| Repeated distance queries | Dictionary cache (`DistanceOracle`) | one Dijkstra per source, then O(1) lookups |
| BFS / DFS | Queue (`deque`) / explicit stack (list) | O(1) push/pop, no recursion limit |
| Visited sets, predecessor map | Hash set / dict | O(1) membership |
| Tour | List | ordered stops, easy segment reversal for 2-opt |

## Phase 2 - Implementation
Seven modules joined by one menu program (`main.py`): graph -> shortest paths -> traversals ->
scheduler -> visualiser -> benchmarks. Five locations (Delhi, Gurgaon, Noida, Faridabad, Ghaziabad)
are the default network; a 10-city NCR network is also supplied.

Scheduling strategies: `priority` and `deadline` (heap-based), `nearest` (nearest-neighbour greedy),
`balanced` (greedy with distance weighted by priority), `nn+2opt` (nearest neighbour improved by
2-opt) and `optimal` (brute force, at most 8 stops, used as a quality baseline).

## Phase 3 - Optimisation and complexity
| Operation | Time | Space |
|---|---|---|
| Add location / road, lookup | O(1) average | O(V+E) total |
| Dijkstra with heap (used) | O((V+E) log V) | O(V) |
| Dijkstra with array (baseline) | O(V^2) | O(V) |
| Bellman-Ford (baseline) | O(VE) worst case | O(V) |
| BFS / DFS / components | O(V+E) | O(V) |
| Distance cache for k stops | k Dijkstra runs = O(k (V+E) log V) | O(kV) |
| Priority / deadline ordering | O(k log k) | O(k) |
| Nearest neighbour | O(k^2) with cached distances | O(k) |
| 2-opt | O(k^2) per sweep, O(1) per move test | O(k) |
| Brute force optimum | O(k!) | O(k) |

**Measured runtime (single source, average degree 3, best of 7, this machine):**

| V | E | Heap (ms) | Array (ms) | Bellman-Ford (ms) |
|---|---|---|---|---|
| 100 | 150 | 0.07 | 0.34 | 0.15 |
| 400 | 600 | 0.37 | 5.02 | 0.68 |
| 800 | 1200 | 0.78 | 20.5 | 1.32 |
| 1600 | 2400 | 1.79 | 86.3 | skipped |
| 3200 | 4800 | 4.22 | 366.4 | skipped |

All three algorithms returned identical distances on every size. Doubling V roughly quadruples
the array version (quadratic) but only about doubles the heap version (near-linear), which is
why the heap version is used. At 3200 locations it is about 87x faster than the array version.
Bellman-Ford looks competitive here only because of the early-exit check on small, low-diameter
random graphs; its worst case is O(VE), so it was not run on the larger sizes.

**Scheduling (400-node graph):** 2-opt shortened the nearest-neighbour route by 2.8% (10 stops),
8.3% (80 stops) and 13.5% (160 stops), at the cost of more runtime (70 ms vs 3.7 ms at 160 stops).

## Phase 4 - Testing
`python -m unittest discover -s tests -v` runs 37 tests, all passing (`outputs/test_output.txt`).
- **Valid (11):** known shortest paths, indirect route beating a direct edge, heap vs array vs Bellman-Ford
  agreement on random graphs, BFS/DFS coverage, priority and deadline ordering, 2-opt never worse than
  nearest neighbour, brute-force optimum as lower bound, CSV round trip, late-delivery detection.
- **Invalid (9):** negative/zero/NaN/infinite/non-numeric distance, self loop, duplicate or empty
  location, unknown location, missing road, bad priority/deadline, missing or malformed files,
  unknown strategy, brute force above 8 stops. Each raises a clear `GraphError`; the menu prints
  `[Error] ...` and continues (`outputs/menu_session_trace.txt`).
- **Boundary (10):** empty graph, single node, source = target, no deliveries, delivery at the depot,
  duplicate delivery locations, open route, removing roads/locations.
- **Disconnected (5):** components detected, unreachable gives infinity in all three algorithms,
  unreachable deliveries are reported and skipped instead of crashing.
- **Scale (2):** 3000-node Dijkstra under 2 seconds, 60 stops on a 500-node graph.

## Phase 5 - Results and use cases
**Sample network (4 deliveries from Delhi, 40 km/h):**

| Strategy | Distance | Late deliveries |
|---|---|---|
| priority / deadline | 187 km | 2 |
| nearest | 160 km | 1 |
| balanced | 143 km | 2 |
| nn+2opt | 143 km | 1 |
| optimal (brute force) | 143 km | 2 |

nn+2opt matches the brute-force minimum distance (143 km). The brute-force route is distance-optimal
but ignores deadlines, so it has more late deliveries; no strategy meets every deadline in this data.

**NCR network (7 deliveries, 10 cities):** priority/deadline ordering gives 1 late delivery but
travels 559 km; nn+2opt travels 443 km (21% less) but has 3 late deliveries. This is a genuine
trade-off between distance and deadlines. The menu recommends the plan with the fewest late
deliveries, then the shortest distance.

**Disconnected network:** Jaipur is in a separate component, so the delivery is flagged
UNREACHABLE and the remaining stops are still scheduled.

Visual outputs are in `outputs/`: `route_sample.png`, `route_ncr.png`, `strategy_comparison.png`,
`benchmark_shortest_path.png`, `benchmark_scheduling.png`.

**Real-world use cases:** last-mile courier and e-commerce delivery, food and grocery delivery,
milk/newspaper rounds, waste collection and municipal services, field-service technician visits,
ambulance and emergency dispatch (shortest path), and warehouse picker routing.

## Limitations and future work
Roads are undirected with fixed distances (no live traffic); one vehicle only; the scheduler is
heuristic (nearest neighbour + 2-opt), so it is not guaranteed optimal for large inputs. Future
work: time windows as hard constraints, multiple vehicles, A* search, directed one-way roads.
