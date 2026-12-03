"""
main.py - Smart Delivery Route Optimizer (menu-driven, one connected program)

Run :  python main.py            interactive menu
       python main.py --demo     scripted end-to-end demo (saves charts in outputs/)
"""
import os
import sys

from graph import Graph, GraphError
from shortest_path import shortest_path, INF
from graph_traversal import bfs_order, dfs_order, bfs_hops, connected_components, is_connected
from delivery_scheduler import (Delivery, STRATEGIES, plan_deliveries, compare_strategies,
                                load_deliveries)
import performance
import visualizer

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs")
os.makedirs(OUT, exist_ok=True)

MENU = """
================ SMART DELIVERY ROUTE OPTIMIZER ================
 1. Load sample network (5 cities)        7. Shortest path between two locations
 2. Load network from CSV files           8. BFS / DFS / connectivity check
 3. Add location                          9. Manage deliveries (add / load / clear)
 4. Add road                             10. Optimise delivery schedule
 5. Remove road                          11. Visualise last route (PNG)
 6. View network                         12. Performance benchmark
 0. Exit
================================================================"""


class App:
    def __init__(self):
        self.graph = Graph()
        self.depot = None
        self.deliveries = []
        self.plans = []
        self.best = None

    # ------------------------------------------------------------ input helpers
    @staticmethod
    def ask(prompt):
        try:
            return input(prompt).strip()
        except EOFError:
            print("\n(input closed - exiting)")
            raise SystemExit(0)

    def ask_float(self, prompt):
        raw = self.ask(prompt)
        try:
            return float(raw)
        except ValueError:
            raise GraphError(f"'{raw}' is not a valid number.")

    def ask_int(self, prompt):
        raw = self.ask(prompt)
        try:
            return int(raw)
        except ValueError:
            raise GraphError(f"'{raw}' is not a valid whole number.")

    def need_network(self):
        if self.graph.num_locations == 0:
            raise GraphError("The network is empty - use option 1 or 2 first.")

    # ------------------------------------------------------------------ actions
    def load_sample(self):
        self.graph = Graph.from_csv(os.path.join(DATA, "locations.csv"), os.path.join(DATA, "roads.csv"))
        self.depot = "Delhi"
        self.deliveries = load_deliveries(os.path.join(DATA, "deliveries.csv"))
        print(f"Loaded sample network and {len(self.deliveries)} deliveries. Depot = {self.depot}.")

    def load_csv(self):
        loc = self.ask("Locations CSV path (e.g. data/ncr_locations.csv): ")
        roads = self.ask("Roads CSV path     (e.g. data/ncr_roads.csv): ")
        self.graph = Graph.from_csv(loc, roads)
        self.depot = self.graph.locations()[0] if self.graph.num_locations else None
        self.deliveries, self.plans, self.best = [], [], None
        print(f"Loaded {self.graph.num_locations} locations, {self.graph.num_roads} roads. "
              f"Depot = {self.depot}.")

    def add_location(self):
        name = self.ask("New location name: ")
        x = self.ask("x / longitude (blank to skip): ")
        y = self.ask("y / latitude  (blank to skip): ") if x else ""
        try:
            self.graph.add_location(name, float(x) if x else None, float(y) if y else None)
        except ValueError:
            raise GraphError("Coordinates must be numbers.")
        if self.depot is None:
            self.depot = name.strip()
        print(f"Added location '{name.strip()}'.")

    def add_road(self):
        self.need_network()
        u, v = self.ask("From: "), self.ask("To  : ")
        self.graph.add_road(u, v, self.ask_float("Distance (km): "))
        print("Road saved.")

    def remove_road(self):
        self.need_network()
        self.graph.remove_road(self.ask("From: "), self.ask("To  : "))
        print("Road removed.")

    def view(self):
        print(self.graph.describe())
        if self.graph.num_locations:
            print(f"Depot: {self.depot}   Connected: {is_connected(self.graph)}")

    def shortest(self):
        self.need_network()
        s, t = self.ask("Source     : "), self.ask("Destination: ")
        dist, path = shortest_path(self.graph, s, t)
        if dist == INF:
            print(f"No route exists between {s} and {t} (they are in different components).")
        else:
            print(f"Shortest distance: {dist:g} km\nPath: {' -> '.join(path)}")

    def traversal(self):
        self.need_network()
        s = self.ask("Start location: ")
        print("BFS order :", " -> ".join(bfs_order(self.graph, s)))
        print("DFS order :", " -> ".join(dfs_order(self.graph, s)))
        print("Hops from start:", dict(bfs_hops(self.graph, s)))
        comps = connected_components(self.graph)
        print(f"Connected components: {len(comps)}")
        for i, c in enumerate(comps, 1):
            print(f"  {i}. {', '.join(c)}")

    def manage_deliveries(self):
        self.need_network()
        print("  a) add delivery   b) load deliveries CSV   c) clear   d) list   e) set depot")
        c = self.ask("Choice: ").lower()
        if c == "a":
            loc = self.graph.resolve(self.ask("Delivery location: "))
            pr = self.ask_int("Priority 1(urgent)-5: ")
            dl = self.ask("Deadline in minutes (blank = none): ")
            nid = max([d.id for d in self.deliveries], default=0) + 1
            self.deliveries.append(Delivery(nid, loc, pr, float(dl) if dl else None))
            print(f"Delivery #{nid} added.")
        elif c == "b":
            self.deliveries = load_deliveries(self.ask("CSV path: "))
            print(f"Loaded {len(self.deliveries)} deliveries.")
        elif c == "c":
            self.deliveries = []
            print("All deliveries cleared.")
        elif c == "d":
            if not self.deliveries:
                print("(no deliveries)")
            for d in self.deliveries:
                print(f"  #{d.id:<3} {d.location:<14} priority={d.priority} deadline={d.deadline}")
        elif c == "e":
            self.depot = self.graph.resolve(self.ask("Depot location: "))
            print(f"Depot set to {self.depot}.")
        else:
            raise GraphError("Choose a, b, c, d or e.")

    def optimise(self):
        self.need_network()
        if not self.deliveries:
            raise GraphError("No deliveries yet - use option 9.")
        ret = self.ask("Return to depot at the end? (y/n) [y]: ").lower() != "n"
        self.plans = compare_strategies(self.graph, self.depot, self.deliveries, ret)
        print()
        for p in self.plans:
            print(p.summary(), "\n")
        feasible = [p for p in self.plans if p.strategy != "optimal"]
        self.best = min(feasible, key=lambda p: (len(p.late), p.total_km))
        print(f">>> Recommended: '{self.best.strategy}' (fewest late deliveries, then shortest distance)")

    def visualise(self):
        self.need_network()
        if not self.best:
            raise GraphError("Run option 10 first so there is a route to draw.")
        stops = [d.location for d in self.best.order]
        p1 = visualizer.draw_network(self.graph, self.best.full_path, stops, self.depot,
                                     f"Optimised route ({self.best.strategy}) - {self.best.total_km:.0f} km",
                                     os.path.join(OUT, "route.png"))
        p2 = visualizer.plot_strategy_comparison(self.plans, os.path.join(OUT, "strategy_comparison.png"))
        print(f"Saved: {p1}\nSaved: {p2}")

    def benchmark(self):
        raw = self.ask("Graph sizes, comma separated [50,100,200,400,800]: ")
        try:
            sizes = [int(x) for x in raw.split(",")] if raw else [50, 100, 200, 400, 800]
        except ValueError:
            raise GraphError("Sizes must be whole numbers separated by commas.")
        if any(s < 2 or s > 5000 for s in sizes):
            raise GraphError("Each size must be between 2 and 5000.")
        rows = performance.benchmark_shortest_path(sizes)
        print(performance.format_sp_table(rows))
        print("\nScheduling (nearest neighbour vs NN + 2-opt):")
        srows = performance.benchmark_scheduling([10, 20, 40, 80])
        print(performance.format_sched_table(srows))
        print("Saved:", visualizer.plot_shortest_path_benchmark(rows, os.path.join(OUT, "benchmark_shortest_path.png")))
        print("Saved:", visualizer.plot_scheduling_benchmark(srows, os.path.join(OUT, "benchmark_scheduling.png")))

    # --------------------------------------------------------------------- loop
    def run(self):
        actions = {"1": self.load_sample, "2": self.load_csv, "3": self.add_location,
                   "4": self.add_road, "5": self.remove_road, "6": self.view,
                   "7": self.shortest, "8": self.traversal, "9": self.manage_deliveries,
                   "10": self.optimise, "11": self.visualise, "12": self.benchmark}
        while True:
            print(MENU)
            choice = self.ask("Enter choice: ")
            if choice == "0":
                print("Goodbye!")
                return
            action = actions.get(choice)
            if not action:
                print("Invalid choice - please enter a number from 0 to 12.")
                continue
            try:
                action()
            except GraphError as e:
                print(f"[Error] {e}")
            except KeyboardInterrupt:
                print("\n[Cancelled]")


