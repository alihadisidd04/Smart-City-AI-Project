"""
CityMind - Shared City Graph
=============================
The single source of truth for the entire CityMind system.
All five challenge modules operate on this shared graph.
Any change (road blocked, risk updated, etc.) is immediately visible to all modules.

Design: Observer pattern for change propagation.
"""

import random
import math
from collections import deque, defaultdict


class NodeInfo:
    """Represents a single location (node) in the city grid."""

    def __init__(self, row, col):
        self.row = row
        self.col = col
        self.location_type = None        # 'Residential', 'Hospital', 'School', 'Industrial', 'PowerPlant', 'AmbulanceDepot'
        self.population_density = 0.0    # Numeric value: how many people live/work here
        self.risk_index = 0.0            # Dynamic risk value (updated during simulation)
        self.accessible = True           # Whether the location is currently reachable
        self.crime_risk = 'Low'          # 'High', 'Medium', 'Low'
        self.is_primary_hospital = False  # Only one hospital is designated as primary
        self.cluster_id = -1             # Cluster assignment from Challenge 5
        self.has_police = False          # Whether a police officer is deployed here

    def __repr__(self):
        return f"Node({self.row},{self.col}): {self.location_type}"

    def to_dict(self):
        return {
            'row': self.row,
            'col': self.col,
            'type': self.location_type,
            'population_density': round(self.population_density, 2),
            'risk_index': round(self.risk_index, 2),
            'accessible': self.accessible,
            'crime_risk': self.crime_risk,
            'is_primary_hospital': self.is_primary_hospital,
            'cluster_id': self.cluster_id,
            'has_police': self.has_police
        }


