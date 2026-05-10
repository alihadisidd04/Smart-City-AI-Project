"""
Challenge 2: Road Network Optimization
========================================

Algorithm:  Kruskal's Minimum Spanning Tree + Augmentation for Redundancy

Justification:
  The core problem is to connect all locations with minimum total road cost
  — a textbook Minimum Spanning Tree problem.  Kruskal's algorithm is optimal
  and runs in O(E log E) time.  After building the MST, we augment it to
  guarantee at least 2 edge-disjoint paths between the Primary Hospital and
  the Ambulance Depot (critical safety requirement).

Alternative considered — Prim's algorithm:
  Prim's also produces an optimal MST, but Kruskal's is easier to implement
  with Union-Find and naturally handles the edge-based augmentation step.

Edge costs:
  - Standard road: 1.0
  - Road through residential zone: 0.8
  - After augmentation, extra edges are added at their natural cost
"""

import random
from collections import defaultdict, deque


class UnionFind:
    """Disjoint-set / Union-Find data structure for Kruskal's algorithm."""

    def __init__(self, elements):
        self.parent = {e: e for e in elements}
        self.rank = {e: 0 for e in elements}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]  # Path compression
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


class RoadNetworkOptimizer:
    """Build the optimal road network using Kruskal's MST + redundancy augmentation."""

    def __init__(self, city_graph):
        self.graph = city_graph

    def solve(self):
        """Build the road network and apply it to the shared graph."""
        self.graph.log_event("═══ Challenge 2: Road Network Optimization ═══")
        self.graph.log_event("Algorithm: Kruskal's MST + redundancy augmentation")

        # Step 1: Generate all possible edges with costs
        all_edges = self._generate_all_edges()
        self.graph.log_event(f"Total possible roads: {len(all_edges)}")

        # Step 2: Build MST using Kruskal's algorithm
        mst_edges, mst_cost = self._kruskal_mst(all_edges)
        self.graph.log_event(f"MST built: {len(mst_edges)} roads, total cost: {mst_cost:.1f}")

        # Step 3: Apply MST edges to the graph
        for pos1, pos2, cost in mst_edges:
            self.graph.add_road(pos1, pos2, cost)

        # Step 4: Ensure 2 independent paths between Primary Hospital and Ambulance Depot
        extra_edges, extra_cost = self._ensure_redundancy(all_edges, mst_edges)
        self.graph.log_event(
            f"Redundancy: {len(extra_edges)} extra roads added (cost: {extra_cost:.1f})")

        total_cost = mst_cost + extra_cost
        total_roads = len(mst_edges) + len(extra_edges)
        self.graph.log_event(f"✓ Total: {total_roads} roads, total cost: {total_cost:.1f}")

        # Verify connectivity
        if self._verify_full_connectivity():
            self.graph.log_event("✓ All locations are connected")
        else:
            self.graph.log_event("⚠ WARNING: Not all locations connected")

        # Verify redundancy
        hospital = self.graph.get_primary_hospital()
        depots = self.graph.get_ambulance_depots()
        if hospital and depots:
            depot = depots[0]
            paths = self._find_edge_disjoint_paths(hospital, depot)
            self.graph.log_event(
                f"✓ {len(paths)} independent path(s) between Hospital@{hospital} and Depot@{depot}")

        self.graph.log_event("═══ Challenge 2 complete ═══")
        return True

    # ─── Edge Generation ────────────────────────────────────────────────

    def _generate_all_edges(self):
        """Generate all possible edges (4-connected grid) with costs."""
        edges = []
        visited_edges = set()

        for r in range(self.graph.rows):
            for c in range(self.graph.cols):
                pos = (r, c)
                for nb in self.graph.get_neighbors(pos):
                    key = self.graph.edge_key(pos, nb)
                    if key not in visited_edges:
                        visited_edges.add(key)
                        cost = self._calculate_edge_cost(pos, nb)
                        edges.append((pos, nb, cost))

        return edges

    def _calculate_edge_cost(self, pos1, pos2):
        """Calculate the base road cost between two positions."""
        node1 = self.graph.nodes[pos1]
        node2 = self.graph.nodes[pos2]

        # Roads through residential zones cost 0.8
        if (node1.location_type == 'Residential' and
                node2.location_type == 'Residential'):
            return 0.8

        # One end is residential
        if (node1.location_type == 'Residential' or
                node2.location_type == 'Residential'):
            return 0.9

        # Standard road cost
        return 1.0

    # ─── Kruskal's MST ─────────────────────────────────────────────────

    def _kruskal_mst(self, all_edges):
        """Kruskal's algorithm: sort edges by cost, add if no cycle."""
        all_edges_sorted = sorted(all_edges, key=lambda e: e[2])
        nodes = list(self.graph.nodes.keys())
        uf = UnionFind(nodes)

        mst = []
        total_cost = 0.0

        for pos1, pos2, cost in all_edges_sorted:
            if uf.union(pos1, pos2):
                mst.append((pos1, pos2, cost))
                total_cost += cost
                if len(mst) == len(nodes) - 1:
                    break

        return mst, total_cost

    # ─── Redundancy Augmentation ────────────────────────────────────────

    def _ensure_redundancy(self, all_edges, mst_edges):
        """
        Ensure at least 2 edge-disjoint paths between Primary Hospital
        and the closest Ambulance Depot.
        """
        hospital = self.graph.get_primary_hospital()
        depots = self.graph.get_ambulance_depots()

        if not hospital or not depots:
            self.graph.log_event("⚠ Cannot ensure redundancy: missing hospital or depot")
            return [], 0.0

        depot = depots[0]  # Primary depot

        # Check if 2 edge-disjoint paths already exist
        paths = self._find_edge_disjoint_paths(hospital, depot)
        if len(paths) >= 2:
            return [], 0.0

        # Find non-MST edges and add cheapest ones to create second path
        mst_set = set()
        for p1, p2, _ in mst_edges:
            mst_set.add(self.graph.edge_key(p1, p2))

        non_mst = [(p1, p2, c) for p1, p2, c in all_edges
                    if self.graph.edge_key(p1, p2) not in mst_set]
        non_mst.sort(key=lambda e: e[2])

        extra = []
        extra_cost = 0.0

        # Add edges along a different path between hospital and depot
        for pos1, pos2, cost in non_mst:
            self.graph.add_road(pos1, pos2, cost)
            extra.append((pos1, pos2, cost))
            extra_cost += cost

            paths = self._find_edge_disjoint_paths(hospital, depot)
            if len(paths) >= 2:
                break

        return extra, extra_cost

    def _find_edge_disjoint_paths(self, start, end):
        """
        Find edge-disjoint paths using iterative BFS + edge removal.
        Returns list of paths (each path is a list of positions).
        """
        paths = []

        # Build adjacency from active roads
        used_edges = set()

        for _ in range(3):  # Try to find up to 3 paths
            path = self._bfs_avoid_edges(start, end, used_edges)
            if path is None:
                break
            paths.append(path)
            # Mark edges of this path as used
            for i in range(len(path) - 1):
                used_edges.add(self.graph.edge_key(path[i], path[i + 1]))

        return paths

    def _bfs_avoid_edges(self, start, end, avoid_edges):
        """BFS that avoids certain edges."""
        visited = {start}
        queue = deque([(start, [start])])

        while queue:
            pos, path = queue.popleft()
            for nb in self.graph.get_neighbors(pos):
                edge_key = self.graph.edge_key(pos, nb)
                if (edge_key not in avoid_edges and
                        edge_key in self.graph.active_roads and
                        nb not in visited):
                    if nb == end:
                        return path + [nb]
                    visited.add(nb)
                    queue.append((nb, path + [nb]))

        return None

    # ─── Verification ───────────────────────────────────────────────────

    def _verify_full_connectivity(self):
        """Verify that all nodes are connected via active roads."""
        start = list(self.graph.nodes.keys())[0]
        visited = set()
        queue = deque([start])
        visited.add(start)

        while queue:
            pos = queue.popleft()
            for nb in self.graph.get_passable_neighbors(pos):
                if nb not in visited:
                    visited.add(nb)
                    queue.append(nb)

        return len(visited) == len(self.graph.nodes)