def demo():
    """Non-interactive walk-through of every module (used for the screenshots/output trace)."""
    app = App()
    app.load_sample()
    app.view()
    print("\n--- Shortest path Gurgaon -> Ghaziabad ---")
    d, p = shortest_path(app.graph, "Gurgaon", "Ghaziabad")
    print(f"{d:g} km via {' -> '.join(p)}")
    print("\n--- Traversals from Delhi ---")
    print("BFS:", bfs_order(app.graph, "Delhi"))
    print("DFS:", dfs_order(app.graph, "Delhi"))
    print("\n--- Scheduling strategies ---")
    app.plans = compare_strategies(app.graph, app.depot, app.deliveries)
    for pl in app.plans:
        print(pl.summary(), "\n")
    app.best = min([x for x in app.plans if x.strategy != "optimal"], key=lambda x: (len(x.late), x.total_km))
    print("Recommended:", app.best.strategy)
    stops = [x.location for x in app.best.order]
    print("Saved", visualizer.draw_network(app.graph, app.best.full_path, stops, app.depot,
          f"Optimised route ({app.best.strategy}) - {app.best.total_km:.0f} km", os.path.join(OUT, "route_sample.png")))
    print("Saved", visualizer.plot_strategy_comparison(app.plans, os.path.join(OUT, "strategy_comparison.png")))

    print("\n--- Extended NCR network (10 cities, 7 deliveries) ---")
    g = Graph.from_csv(os.path.join(DATA, "ncr_locations.csv"), os.path.join(DATA, "ncr_roads.csv"))
    ds = load_deliveries(os.path.join(DATA, "ncr_deliveries.csv"))
    plans = compare_strategies(g, "Delhi", ds)
    for pl in plans:
        print(pl.summary(), "\n")
    best = min([x for x in plans if x.strategy != "optimal"], key=lambda x: (len(x.late), x.total_km))
    print("Saved", visualizer.draw_network(g, best.full_path, [x.location for x in best.order], "Delhi",
          f"NCR network - route ({best.strategy}) - {best.total_km:.0f} km", os.path.join(OUT, "route_ncr.png")))

    print("\n--- Disconnected network ---")
    g2 = Graph.from_csv(os.path.join(DATA, "disconnected_locations.csv"), os.path.join(DATA, "disconnected_roads.csv"))
    print("Connected:", is_connected(g2), "| components:", connected_components(g2))
    print("Delhi -> Jaipur:", shortest_path(g2, "Delhi", "Jaipur"))
    pl = plan_deliveries(g2, "Delhi", load_deliveries(os.path.join(DATA, "disconnected_deliveries.csv")), "nn+2opt")
    print(pl.summary())


if __name__ == "__main__":
    if "--demo" in sys.argv:
        demo()
    else:
        App().run()
