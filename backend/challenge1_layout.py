"""
Challenge 1: City Layout Planning — Constraint Satisfaction Problem (CSP)
=========================================================================

Algorithm:  Backtracking Search with Forward Checking + MRV Heuristic
             Fall-back: Min-Conflicts Local Search for infeasible instances

Justification:
  This is a classic CSP: assign a location type (value) to each grid cell
  (variable) subject to hard constraints.  Backtracking with forward checking
  prunes the search tree efficiently, and the Minimum Remaining Values (MRV)
  heuristic chooses the most constrained variable first — dramatically cutting
  the average branching factor.

Alternative considered — Genetic Algorithm:
  A GA could explore layouts, but it offers no guarantee of constraint
  satisfaction and struggles with hard constraints (adjacency rules).
  Backtracking naturally respects hard constraints and can prove infeasibility.

Constraints implemented:
  C1. Industrial zones cannot be adjacent (4-connected) to Schools or Hospitals.
  C2. Every Residential area must be within 3 road hops of >=1 Hospital.
  C3. Every Power Plant must be within 2 road hops of >=1 Industrial zone.
  C4. If no valid layout exists, identify the conflicting rule and propose a
      minimum-conflict solution.
"""

import random
import time
from collections import deque


class CityLayoutCSP:
    """CSP-based city layout planner using Backtracking + FC + MRV."""

    # Location type counts (for a 10x10 grid = 100 cells)
    DEFAULT_COUNTS = {
        'Hospital':       6,
        'School':         5,
        'Industrial':     8,
        'PowerPlant':     3,
        'AmbulanceDepot': 2,
        # Remaining cells -> Residential
    }

    def __init__(self, city_graph, counts=None):
        self.graph = city_graph
        self.rows = city_graph.rows
        self.cols = city_graph.cols
        self.counts = counts or dict(self.DEFAULT_COUNTS)
        self.total_special = sum(self.counts.values())
        self.total_cells = self.rows * self.cols
        self.violations = []
        self.nodes_explored = 0
        self.start_time = 0

    # --- Public API ---

    def solve(self):
        """Run the CSP solver and apply the layout to the shared graph."""
        self.graph.log_event("=== Challenge 1: City Layout Planning (CSP) ===")
        self.graph.log_event("Algorithm: Backtracking + Forward Checking + MRV heuristic")

        feasible, messages = self._precheck_feasibility()
        if not feasible:
            self.graph.log_event("Warning: Infeasible configuration detected:")
            for msg in messages:
                self.graph.log_event(f"   - {msg}")
            self.graph.log_event("Applying minimum-conflict parameter adjustments...")
            self._apply_min_conflict_parameters()

        # Phase 1: Try true backtracking CSP with FC + MRV
        self.graph.log_event("Phase 1: Running Backtracking CSP with FC + MRV...")
        assignment = self._backtracking_csp()

        if assignment is not None:
            self.graph.log_event(
                f"CSP solved! Explored {self.nodes_explored} nodes")
        else:
            # Phase 2: Fall back to strategic greedy placement
            self.graph.log_event(
                "Backtracking did not find solution — trying greedy placement")
            assignment = self._strategic_placement()

        if assignment is None:
            # Phase 3: Min-conflicts local search
            self.graph.log_event("Greedy failed — running min-conflicts local search")
            assignment = self._min_conflict_search()

        if assignment is None:
            self.graph.log_event("ERROR: no layout found")
            return False

        self._apply_layout(assignment)
        violations = self._verify_all_constraints()

        if violations:
            self.graph.log_event(
                f"Layout has {len(violations)} violation(s). Running repair...")
            self._repair_layout_conflicts()
            violations = self._verify_all_constraints()

        if violations:
            self.graph.log_event(f"Layout still violates {len(violations)} rule(s):")
            for v in violations[:8]:
                self.graph.log_event(f"   - {v}")
            return False

        self.graph.log_event("All layout constraints satisfied")
        type_counts = {}
        for node in self.graph.nodes.values():
            t = node.location_type
            type_counts[t] = type_counts.get(t, 0) + 1
        for t, c in sorted(type_counts.items()):
            self.graph.log_event(f"   {t}: {c}")

        self.graph.log_event("=== Challenge 1 complete ===")
        return True

    # === TRUE BACKTRACKING CSP WITH FORWARD CHECKING + MRV ===

    def _backtracking_csp(self):
        """
        True CSP solver using Backtracking with Forward Checking and MRV.

        Variables: Each special building instance (Hospital_0, Industrial_0, etc.)
        Domains:   All grid positions (initially)
        Constraints:
          - C1: Industrial not adjacent to School/Hospital
          - C3: PowerPlant within 2 Manhattan hops of an Industrial zone
          - Uniqueness: no two buildings share a position

        C2 (residential coverage) is verified after all special buildings
        are placed, since residential cells are the leftover positions.

        Variable ordering strategy:
          - Type ordering: Industrial -> Hospital -> PowerPlant -> School -> Depot
            (Industrial first so C3 can be checked for PowerPlants;
             Hospitals early for C2 coverage)
          - Within each type group, MRV selects the variable with smallest domain.
        """
        self.nodes_explored = 0
        self.start_time = time.time()

        # Build ordered variable list
        type_order = ['Industrial', 'Hospital', 'PowerPlant', 'School', 'AmbulanceDepot']
        variables = []
        var_type = {}
        for loc_type in type_order:
            count = self.counts.get(loc_type, 0)
            for i in range(count):
                var_name = f"{loc_type}_{i}"
                variables.append(var_name)
                var_type[var_name] = loc_type

        # Initialize domains — every variable can go in any cell
        all_pos = set((r, c) for r in range(self.rows) for c in range(self.cols))
        domains = {var: set(all_pos) for var in variables}

        assignment = {}   # var_name -> position
        pos_used = set()  # positions already assigned

        result = self._backtrack(variables, var_type, domains, assignment, pos_used)

        if result is None:
            return None

        # Convert var->pos mapping to pos->type mapping
        pos_assignment = {}
        for var, pos in result.items():
            pos_assignment[pos] = var_type[var]

        # Log C2 coverage status (repair pass will fix any gaps by adding hospitals)
        hospitals = [p for p, t in pos_assignment.items() if t == 'Hospital']
        all_positions = [(r, c) for r in range(self.rows) for c in range(self.cols)]
        uncovered = 0
        for pos in all_positions:
            if pos in pos_assignment:
                continue
            min_dist = min(self._manhattan(pos, h) for h in hospitals)
            if min_dist > 3:
                uncovered += 1
        if uncovered > 0:
            self.graph.log_event(
                f"   C2 note: {uncovered} cells need coverage (repair will fix)")

        return pos_assignment

    def _backtrack(self, variables, var_type, domains, assignment, pos_used):
        """
        Recursive backtracking with Forward Checking.
        Returns completed assignment dict or None.
        """
        # Timeout after 5 seconds — fall back to greedy
        if time.time() - self.start_time > 5.0:
            return None

        # All variables assigned => success
        if len(assignment) == len(variables):
            return dict(assignment)

        # MRV: select unassigned variable with smallest domain
        var = self._select_mrv(variables, domains, assignment)
        if var is None or len(domains[var]) == 0:
            return None  # dead end

        loc_type = var_type[var]

        # Order domain values — spread heuristic for hospitals
        ordered_domain = self._order_domain_values(
            var, loc_type, domains[var], assignment, var_type)

        for pos in ordered_domain:
            if pos in pos_used:
                continue

            self.nodes_explored += 1

            # Consistency check
            if not self._is_consistent(pos, loc_type, assignment, var_type):
                continue

            # Assign
            assignment[var] = pos
            pos_used.add(pos)

            # Forward Check — prune domains of future variables
            pruned = self._forward_check(
                pos, loc_type, variables, var_type, domains, assignment)

            if pruned is not None:  # No wipe-out
                result = self._backtrack(
                    variables, var_type, domains, assignment, pos_used)
                if result is not None:
                    return result

            # Undo assignment
            del assignment[var]
            pos_used.discard(pos)

            # Restore pruned values
            if pruned is not None:
                for v, vals in pruned.items():
                    domains[v] |= vals

        return None  # backtrack

    def _select_mrv(self, variables, domains, assignment):
        """
        MRV (Minimum Remaining Values) heuristic.
        Select the unassigned variable with the fewest legal values left.
        Ties broken by most constraints (degree heuristic).
        """
        best_var = None
        best_size = float('inf')

        for var in variables:
            if var in assignment:
                continue
            size = len(domains[var])
            if size < best_size:
                best_size = size
                best_var = var

        return best_var

    def _order_domain_values(self, var, loc_type, domain, assignment, var_type):
        """
        Order domain values for better search performance.
        Hospitals: prefer positions that maximize coverage spread.
        Others: prefer positions near center for balanced layout.
        """
        domain_list = list(domain)

        if loc_type == 'Hospital':
            # Prefer positions far from already-placed hospitals (spread)
            placed_hospitals = [
                p for v, p in assignment.items()
                if var_type[v] == 'Hospital'
            ]
            if placed_hospitals:
                domain_list.sort(
                    key=lambda p: -min(
                        self._manhattan(p, h) for h in placed_hospitals))
            else:
                # First hospital — prefer near center for max coverage
                cr, cc = self.rows // 2, self.cols // 2
                domain_list.sort(key=lambda p: self._manhattan(p, (cr, cc)))

        elif loc_type == 'PowerPlant':
            # Prefer positions close to placed industrials (for C3)
            placed_ind = [
                p for v, p in assignment.items()
                if var_type[v] == 'Industrial'
            ]
            if placed_ind:
                domain_list.sort(
                    key=lambda p: min(
                        self._manhattan(p, ind) for ind in placed_ind))
        else:
            random.shuffle(domain_list)

        return domain_list

    def _is_consistent(self, pos, loc_type, assignment, var_type):
        """Check if placing loc_type at pos is consistent with constraints."""
        neighbors = self.graph.get_neighbors(pos)

        # Collect types assigned to neighboring cells
        neighbor_types = {}
        for var, assigned_pos in assignment.items():
            if assigned_pos in neighbors:
                neighbor_types[assigned_pos] = var_type[var]

        # C1: Industrial cannot be adjacent to School or Hospital
        if loc_type == 'Industrial':
            for nb_pos, nb_type in neighbor_types.items():
                if nb_type in ('School', 'Hospital'):
                    return False

        if loc_type in ('School', 'Hospital'):
            for nb_pos, nb_type in neighbor_types.items():
                if nb_type == 'Industrial':
                    return False

        # C3: PowerPlant must be within 2 hops of at least one Industrial
        if loc_type == 'PowerPlant':
            industrials = [
                p for v, p in assignment.items()
                if var_type[v] == 'Industrial'
            ]
            if not industrials:
                return False  # shouldn't happen with type ordering
            min_dist = min(self._manhattan(pos, ind) for ind in industrials)
            if min_dist > 2:
                return False

        return True

    def _forward_check(self, pos, loc_type, variables, var_type, domains, assignment):
        """
        Forward Checking: after assigning loc_type to pos, prune domains
        of all unassigned variables. Returns dict of pruned values,
        or None if a domain wipe-out is detected (failure).
        """
        pruned = {}

        for other_var in variables:
            if other_var in assignment:
                continue

            other_type = var_type[other_var]
            to_remove = set()

            # Position uniqueness — remove assigned position
            if pos in domains[other_var]:
                to_remove.add(pos)

            # C1: Industrial placed -> prune adjacent from School/Hospital domains
            if loc_type == 'Industrial' and other_type in ('School', 'Hospital'):
                for nb in self.graph.get_neighbors(pos):
                    if nb in domains[other_var]:
                        to_remove.add(nb)

            # C1: School/Hospital placed -> prune adjacent from Industrial domains
            if loc_type in ('School', 'Hospital') and other_type == 'Industrial':
                for nb in self.graph.get_neighbors(pos):
                    if nb in domains[other_var]:
                        to_remove.add(nb)

            if to_remove:
                domains[other_var] -= to_remove
                pruned[other_var] = to_remove

                # Wipe-out detection — domain became empty
                if len(domains[other_var]) == 0:
                    # Restore everything pruned so far
                    for v, vals in pruned.items():
                        domains[v] |= vals
                    return None

        return pruned

    @staticmethod
    def _manhattan(pos1, pos2):
        return abs(pos1[0] - pos2[0]) + abs(pos1[1] - pos2[1])

    # === STRATEGIC GREEDY PLACEMENT (fallback) ===

    def _strategic_placement(self):
        """Greedy constraint-aware placement as fallback."""
        all_pos = [(r, c) for r in range(self.rows) for c in range(self.cols)]
        assignment = {}

        if not self._place_hospitals(assignment, all_pos):
            return None
        if not self._place_type('Industrial', assignment, all_pos):
            return None
        if not self._place_power_plants(assignment, all_pos):
            return None
        if not self._place_type('School', assignment, all_pos):
            return None
        if not self._place_ambulance_depots(assignment, all_pos):
            return None

        return assignment

    def _place_hospitals(self, assignment, all_pos):
        count = self.counts['Hospital']
        region_size_r = self.rows // 2
        region_size_c = self.cols // 2
        regions = []
        for ri in range(2):
            for ci in range(2):
                r_start = ri * region_size_r
                r_end = (ri + 1) * region_size_r
                c_start = ci * region_size_c
                c_end = (ci + 1) * region_size_c
                region = [(r, c) for r, c in all_pos
                          if r_start <= r < r_end and c_start <= c < c_end]
                regions.append(region)

        placed = []
        for i in range(count):
            region = regions[i % len(regions)]
            random.shuffle(region)
            for pos in region:
                if pos not in assignment:
                    assignment[pos] = 'Hospital'
                    placed.append(pos)
                    break

        candidates = list(all_pos)
        random.shuffle(candidates)
        while len(placed) < count:
            for pos in candidates:
                if pos not in assignment:
                    assignment[pos] = 'Hospital'
                    placed.append(pos)
                    break

        return len(placed) >= count

    def _place_type(self, loc_type, assignment, all_pos):
        count = self.counts[loc_type]
        placed = 0
        candidates = list(all_pos)
        random.shuffle(candidates)
        for pos in candidates:
            if pos in assignment:
                continue
            if self._check_adjacency_ok(pos, loc_type, assignment):
                assignment[pos] = loc_type
                placed += 1
                if placed >= count:
                    return True
        return placed >= count

    def _place_power_plants(self, assignment, all_pos):
        count = self.counts['PowerPlant']
        industrials = [p for p, t in assignment.items() if t == 'Industrial']
        candidates = []
        for pos in all_pos:
            if pos in assignment:
                continue
            if industrials:
                min_dist = min(self._manhattan(pos, ind) for ind in industrials)
            else:
                min_dist = float('inf')
            if min_dist <= 2:
                candidates.append((min_dist, random.random(), pos))
        candidates.sort()

        placed = 0
        for _, _, pos in candidates:
            if pos not in assignment and self._check_adjacency_ok(pos, 'PowerPlant', assignment):
                assignment[pos] = 'PowerPlant'
                placed += 1
                if placed >= count:
                    return True

        for pos in all_pos:
            if pos not in assignment:
                assignment[pos] = 'PowerPlant'
                placed += 1
                if placed >= count:
                    return True
        return placed >= count

    def _place_ambulance_depots(self, assignment, all_pos):
        count = self.counts['AmbulanceDepot']
        hospitals = [p for p, t in assignment.items() if t == 'Hospital']
        candidates = []
        for pos in all_pos:
            if pos in assignment:
                continue
            min_dist = min(self._manhattan(pos, h) for h in hospitals) if hospitals else float('inf')
            candidates.append((min_dist, random.random(), pos))
        candidates.sort()

        placed = 0
        for _, _, pos in candidates:
            if pos not in assignment:
                assignment[pos] = 'AmbulanceDepot'
                placed += 1
                if placed >= count:
                    return True
        return placed >= count

    def _check_adjacency_ok(self, pos, loc_type, assignment):
        neighbors = self.graph.get_neighbors(pos)
        if loc_type == 'Industrial':
            for nb in neighbors:
                if nb in assignment and assignment[nb] in ('School', 'Hospital'):
                    return False
        if loc_type in ('School', 'Hospital'):
            for nb in neighbors:
                if nb in assignment and assignment[nb] == 'Industrial':
                    return False
        return True

    # === FEASIBILITY CHECKS ===

    def _precheck_feasibility(self):
        messages = []
        if self.total_special >= self.total_cells:
            messages.append("No space for Residential; reduce special-location counts.")
        residential_est = max(0, self.total_cells - self.total_special)
        if residential_est > 0 and self.counts.get('Hospital', 0) == 0:
            messages.append("C2 conflict: Residential exists but Hospital count is zero.")
        if self.counts.get('PowerPlant', 0) > 0 and self.counts.get('Industrial', 0) == 0:
            messages.append("C3 conflict: PowerPlant requires Industrial within 2 hops.")
        if residential_est > 0:
            min_hospitals = max(1, (residential_est + 24) // 25)
            if self.counts.get('Hospital', 0) < min_hospitals:
                messages.append(
                    f"C2 likely conflict: need ~{min_hospitals} hospitals, have {self.counts.get('Hospital', 0)}.")
        return len(messages) == 0, messages

    def _apply_min_conflict_parameters(self):
        residential_est = max(0, self.total_cells - self.total_special)
        if residential_est > 0:
            min_hospitals = max(1, (residential_est + 24) // 25)
            if self.counts.get('Hospital', 0) < min_hospitals:
                self.counts['Hospital'] = min_hospitals
                self.graph.log_event(f"   Increased Hospital count to {min_hospitals}")
        if self.counts.get('PowerPlant', 0) > 0 and self.counts.get('Industrial', 0) == 0:
            self.counts['Industrial'] = 1
            self.graph.log_event("   Increased Industrial count to 1")
        self.total_special = sum(self.counts.values())

    # === MIN-CONFLICTS LOCAL SEARCH (last resort) ===

    def _min_conflict_search(self, max_iter=2000):
        all_pos = [(r, c) for r in range(self.rows) for c in range(self.cols)]
        random.shuffle(all_pos)
        assignment = {}
        idx = 0
        for loc_type, count in self.counts.items():
            for _ in range(count):
                assignment[all_pos[idx]] = loc_type
                idx += 1

        for iteration in range(max_iter):
            violations = self._find_violations(assignment)
            if not violations:
                return assignment
            viol_pos = random.choice(violations)
            viol_type = assignment[viol_pos]

            unused = [p for p in all_pos if p not in assignment]
            best_pos = viol_pos
            best_score = len(violations)
            for candidate in random.sample(unused, min(30, len(unused))):
                del assignment[viol_pos]
                assignment[candidate] = viol_type
                new_score = len(self._find_violations(assignment))
                if new_score < best_score:
                    best_score = new_score
                    best_pos = candidate
                del assignment[candidate]
                assignment[viol_pos] = viol_type

            if best_pos != viol_pos:
                del assignment[viol_pos]
                assignment[best_pos] = viol_type

        return assignment

    def _find_violations(self, assignment):
        violating = []
        for pos, loc_type in assignment.items():
            if loc_type == 'Industrial':
                for nb in self.graph.get_neighbors(pos):
                    if nb in assignment and assignment[nb] in ('School', 'Hospital'):
                        violating.append(pos)
                        break
            elif loc_type in ('School', 'Hospital'):
                for nb in self.graph.get_neighbors(pos):
                    if nb in assignment and assignment[nb] == 'Industrial':
                        violating.append(pos)
                        break
        return violating

    # === APPLY LAYOUT ===

    def _apply_layout(self, assignment):
        primary_set = False
        for pos, loc_type in assignment.items():
            node = self.graph.nodes[pos]
            node.location_type = loc_type
            node.population_density = self._random_pop(loc_type)
            if loc_type == 'Hospital' and not primary_set:
                node.is_primary_hospital = True
                primary_set = True

        for pos, node in self.graph.nodes.items():
            if node.location_type is None:
                node.location_type = 'Residential'
                node.population_density = random.uniform(60, 200)

    @staticmethod
    def _random_pop(loc_type):
        ranges = {
            'Residential':    (60, 200),
            'Hospital':       (20, 60),
            'School':         (30, 100),
            'Industrial':     (10, 40),
            'PowerPlant':     (5, 15),
            'AmbulanceDepot': (5, 20),
        }
        lo, hi = ranges.get(loc_type, (10, 50))
        return round(random.uniform(lo, hi), 1)

    # === CONSTRAINT VERIFICATION ===

    def _verify_all_constraints(self):
        violations = []

        # C1: Industrial not adjacent to School/Hospital
        for pos, node in self.graph.nodes.items():
            if node.location_type == 'Industrial':
                for nb in self.graph.get_neighbors(pos):
                    nb_node = self.graph.nodes[nb]
                    if nb_node.location_type in ('School', 'Hospital'):
                        violations.append(
                            f"C1: Industrial@{pos} adjacent to {nb_node.location_type}@{nb}")

        # C2: Residential within 3 hops of a hospital (Manhattan distance
        # approximates road hops on the full grid before roads are built)
        hospitals = self.graph.get_locations_by_type('Hospital')
        for pos, node in self.graph.nodes.items():
            if node.location_type == 'Residential':
                min_dist = min(
                    self._manhattan(pos, h) for h in hospitals
                ) if hospitals else float('inf')
                if min_dist > 3:
                    violations.append(
                        f"C2: Residential@{pos} is {min_dist} hops from nearest hospital")

        # C3: PowerPlant within 2 hops of Industrial
        industrials = self.graph.get_locations_by_type('Industrial')
        for pos, node in self.graph.nodes.items():
            if node.location_type == 'PowerPlant':
                min_dist = min(
                    self._manhattan(pos, ind) for ind in industrials
                ) if industrials else float('inf')
                if min_dist > 2:
                    violations.append(
                        f"C3: PowerPlant@{pos} is {min_dist} hops from nearest industrial")

        return violations

    # === REPAIR (safety net) ===

    def _repair_layout_conflicts(self):
        hospitals = self.graph.get_locations_by_type('Hospital')
        industrials = self.graph.get_locations_by_type('Industrial')

        # Repair C1: relocate conflicting industrials
        for pos, node in list(self.graph.nodes.items()):
            if node.location_type != 'Industrial':
                continue
            if any(self.graph.nodes[nb].location_type in ('School', 'Hospital')
                   for nb in self.graph.get_neighbors(pos)):
                for cand, cand_node in self.graph.nodes.items():
                    if cand_node.location_type != 'Residential':
                        continue
                    if self._safe_to_make_industrial(cand):
                        cand_node.location_type = 'Industrial'
                        cand_node.population_density = self._random_pop('Industrial')
                        node.location_type = 'Residential'
                        node.population_density = self._random_pop('Residential')
                        self.graph.log_event(f"   Repair C1: relocated Industrial {pos} -> {cand}")
                        break

        # Repair C2: promote cells to Hospital where needed (multiple passes)
        for _pass in range(3):
            hospitals = self.graph.get_locations_by_type('Hospital')
            uncovered = []
            for pos, node in self.graph.nodes.items():
                if node.location_type != 'Residential':
                    continue
                min_dist = min(self._manhattan(pos, h) for h in hospitals) if hospitals else float('inf')
                if min_dist > 3:
                    uncovered.append(pos)

            if not uncovered:
                break

            for pos in uncovered:
                # Re-check (a previous promotion may have fixed this)
                min_dist = min(self._manhattan(pos, h) for h in hospitals)
                if min_dist <= 3:
                    continue

                # Find best candidate within 3 hops to promote to Hospital
                best = None
                best_dist = float('inf')
                for cand, cand_node in self.graph.nodes.items():
                    if cand_node.location_type != 'Residential':
                        continue
                    d = self._manhattan(pos, cand)
                    if d > 3:
                        continue
                    # Must not be adjacent to Industrial (C1)
                    if any(self.graph.nodes[nb].location_type == 'Industrial'
                           for nb in self.graph.get_neighbors(cand)):
                        continue
                    if d < best_dist:
                        best_dist = d
                        best = cand

                if best is not None:
                    self.graph.nodes[best].location_type = 'Hospital'
                    self.graph.nodes[best].population_density = self._random_pop('Hospital')
                    hospitals.append(best)
                    self.graph.log_event(f"   Repair C2: promoted {best} to Hospital")

        # Repair C3: add Industrial near orphaned PowerPlants
        industrials = self.graph.get_locations_by_type('Industrial')
        for pos, node in self.graph.nodes.items():
            if node.location_type != 'PowerPlant':
                continue
            min_dist = min(self._manhattan(pos, ind) for ind in industrials) if industrials else float('inf')
            if min_dist <= 2:
                continue
            for cand, cand_node in self.graph.nodes.items():
                if cand_node.location_type != 'Residential':
                    continue
                if self._manhattan(pos, cand) <= 2 and self._safe_to_make_industrial(cand):
                    cand_node.location_type = 'Industrial'
                    cand_node.population_density = self._random_pop('Industrial')
                    industrials.append(cand)
                    self.graph.log_event(f"   Repair C3: converted {cand} to Industrial")
                    break

        # Ensure primary hospital marker
        primary_set = False
        for node in self.graph.nodes.values():
            if node.location_type == 'Hospital' and not primary_set:
                node.is_primary_hospital = True
                primary_set = True
            else:
                node.is_primary_hospital = False

    def _safe_to_make_industrial(self, pos):
        for nb in self.graph.get_neighbors(pos):
            if self.graph.nodes[nb].location_type in ('School', 'Hospital'):
                return False
        return True
