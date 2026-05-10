"""
CityMind - 20-Step Simulation Orchestrator
============================================

Integrates all five challenges into a unified simulation:
  Step 0:   City layout (Ch.1), road network (Ch.2), crime prediction (Ch.5)
  Step 0:   Initial ambulance placement (Ch.3)
  Steps 1-20: Dynamic events — flooding, emergency routing, re-evaluation

At each simulation step:
  1. Possibly block a random road (flooding event)
  2. Possibly unblock a previously blocked road
  3. Trigger emergency routing if civilians are trapped (Ch.4)
  4. Re-evaluate ambulance placement when risk weights shift (Ch.3)
  5. Log all events to the shared event log
"""

import random
from challenge1_layout import CityLayoutCSP
from challenge2_roads import RoadNetworkOptimizer
from challenge3_ambulance import AmbulancePlacementGA
from challenge4_routing import EmergencyRouter
from challenge5_crime import CrimeRiskPredictor
from city_graph import CityGraph


class CitySimulation:
    """Orchestrates the full CityMind simulation."""

    def __init__(self, rows=10, cols=10):
        self.graph = CityGraph(rows, cols)
        self.router = None
        self.ambulance_solver = None
        self.crime_solver = None
        self.initialized = False
        self.max_steps = 20
        self.flood_history = []

    # ─── Initialization ─────────────────────────────────────────────────

    def initialize(self):
        """Run all five challenges to set up the city."""
        self.graph.log_event("╔══════════════════════════════════════════════╗")
        self.graph.log_event("║       CityMind System Initialization        ║")
        self.graph.log_event("╚══════════════════════════════════════════════╝")

        # Challenge 1: City Layout Planning (CSP)
        layout_solver = CityLayoutCSP(self.graph)
        if not layout_solver.solve():
            self.graph.log_event("FATAL: Layout planning failed")
            return False

        # Challenge 2: Road Network Optimization (Kruskal's MST)
        road_solver = RoadNetworkOptimizer(self.graph)
        if not road_solver.solve():
            self.graph.log_event("FATAL: Road network optimization failed")
            return False

        # Challenge 5: Crime Risk Prediction (K-Means + Decision Tree)
        # Run BEFORE ambulance placement so risk weights are available
        self.crime_solver = CrimeRiskPredictor(self.graph)
        if not self.crime_solver.solve():
            self.graph.log_event("FATAL: Crime risk prediction failed")
            return False

        # Challenge 3: Ambulance Placement (Genetic Algorithm)
        self.ambulance_solver = AmbulancePlacementGA(self.graph, num_ambulances=3)
        if not self.ambulance_solver.solve():
            self.graph.log_event("FATAL: Ambulance placement failed")
            return False

        # Challenge 4: Initialize router (will be used during simulation)
        self.router = EmergencyRouter(self.graph)

        self.initialized = True
        self.graph.log_event("╔══════════════════════════════════════════════╗")
        self.graph.log_event("║     Initialization Complete — Ready!        ║")
        self.graph.log_event("╚══════════════════════════════════════════════╝")
        return True

    # ─── Simulation Steps ───────────────────────────────────────────────

    def run_step(self):
        """Execute one simulation step."""
        if not self.initialized:
            return False

        self.graph.simulation_step += 1
        step = self.graph.simulation_step
        self.graph.log_event(f"━━━ Simulation Step {step}/{self.max_steps} ━━━")

        # 1. Random flooding event (40% chance each step)
        if random.random() < 0.4:
            self._trigger_flood()

        # 2. Possibly unblock a road (20% chance for each blocked road)
        blocked_copy = list(self.graph.blocked_edges)
        for edge_key in blocked_copy:
            if random.random() < 0.2:
                edge_list = list(edge_key)
                if len(edge_list) == 2:
                    self.graph.unblock_road(edge_list[0], edge_list[1])

        # 3. Dynamic risk shift to reflect changing city conditions
        self._shift_dynamic_risk()

        # 4. Emergency event — trap civilians (30% chance if no active emergency)
        if (not self.router.team_started or
                len(self.router.civilians_queue) == 0) and random.random() < 0.3:
            self._trigger_emergency()

        # 5. Advance emergency team if active
        if self.router.team_started and len(self.router.civilians_queue) > 0:
            # Check if path is still valid
            if not self.router.is_path_still_valid():
                self.router.replan_from_current()

            # Move 2 steps per simulation step
            for _ in range(2):
                result = self.router.advance_one_step()
                if result is None:
                    break

            # Update emergency team position on graph
            self.graph.emergency_team_pos = self.router.current_position

        # 6. Re-evaluate ambulance placement every 5 steps (fast mode)
        if step % 5 == 0:
            self.graph.log_event("Re-evaluating ambulance placements...")
            # Use fewer generations for quick re-evaluation
            self.ambulance_solver.generations = 30
            self.ambulance_solver.pop_size = 30
            self.ambulance_solver.solve()
            # Reset for potential future full runs
            self.ambulance_solver.generations = 100
            self.ambulance_solver.pop_size = 60

        self.graph.log_event(f"  Blocked roads: {len(self.graph.blocked_edges)}")
        return True

    def run_full_simulation(self):
        """Run all 20 simulation steps."""
        if not self.initialized:
            self.initialize()

        results = []
        for _ in range(self.max_steps):
            if self.graph.simulation_step >= self.max_steps:
                break
            self.run_step()
            results.append(self.graph.get_state())

        self.graph.log_event("╔══════════════════════════════════════════════╗")
        self.graph.log_event("║       Simulation Complete (20 steps)        ║")
        self.graph.log_event("╚══════════════════════════════════════════════╝")
        return results

    # ─── Event Triggers ─────────────────────────────────────────────────

    def _trigger_flood(self):
        """Block a random active road due to flooding."""
        active = [e for e in self.graph.active_roads
                  if e not in self.graph.blocked_edges]
        if not active:
            return

        edge = random.choice(active)
        edge_list = list(edge)
        if len(edge_list) == 2:
            pos1, pos2 = edge_list[0], edge_list[1]
            self.graph.block_road(pos1, pos2, "flooding")
            self.flood_history.append((self.graph.simulation_step, pos1, pos2))

            # Notify router if it has an active route
            if self.router:
                self.router.handle_road_block(pos1, pos2)

    def _trigger_emergency(self):
        """Generate trapped civilians for the emergency team to rescue."""
        # Pick 2-4 random residential locations as trapped civilians
        residential = self.graph.get_locations_by_type('Residential')
        if len(residential) < 2:
            return

        num_civilians = random.randint(2, min(4, len(residential)))
        civilians = random.sample(residential, num_civilians)

        # Start from nearest ambulance depot or hospital
        depots = self.graph.get_ambulance_depots()
        start = depots[0] if depots else self.graph.get_primary_hospital()

        if start is None:
            return

        self.graph.log_event(
            f"🚨 EMERGENCY: {num_civilians} civilians trapped at {civilians}")

        self.router = EmergencyRouter(self.graph)
        self.router.solve(start, civilians)

    def _shift_dynamic_risk(self):
        """Apply small random risk shifts so travel weights evolve over time."""
        changed = 0
        for pos, node in self.graph.nodes.items():
            if random.random() > 0.15:
                continue

            # Risk drift is stronger around industrial areas and moderate elsewhere.
            delta = random.uniform(-0.08, 0.12)
            if node.location_type == 'Industrial':
                delta += 0.05
            elif node.location_type in ('Hospital', 'School'):
                delta -= 0.03

            new_risk = max(0.0, min(1.0, node.risk_index + delta))
            if abs(new_risk - node.risk_index) < 1e-6:
                continue

            node.risk_index = new_risk
            prev = node.crime_risk
            if new_risk >= 0.70:
                node.crime_risk = 'High'
            elif new_risk >= 0.35:
                node.crime_risk = 'Medium'
            else:
                node.crime_risk = 'Low'

            if node.crime_risk != prev:
                changed += 1

        if changed > 0:
            self.graph.log_event(
                f"Risk update: {changed} locations changed risk tier")

    # ─── Query ──────────────────────────────────────────────────────────

    def get_state(self):
        """Get the current simulation state."""
        return self.graph.get_state()