class CityGraph:
    """
    The shared city graph — single source of truth for all CityMind modules.
    
    Represents the city as an R×C grid-based graph where:
    - Nodes are grid positions (row, col)
    - Edges are roads connecting adjacent positions (4-connected)
    - Edge weights represent travel costs
    
    Observer pattern: modules register callbacks to be notified of changes.
    """

    def __init__(self, rows=10, cols=10):
        self.rows = rows
        self.cols = cols
        self.nodes = {}               # (row, col) -> NodeInfo
        self.edges = {}               # frozenset{pos1, pos2} -> base_cost
        self.blocked_edges = set()    # Set of frozenset edge keys
        self.active_roads = set()     # Roads built by Challenge 2
        self.ambulance_positions = [] # Current ambulance placements [(r,c), ...]
        self.police_positions = []    # Current police deployments [(r,c), ...]
        self.event_log = []           # Chronological event log
        self.observers = []           # Observer callbacks
        self.simulation_step = 0
        self.emergency_path = []      # Current emergency route for visualization
        self.civilians_to_rescue = [] # Current civilian positions
        self.rescued_civilians = []   # Already rescued
        self.emergency_team_pos = None  # Current position of the emergency team

        # Initialize all grid nodes
        for r in range(rows):
            for c in range(cols):
                self.nodes[(r, c)] = NodeInfo(r, c)

    # ─── Observer Pattern ───────────────────────────────────────────────

    def add_observer(self, callback):
        """Register an observer callback: callback(event_type, details)."""
        self.observers.append(callback)

    def notify_observers(self, event_type, details=None):
        """Notify all registered observers of a change."""
        for cb in self.observers:
            try:
                cb(event_type, details)
            except Exception:
                pass

    # ─── Event Logging ──────────────────────────────────────────────────

    def log_event(self, message):
        """Log a timestamped event."""
        entry = f"[Step {self.simulation_step}] {message}"
        self.event_log.append(entry)

    # ─── Neighbor / Adjacency ───────────────────────────────────────────

    def get_neighbors(self, pos):
        """Get all 4-connected adjacent positions within grid bounds."""
        r, c = pos
        neighbors = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < self.rows and 0 <= nc < self.cols:
                neighbors.append((nr, nc))
        return neighbors

    @staticmethod
    def edge_key(pos1, pos2):
        """Create a canonical (order-independent) edge key."""
        return frozenset([pos1, pos2])

    # ─── Road Management ────────────────────────────────────────────────

    def add_road(self, pos1, pos2, cost=1.0):
        """Build a road between two adjacent positions."""
        key = self.edge_key(pos1, pos2)
        self.edges[key] = cost
        self.active_roads.add(key)

    def get_road_cost(self, pos1, pos2):
        """
        Get effective travel cost between two adjacent positions.
        Includes crime risk multiplier from Challenge 5.
        Returns inf if road is blocked or doesn't exist.
        """
        key = self.edge_key(pos1, pos2)
        if key in self.blocked_edges:
            return float('inf')
        if key not in self.active_roads:
            return float('inf')

        base_cost = self.edges.get(key, float('inf'))
        if base_cost == float('inf'):
            return float('inf')

        # Crime risk multiplier (from Challenge 5 integration)
        node1 = self.nodes[pos1]
        node2 = self.nodes[pos2]
        risk_mult = 1.0
        for node in [node1, node2]:
            if node.crime_risk == 'High':
                risk_mult = max(risk_mult, 1.5)
            elif node.crime_risk == 'Medium':
                risk_mult = max(risk_mult, 1.2)

        return base_cost * risk_mult

    def block_road(self, pos1, pos2, reason="flooding"):
        """Block a road due to a dynamic event. All modules see this immediately."""
        key = self.edge_key(pos1, pos2)
        if key in self.active_roads and key not in self.blocked_edges:
            self.blocked_edges.add(key)
            self.log_event(f"🚧 Road BLOCKED between {pos1} and {pos2} — reason: {reason}")
            self.notify_observers('road_blocked', {
                'pos1': pos1, 'pos2': pos2, 'reason': reason
            })

    def unblock_road(self, pos1, pos2):
        """Unblock a previously blocked road."""
        key = self.edge_key(pos1, pos2)
        if key in self.blocked_edges:
            self.blocked_edges.discard(key)
            self.log_event(f"✅ Road UNBLOCKED between {pos1} and {pos2}")
            self.notify_observers('road_unblocked', {'pos1': pos1, 'pos2': pos2})

    def is_road_passable(self, pos1, pos2):
        """Check if a road exists and is currently passable."""
        key = self.edge_key(pos1, pos2)
        return key in self.active_roads and key not in self.blocked_edges

    def get_passable_neighbors(self, pos):
        """Get neighbors reachable via passable roads from a position."""
        result = []
        for nb in self.get_neighbors(pos):
            if self.is_road_passable(pos, nb) and self.nodes[nb].accessible:
                result.append(nb)
        return result

    # ─── Query Helpers ──────────────────────────────────────────────────

    def get_locations_by_type(self, loc_type):
        """Get all positions matching a given location type."""
        return [pos for pos, node in self.nodes.items()
                if node.location_type == loc_type]

    def get_primary_hospital(self):
        """Get the position of the primary hospital."""
        for pos, node in self.nodes.items():
            if node.is_primary_hospital:
                return pos
        return None

    def get_ambulance_depots(self):
        """Get positions of ambulance depots."""
        return self.get_locations_by_type('AmbulanceDepot')

    @staticmethod
    def manhattan_distance(pos1, pos2):
        """Manhattan distance between two grid positions."""
        return abs(pos1[0] - pos2[0]) + abs(pos1[1] - pos2[1])

    def bfs_shortest_path(self, start, end):
        """BFS shortest path on active/passable roads. Returns (distance, path)."""
        if start == end:
            return 0, [start]

        visited = {start}
        queue = deque([(start, [start])])

        while queue:
            pos, path = queue.popleft()
            for nb in self.get_passable_neighbors(pos):
                if nb == end:
                    return len(path), path + [nb]
                if nb not in visited:
                    visited.add(nb)
                    queue.append((nb, path + [nb]))

        return float('inf'), []

    def bfs_distance(self, start, end):
        """BFS hop-count distance (unweighted)."""
        dist, _ = self.bfs_shortest_path(start, end)
        return dist

    # ─── Serialization ──────────────────────────────────────────────────

    def get_state(self):
        """Serialize the full graph state for the frontend API."""
        state = {
            'rows': self.rows,
            'cols': self.cols,
            'nodes': [],
            'roads': [],
            'ambulance_positions': [list(p) for p in self.ambulance_positions],
            'police_positions': [list(p) for p in self.police_positions],
            'emergency_path': [list(p) for p in self.emergency_path],
            'emergency_team_pos': list(self.emergency_team_pos) if self.emergency_team_pos else None,
            'civilians_to_rescue': [list(p) for p in self.civilians_to_rescue],
            'rescued_civilians': [list(p) for p in self.rescued_civilians],
            'event_log': self.event_log[-150:],
            'simulation_step': self.simulation_step,
        }

        for pos, node in self.nodes.items():
            state['nodes'].append(node.to_dict())

        for edge_key in self.active_roads:
            edge_list = list(edge_key)
            if len(edge_list) == 2:
                pos1, pos2 = edge_list[0], edge_list[1]
                state['roads'].append({
                    'from': list(pos1),
                    'to': list(pos2),
                    'cost': round(self.edges.get(edge_key, 1.0), 2),
                    'blocked': edge_key in self.blocked_edges
                })

        return state
