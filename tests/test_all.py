"""
Phase 4 - automated test suite (valid, invalid, boundary, disconnected, scale).
Run from the project folder:   python -m unittest discover -s tests -v
"""
import os
import random
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from graph import Graph, GraphError
from shortest_path import dijkstra, dijkstra_array, bellman_ford, shortest_path, INF
from graph_traversal import bfs_order, dfs_order, connected_components, is_connected
from delivery_scheduler import (Delivery, DistanceOracle, plan_deliveries, order_by_priority,
                                order_by_deadline, order_nearest, two_opt, order_optimal,
                                tour_cost, load_deliveries)

DATA = os.path.join(os.path.dirname(__file__), "..", "data")


def sample():
    return Graph.from_csv(os.path.join(DATA, "locations.csv"), os.path.join(DATA, "roads.csv"))


def disconnected():
    return Graph.from_csv(os.path.join(DATA, "disconnected_locations.csv"),
                          os.path.join(DATA, "disconnected_roads.csv"))


# ------------------------------------------------------------------ VALID
class TestValid(unittest.TestCase):
    def test_01_shortest_path_known_answer(self):
        d, p = shortest_path(sample(), "Gurgaon", "Ghaziabad")
        self.assertEqual(d, 58)
        self.assertEqual(p, ["Gurgaon", "Delhi", "Ghaziabad"])

    def test_02_indirect_route_beats_direct_edge(self):
        g = Graph()
        for n in "ABC":
            g.add_location(n)
        g.add_road("A", "C", 10)
        g.add_road("A", "B", 2)
        g.add_road("B", "C", 3)
        self.assertEqual(shortest_path(g, "A", "C"), (5, ["A", "B", "C"]))

    def test_03_three_algorithms_agree_on_random_graphs(self):
        for seed in range(5):
            g = Graph.random_graph(60, 3, seed)
            a, _ = dijkstra(g, "L0")
            b, _ = dijkstra_array(g, "L0")
            c, _ = bellman_ford(g, "L0")
            for k in a:
                self.assertAlmostEqual(a[k], b[k])
                self.assertAlmostEqual(a[k], c[k])

    def test_04_case_insensitive_lookup(self):
        self.assertEqual(shortest_path(sample(), "delhi", "NOIDA")[0], 25)

    def test_05_bfs_dfs_visit_every_node_once(self):
        g = sample()
        for order in (bfs_order(g, "Delhi"), dfs_order(g, "Delhi")):
            self.assertEqual(sorted(order), sorted(g.locations()))
            self.assertEqual(len(order), len(set(order)))

    def test_06_priority_heap_order(self):
        ds = [Delivery(1, "A", 3), Delivery(2, "A", 1), Delivery(3, "A", 2), Delivery(4, "A", 1, 30)]
        self.assertEqual([d.id for d in order_by_priority(ds)], [4, 2, 3, 1])

    def test_07_earliest_deadline_first(self):
        ds = [Delivery(1, "A", 3, 90), Delivery(2, "A", 3, 30), Delivery(3, "A", 3)]
        self.assertEqual([d.id for d in order_by_deadline(ds)], [2, 1, 3])

    def test_08_every_strategy_serves_all_stops(self):
        g, ds = sample(), load_deliveries(os.path.join(DATA, "deliveries.csv"))
        for s in ["priority", "deadline", "nearest", "balanced", "nn+2opt", "optimal"]:
            plan = plan_deliveries(g, "Delhi", ds, s)
            self.assertEqual(sorted(d.id for d in plan.order), [1, 2, 3, 4], s)
            self.assertEqual(plan.full_path[0], "Delhi")
            self.assertEqual(plan.full_path[-1], "Delhi")

    def test_09_two_opt_never_worse_and_optimal_is_lower_bound(self):
        rnd = random.Random(3)
        for seed in range(5):
            g = Graph.random_graph(40, 3, seed)
            o = DistanceOracle(g)
            ds = [Delivery(i, l) for i, l in enumerate(rnd.sample(g.locations()[1:], 7))]
            nn = order_nearest(o, "L0", ds)
            imp = two_opt(o, "L0", nn)
            best = order_optimal(o, "L0", ds)
            self.assertLessEqual(tour_cost(o, "L0", imp), tour_cost(o, "L0", nn) + 1e-9)
            self.assertLessEqual(tour_cost(o, "L0", best), tour_cost(o, "L0", imp) + 1e-9)

    def test_10_csv_round_trip(self):
        g = sample()
        with tempfile.TemporaryDirectory() as t:
            a, b = os.path.join(t, "l.csv"), os.path.join(t, "r.csv")
            g.to_csv(a, b)
            g2 = Graph.from_csv(a, b)
        self.assertEqual(g2.num_locations, g.num_locations)
        self.assertEqual(g2.num_roads, g.num_roads)

    def test_11_late_delivery_detected(self):
        g = sample()
        plan = plan_deliveries(g, "Delhi", [Delivery(1, "Gurgaon", 1, 10)], "priority")
        self.assertEqual(plan.late, [1])          # 30 km at 40 km/h = 45 min > 10 min


