"""
graph.py - Graph representation of delivery locations and roads.

Data structure : adjacency list built from a hash map (dict of dicts)
                 adj[u][v] = distance in km
Why            : O(1) average edge lookup/insert, O(V + E) space, and iterating
                 the neighbours of a node costs only O(deg(v)).
"""
import csv
import math
import random


class GraphError(ValueError):
    """Raised for any invalid graph operation (bad name, weight, missing node...)."""


class Graph:
    """Undirected, weighted graph of delivery locations."""

    def __init__(self):
        self.adj = {}        # location -> {neighbour: distance_km}
        self.coords = {}     # location -> (x, y) used only for drawing
        self._index = {}     # lower-case name -> canonical name (case-insensitive lookup)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _check_weight(w):
        try:
            w = float(w)
        except (TypeError, ValueError):
            raise GraphError(f"Distance must be a number, got {w!r}.")
        if math.isnan(w) or math.isinf(w):
            raise GraphError("Distance must be a finite number.")
        if w <= 0:
            raise GraphError("Distance must be greater than 0 (Dijkstra needs positive weights).")
        return w

    def resolve(self, name):
        """Return the canonical spelling of an existing location or raise GraphError."""
        if not isinstance(name, str) or not name.strip():
            raise GraphError("Location name must be a non-empty string.")
        key = name.strip().lower()
        if key not in self._index:
            raise GraphError(f"Unknown location: '{name.strip()}'.")
        return self._index[key]

    def has_location(self, name):
        return isinstance(name, str) and name.strip().lower() in self._index

    # ---------------------------------------------------------------- mutation
    def add_location(self, name, x=None, y=None):
        if not isinstance(name, str) or not name.strip():
            raise GraphError("Location name must be a non-empty string.")
        name = name.strip()
        if name.lower() in self._index:
            raise GraphError(f"Location '{name}' already exists.")
        self._index[name.lower()] = name
        self.adj[name] = {}
        if x is not None and y is not None:
            self.coords[name] = (float(x), float(y))

    def add_road(self, u, v, distance):
        u, v = self.resolve(u), self.resolve(v)
        if u == v:
            raise GraphError("A road cannot connect a location to itself.")
        w = self._check_weight(distance)
        self.adj[u][v] = w          # re-adding an existing road updates its distance
        self.adj[v][u] = w

    def remove_road(self, u, v):
        u, v = self.resolve(u), self.resolve(v)
        if v not in self.adj[u]:
            raise GraphError(f"No road between {u} and {v}.")
        del self.adj[u][v]
        del self.adj[v][u]

    def remove_location(self, name):
        name = self.resolve(name)
        for nb in list(self.adj[name]):
            del self.adj[nb][name]
        del self.adj[name]
        self.coords.pop(name, None)
        del self._index[name.lower()]

    # ----------------------------------------------------------------- queries
    def locations(self):
        return list(self.adj)

    def edges(self):
        seen, out = set(), []
        for u, nbrs in self.adj.items():
            for v, w in nbrs.items():
                if (v, u) not in seen:
                    seen.add((u, v))
                    out.append((u, v, w))
        return out

    @property
    def num_locations(self):
        return len(self.adj)

    @property
    def num_roads(self):
        return sum(len(n) for n in self.adj.values()) // 2

    def adjacency_matrix(self):
        names = self.locations()
        idx = {n: i for i, n in enumerate(names)}
        m = [[0.0] * len(names) for _ in names]
        for u, v, w in self.edges():
            m[idx[u]][idx[v]] = m[idx[v]][idx[u]] = w
        return names, m

    def describe(self):
        if not self.adj:
            return "(network is empty)"
        lines = [f"Network: {self.num_locations} locations, {self.num_roads} roads", "",
                 "Adjacency list (km):"]
        for u in self.adj:
            nb = ", ".join(f"{v}({w:g})" for v, w in sorted(self.adj[u].items()))
            lines.append(f"  {u:<14} -> {nb if nb else '-'}")
        return "\n".join(lines)

    # --------------------------------------------------------------------- I/O
    @classmethod
    def from_csv(cls, locations_path, roads_path):
        """locations.csv: name,x,y   roads.csv: from,to,distance_km"""
        g = cls()
        try:
            with open(locations_path, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    x, y = row.get("x") or None, row.get("y") or None
                    g.add_location(row["name"], x, y)
            with open(roads_path, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    g.add_road(row["from"], row["to"], row["distance_km"])
        except FileNotFoundError as e:
            raise GraphError(f"File not found: {e.filename}")
        except (KeyError, TypeError) as e:
            raise GraphError(f"Malformed CSV (missing column/value {e}).")
        return g

    def to_csv(self, locations_path, roads_path):
        with open(locations_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["name", "x", "y"])
            for n in self.adj:
                x, y = self.coords.get(n, ("", ""))
                w.writerow([n, x, y])
        with open(roads_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["from", "to", "distance_km"])
            for u, v, d in self.edges():
                w.writerow([u, v, d])

    # ---------------------------------------------------------------- generator
    @classmethod
    def random_graph(cls, n, avg_degree=3, seed=None, max_w=50, connected=True):
        """Random graph with n locations L0..L(n-1) used for benchmarking/testing."""
        if n < 1:
            raise GraphError("Graph size must be at least 1.")
        rnd = random.Random(seed)
        g = cls()
        for i in range(n):
            g.add_location(f"L{i}", rnd.uniform(0, 100), rnd.uniform(0, 100))
        names = g.locations()
        pairs = set()
        if connected:                              # random spanning tree -> always connected
            for i in range(1, n):
                j = rnd.randrange(i)
                g.add_road(names[i], names[j], rnd.randint(1, max_w))
                pairs.add((min(i, j), max(i, j)))
        target = min(int(n * avg_degree / 2), n * (n - 1) // 2)
        guard = 0
        while len(pairs) < target and guard < target * 20:
            guard += 1
            a, b = rnd.randrange(n), rnd.randrange(n)
            if a == b or (min(a, b), max(a, b)) in pairs:
                continue
            pairs.add((min(a, b), max(a, b)))
            g.add_road(names[a], names[b], rnd.randint(1, max_w))
        return g
