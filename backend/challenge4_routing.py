"""
Challenge 4: Emergency Routing Under Changing Conditions
=========================================================

Algorithm:  A* Search with Dynamic Replanning

Justification:
  A* is the gold standard for shortest-path search in grid-based graphs.
  With an admissible and consistent heuristic (Manhattan distance on a
  4-connected grid), A* guarantees finding the shortest path.
  When a road is blocked mid-journey, we re-run A* from the current position
  — this is simpler and more robust than D* Lite for our grid size.

Heuristic:  Manhattan distance
  - Admissible: never overestimates (each step covers at most 1 grid unit)
  - Consistent: h(n) ≤ cost(n,n') + h(n')
  These properties guarantee optimality.

Alternative considered — Dijkstra's algorithm:
  Dijkstra is optimal but does not use a heuristic, making it explore many
  more nodes.  A* with Manhattan distance focuses the search toward the goal
  and is strictly faster in practice for grid pathfinding.

Features:
  - Visits all trapped civilians in sequence
  - Immediate replanning when roads are blocked
  - Supports weighted edges (crime risk multiplier from Challenge 5)
"""

import heapq
import math


class EmergencyRouter:
    """A* pathfinding with dynamic replanning for emergency routing."""

    def __init__(self, city_graph):
        self.graph = city_graph
        self.current_path = []
        self.current_position = None
        self.civilians_queue = []   # Ordered list of civilians to rescue
        self.team_started = False
        # Global lower bound on any traversable edge cost in this project.
        # Base cost minimum is 0.8 and risk multipliers are >= 1.0.
        self.min_step_cost = 0.8

    def solve(self, start, civilians):
        """
        Plan a route from start through all civilians in sequence.
        Uses nearest-neighbor heuristic to optimize visit order.
        Returns the initial full path.
        """
        self.graph.log_event("=== Challenge 4: Emergency Routing (A*) ===")
        self.graph.log_event(f"Algorithm: A* with Manhattan distance heuristic")
        self.graph.log_event(f"Start: {start}, Civilians to rescue: {civilians}")

        self.current_position = start

        # Optimize visit order using nearest-neighbor heuristic
        ordered = self._nearest_neighbor_order(start, civilians)
        self.graph.log_event(f"Optimized visit order (nearest-neighbor): {ordered}")

        self.civilians_queue = ordered
        self.graph.civilians_to_rescue = list(ordered)
        self.graph.rescued_civilians = []
        self.team_started = True

        full_path = self._plan_full_route()

        if full_path:
            self.current_path = full_path
            self.graph.emergency_path = full_path
            total_cost = self._calculate_path_cost(full_path)
            self.graph.log_event(f"Route planned: {len(full_path)} steps, cost: {total_cost:.1f}")
        else:
            self.graph.log_event("No route available to reach all civilians")

        self.graph.log_event("=== Challenge 4 initialized ===")
        return full_path

    # ─── A* Search ──────────────────────────────────────────────────────

    def astar(self, start, goal):
        """
        A* search from start to goal on the shared city graph.
        
        Uses Manhattan distance as heuristic (admissible + consistent).
        Returns (path, cost) or (None, inf) if no path exists.
        """
        if start == goal:
            return [start], 0

        # Priority queue: (f_score, tiebreaker, position)
        open_set = [(self._heuristic(start, goal), 0, start)]
        came_from = {}
        g_score = {start: 0}
        counter = 1

        while open_set:
            f, _, current = heapq.heappop(open_set)

            if current == goal:
                return self._reconstruct_path(came_from, current), g_score[current]

            for neighbor in self.graph.get_passable_neighbors(current):
                edge_cost = self.graph.get_road_cost(current, neighbor)
                if edge_cost == float('inf'):
                    continue

                tentative_g = g_score[current] + edge_cost

                if tentative_g < g_score.get(neighbor, float('inf')):
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f_score = tentative_g + self._heuristic(neighbor, goal)
                    heapq.heappush(open_set, (f_score, counter, neighbor))
                    counter += 1

        return None, float('inf')

    def _heuristic(self, pos, goal):
        """
        Manhattan distance heuristic.
        Admissible: never overestimates the true shortest path.
        Consistent: h(n) ≤ c(n,n') + h(n') for all edges.
        """
        manhattan = abs(pos[0] - goal[0]) + abs(pos[1] - goal[1])
        return self.min_step_cost * manhattan

    def _reconstruct_path(self, came_from, current):
        """Reconstruct path from came_from map."""
        path = [current]
        while current in came_from:
            current = came_from[current]
            path.append(current)
        return list(reversed(path))

    # --- Multi-Target Routing ---

    def _nearest_neighbor_order(self, start, civilians):
        """
        Nearest-neighbor heuristic: greedily visit the closest
        unvisited civilian next.  This approximates the optimal
        visit order (related to Travelling Salesman Problem).
        """
        ordered = []
        remaining = list(civilians)
        pos = start
        while remaining:
            nearest = min(
                remaining,
                key=lambda c: abs(c[0] - pos[0]) + abs(c[1] - pos[1])
            )
            ordered.append(nearest)
            remaining.remove(nearest)
            pos = nearest
        return ordered

    def _plan_full_route(self):
        """Plan route through all civilians in sequence."""
        full_path = []
        pos = self.current_position

        for civilian in self.civilians_queue:
            segment, cost = self.astar(pos, civilian)
            if segment is None:
                self.graph.log_event(f"Cannot reach civilian at {civilian}")
                return None

            # Append segment (skip first node to avoid duplicates)
            if full_path:
                full_path.extend(segment[1:])
            else:
                full_path = segment

            pos = civilian

        return full_path

    def _calculate_path_cost(self, path):
        """Calculate total weighted cost of a path."""
        total = 0
        for i in range(len(path) - 1):
            cost = self.graph.get_road_cost(path[i], path[i + 1])
            if cost < float('inf'):
                total += cost
        return total

    # ─── Dynamic Replanning ─────────────────────────────────────────────

    def replan_from_current(self):
        """
        Replan the route from the current position.
        Called when a road is blocked during the mission.
        """
        if not self.team_started or not self.civilians_queue:
            return None

        self.graph.log_event(
            f"🔄 REPLANNING from {self.current_position} — "
            f"remaining civilians: {self.civilians_queue}")

        new_path = self._plan_full_route()

        if new_path:
            self.current_path = new_path
            self.graph.emergency_path = new_path
            cost = self._calculate_path_cost(new_path)
            self.graph.log_event(
                f"✓ New route: {len(new_path)} steps, cost: {cost:.1f}")
        else:
            self.graph.log_event("✗ No alternative route available!")
            self.current_path = []
            self.graph.emergency_path = []

        return new_path

    def advance_one_step(self):
        """
        Move the emergency team one step along the current path.
        Returns the new position, or None if journey is complete.
        """
        if not self.current_path or len(self.current_path) < 2:
            return None

        # Move to next position
        self.current_path.pop(0)
        self.current_position = self.current_path[0]
        self.graph.emergency_path = list(self.current_path)

        # Check if we've reached a civilian
        if (self.current_position in self.civilians_queue):
            self.civilians_queue.remove(self.current_position)
            self.graph.rescued_civilians.append(self.current_position)
            if self.current_position in self.graph.civilians_to_rescue:
                self.graph.civilians_to_rescue.remove(self.current_position)
            self.graph.log_event(
                f"🏥 Civilian RESCUED at {self.current_position}! "
                f"Remaining: {len(self.civilians_queue)}")

        return self.current_position

    def is_path_still_valid(self):
        """Check if the current planned path is still fully passable."""
        for i in range(len(self.current_path) - 1):
            pos1, pos2 = self.current_path[i], self.current_path[i + 1]
            if not self.graph.is_road_passable(pos1, pos2):
                return False
        return True

    def handle_road_block(self, pos1, pos2):
        """
        Called when a road is blocked.
        Checks if the block affects our route and replans if necessary.
        """
        if not self.current_path:
            return

        # Check if the blocked road is on our current path
        blocked_key = self.graph.edge_key(pos1, pos2)
        for i in range(len(self.current_path) - 1):
            path_key = self.graph.edge_key(
                self.current_path[i], self.current_path[i + 1])
            if path_key == blocked_key:
                self.graph.log_event(
                    f"⚠ Blocked road {pos1}→{pos2} is on our route! Replanning...")
                self.replan_from_current()
                return

    def get_status(self):
        """Get current routing status."""
        return {
            'position': self.current_position,
            'remaining_civilians': list(self.civilians_queue),
            'path_length': len(self.current_path),
            'team_active': self.team_started and len(self.civilians_queue) > 0
        }