# ---------------------------------------------------------------- INVALID
class TestInvalid(unittest.TestCase):
    def setUp(self):
        self.g = sample()

    def test_12_negative_distance_rejected(self):
        with self.assertRaises(GraphError):
            self.g.add_road("Delhi", "Noida", -5)

    def test_13_zero_nan_inf_and_text_distance_rejected(self):
        for bad in (0, float("nan"), float("inf"), "abc", None):
            with self.assertRaises(GraphError, msg=repr(bad)):
                self.g.add_road("Delhi", "Noida", bad)

    def test_14_self_loop_rejected(self):
        with self.assertRaises(GraphError):
            self.g.add_road("Delhi", "Delhi", 5)

    def test_15_duplicate_and_empty_location_rejected(self):
        with self.assertRaises(GraphError):
            self.g.add_location("delhi")
        for bad in ("", "   ", None, 42):
            with self.assertRaises(GraphError):
                self.g.add_location(bad)

    def test_16_unknown_location_rejected(self):
        with self.assertRaises(GraphError):
            shortest_path(self.g, "Delhi", "Mumbai")
        with self.assertRaises(GraphError):
            self.g.add_road("Delhi", "Mumbai", 5)
        with self.assertRaises(GraphError):
            self.g.remove_road("Gurgaon", "Noida")     # both exist, but no road

    def test_17_bad_priority_and_deadline_rejected(self):
        for p in (0, 6, -1, 2.5, "high"):
            with self.assertRaises(GraphError):
                Delivery(1, "Delhi", p)
        with self.assertRaises(GraphError):
            Delivery(1, "Delhi", 2, -10)

    def test_18_bad_files_rejected(self):
        with self.assertRaises(GraphError):
            Graph.from_csv("nope.csv", "nope2.csv")
        with self.assertRaises(GraphError):
            Graph.from_csv(os.path.join(DATA, "locations.csv"), os.path.join(DATA, "invalid_roads.csv"))
        with self.assertRaises(GraphError):
            load_deliveries("missing.csv")

    def test_19_unknown_strategy_rejected(self):
        with self.assertRaises(GraphError):
            plan_deliveries(self.g, "Delhi", [Delivery(1, "Noida")], "magic")

    def test_20_brute_force_limit_enforced(self):
        o = DistanceOracle(self.g)
        with self.assertRaises(GraphError):
            order_optimal(o, "Delhi", [Delivery(i, "Noida") for i in range(9)])


