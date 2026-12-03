# Smart Delivery Route Optimizer (DSA Capstone)

One connected Python program that models delivery locations as a graph, computes shortest
paths, schedules deliveries with greedy strategies, improves routes with 2-opt, visualises the
result and benchmarks performance.

## Requirements
- Python 3.9+ (tested on 3.12)
- `matplotlib` (only for charts):  `pip install matplotlib`

## How to run
```bash
python main.py            # interactive, menu-driven program
python main.py --demo     # scripted demo of every module (also saves PNG charts to outputs/)
python -m unittest discover -s tests -v     # 37 automated test cases
```

## Quick walkthrough of the menu
1. `1` load sample network (Delhi, Gurgaon, Noida, Faridabad, Ghaziabad + 4 deliveries)
2. `7` shortest path e.g. Gurgaon -> Ghaziabad (58 km via Delhi)
3. `8` BFS / DFS / connected components
4. `10` compare all scheduling strategies, `11` save route image to `outputs/route.png`
5. `12` run performance benchmark (saves charts)

Other data sets: `data/ncr_*.csv` (10 cities), `data/disconnected_*.csv` (two separate components).
Load them with menu option `2` (e.g. `data/ncr_locations.csv`, `data/ncr_roads.csv`) and
option `9` -> `b` for deliveries.

## Project layout
| File | Purpose |
|---|---|
| `graph.py` | Graph (adjacency list via dict of dicts), validation, CSV I/O, random generator |
| `shortest_path.py` | Dijkstra (heap), Dijkstra (array), Bellman-Ford, path reconstruction |
| `graph_traversal.py` | BFS, DFS, hop counts, connected components |
| `delivery_scheduler.py` | Priority/deadline heaps, nearest-neighbour, balanced greedy, 2-opt, brute-force optimum |
| `performance.py` | Timing helpers and benchmark tables |
| `visualizer.py` | Route drawing and benchmark charts (matplotlib) |
| `main.py` | Menu-driven program that connects everything |
| `tests/test_all.py` | 37 tests: valid, invalid, boundary, disconnected, scale |
| `data/` | Sample, extended, disconnected and invalid test data (CSV) |
| `outputs/` | Charts and text traces (demo, menu session, tests, benchmark) |
| `REPORT.md` | Short report (design, complexity, tests, results, use cases) |

## CSV formats
- `locations.csv`: `name,x,y` (x,y only used for drawing)
- `roads.csv`: `from,to,distance_km` (undirected, distance must be > 0)
- `deliveries.csv`: `id,location,priority,deadline_min` (priority 1=urgent..5, deadline optional)

## Assumptions
Average speed 40 km/h, 5 minutes service time per stop, roads are undirected, the vehicle
returns to the depot by default (menu option 10 lets you switch this off).