# --------------------------------------------------------------- BOUNDARY
class TestBoundary(unittest.TestCase):
    def test_21_single_node_graph(self):
        g = Graph()
        g.add_location("Solo")
        self.assertEqual(shortest_path(g, "Solo", "Solo"), (0.0, ["Solo"]))
        self.assertTrue(is_connected(g))

    def test_22_empty_graph(self):
        g = Graph()
        self.assertTrue(is_connected(g))
        self.assertEqual(connected_components(g), [])

    def test_23_source_equals_target(self):
        self.assertEqual(shortest_path(sample(), "Noida", "Noida"), (0.0, ["Noida"]))

    def test_24_no_deliveries(self):
        plan = plan_deliveries(sample(), "Delhi", [], "nn+2opt")
        self.assertEqual(plan.order, [])
        self.assertEqual(plan.total_km, 0.0)

    def test_25_single_delivery_round_trip(self):
        plan = plan_deliveries(sample(), "Delhi", [Delivery(1, "Noida")], "nn+2opt")
        self.assertEqual(plan.total_km, 50)

    def test_26_delivery_at_depot(self):
        plan = plan_deliveries(sample(), "Delhi", [Delivery(1, "Delhi")], "nearest")
        self.assertEqual(plan.total_km, 0)

    def test_27_two_deliveries_same_location(self):
        plan = plan_deliveries(sample(), "Delhi", [Delivery(1, "Noida"), Delivery(2, "Noida")], "nn+2opt")
        self.assertEqual(plan.total_km, 50)

    def test_28_open_route_without_return(self):
        plan = plan_deliveries(sample(), "Delhi", [Delivery(1, "Noida")], "nn+2opt", return_to_depot=False)
        self.assertEqual(plan.total_km, 25)

    def test_29_remove_road_disconnects_graph(self):
        g = sample()
        g.remove_road("Delhi", "Gurgaon")
        g.remove_road("Gurgaon", "Faridabad")
        self.assertFalse(is_connected(g))
        self.assertEqual(shortest_path(g, "Delhi", "Gurgaon"), (INF, []))

    def test_30_remove_location(self):
        g = sample()
        g.remove_location("Noida")
        self.assertFalse(g.has_location("Noida"))
        self.assertTrue(all("Noida" not in n for n in g.adj.values()))


# ------------------------------------------------------------ DISCONNECTED
class TestDisconnected(unittest.TestCase):
    def test_31_components_found(self):
        comps = connected_components(disconnected())
        self.assertEqual(len(comps), 2)
        self.assertEqual(sorted(len(c) for c in comps), [2, 3])

    def test_32_unreachable_gives_infinity(self):
        self.assertEqual(shortest_path(disconnected(), "Delhi", "Jaipur"), (INF, []))

    def test_33_all_algorithms_report_inf(self):
        g = disconnected()
        for fn in (dijkstra, dijkstra_array, bellman_ford):
            self.assertEqual(fn(g, "Delhi")[0]["Jaipur"], INF)

    def test_34_unreachable_deliveries_skipped_not_crashed(self):
        ds = load_deliveries(os.path.join(DATA, "disconnected_deliveries.csv"))
        plan = plan_deliveries(disconnected(), "Delhi", ds, "nn+2opt")
        self.assertEqual([d.id for d in plan.unreachable], [2])
        self.assertEqual(sorted(d.id for d in plan.order), [1, 3])

    def test_35_random_disconnected_graph(self):
        g = Graph.random_graph(50, 0.5, seed=2, connected=False)
        self.assertGreater(len(connected_components(g)), 1)
        dist, _ = dijkstra(g, "L0")
        self.assertIn(INF, dist.values())


# ------------------------------------------------------------------ SCALE
class TestScale(unittest.TestCase):
    def test_36_large_graph_runs_quickly(self):
        g = Graph.random_graph(3000, 3, seed=1)
        t0 = time.perf_counter()
        dist, _ = dijkstra(g, "L0")
        self.assertLess(time.perf_counter() - t0, 2.0)
        self.assertTrue(all(v < INF for v in dist.values()))

    def test_37_large_scheduling_run(self):
        g = Graph.random_graph(500, 3, seed=4)
        rnd = random.Random(1)
        ds = [Delivery(i, l) for i, l in enumerate(rnd.sample(g.locations()[1:], 60))]
        plan = plan_deliveries(g, "L0", ds, "nn+2opt")
        self.assertEqual(len(plan.order), 60)


if __name__ == "__main__":
    unittest.main(verbosity=2)
