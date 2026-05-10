"""
Challenge 3: Ambulance Placement — Genetic Algorithm
=====================================================

Algorithm:  Genetic Algorithm (GA) with Tournament Selection

Justification:
  The problem asks to place K=3 ambulances to minimize the worst-case response
  time (minimax objective).  The search space is C(N, 3) — for a 10×10 grid
  that is C(100,3) = 161,700 combinations.  Exhaustive search is feasible for
  small grids but the GA scales gracefully to larger grids and incorporates
  dynamic cost functions (crime risk, blocked roads) naturally through its
  fitness evaluation.

Alternative considered — Exhaustive / Brute Force:
  Works for small grids but doesn't scale.  GA provides near-optimal solutions
  in polynomial time and can be re-run efficiently when the graph changes.

GA parameters:
  - Population size: 60
  - Generations:     100
  - Tournament size: 4
  - Crossover:       Uniform
  - Mutation rate:   0.15  (randomly move one ambulance)
  - Elitism:         top 2 carried over
"""

import random
import heapq


class AmbulancePlacementGA:
    """Genetic Algorithm for optimal ambulance placement (minimax objective)."""

    def __init__(self, city_graph, num_ambulances=3):
        self.graph = city_graph
        self.num_ambulances = num_ambulances

        # GA hyperparameters
        self.pop_size = 60
        self.generations = 100
        self.tournament_size = 4
        self.mutation_rate = 0.15
        self.elitism = 2

    def solve(self):
        """Run the GA and apply the best placement to the shared graph."""
        self.graph.log_event("═══ Challenge 3: Ambulance Placement (GA) ═══")
        self.graph.log_event(
            f"Algorithm: Genetic Algorithm — {self.num_ambulances} ambulances, "
            f"pop={self.pop_size}, gen={self.generations}")

        # Get valid placement positions (must have passable roads)
        valid_positions = self._get_valid_positions()
        if len(valid_positions) < self.num_ambulances:
            self.graph.log_event("✗ ERROR: not enough valid positions for ambulances")
            return False

        # Pre-compute weighted shortest distances from every position (Dijkstra)
        self.graph.log_event("Pre-computing weighted shortest-path costs...")
        self.distance_cache = self._precompute_distances(valid_positions)

        # Get residential positions (the citizens we need to cover)
        self.residential = [
            pos for pos, node in self.graph.nodes.items()
            if node.location_type == 'Residential'
        ]

        # Run GA
        best_solution, best_fitness = self._run_ga(valid_positions)

        # Apply solution
        self.graph.ambulance_positions = list(best_solution)
        worst_dist = -best_fitness
        avg_dist = self._average_response_time(best_solution)

        self.graph.log_event(f"✓ Best placement: {list(best_solution)}")
        self.graph.log_event(f"  Worst-case response cost: {worst_dist:.2f}")
        self.graph.log_event(f"  Average response cost:    {avg_dist:.2f}")
        self.graph.log_event("═══ Challenge 3 complete ═══")
        return True

    # ─── Valid Positions ────────────────────────────────────────────────

    def _get_valid_positions(self):
        """Get positions where ambulances can be placed."""
        valid = []
        for pos, node in self.graph.nodes.items():
            if node.accessible and len(self.graph.get_passable_neighbors(pos)) > 0:
                valid.append(pos)
        return valid

    # ─── Distance Precomputation ────────────────────────────────────────

    def _precompute_distances(self, valid_positions):
        """Dijkstra from each valid position to compute weighted shortest costs."""
        cache = {}
        for start in valid_positions:
            cache[start] = self._dijkstra_all_costs(start)
        return cache

    def _dijkstra_all_costs(self, start):
        """Dijkstra from start, return dict of weighted path costs to reachable nodes."""
        distances = {start: 0.0}
        pq = [(0.0, start)]

        while pq:
            curr_cost, pos = heapq.heappop(pq)
            if curr_cost > distances.get(pos, float('inf')):
                continue

            for nb in self.graph.get_passable_neighbors(pos):
                edge_cost = self.graph.get_road_cost(pos, nb)
                if edge_cost == float('inf'):
                    continue
                new_cost = curr_cost + edge_cost
                if new_cost < distances.get(nb, float('inf')):
                    distances[nb] = new_cost
                    heapq.heappush(pq, (new_cost, nb))

        return distances

    def _get_distance(self, amb_pos, res_pos):
        """Get precomputed weighted cost (or large penalty if unreachable)."""
        if amb_pos in self.distance_cache:
            return self.distance_cache[amb_pos].get(res_pos, 999.0)
        return 999.0

    # ─── Genetic Algorithm ──────────────────────────────────────────────

    def _run_ga(self, valid_positions):
        """Run the full GA loop."""
        # Initialize population
        population = []
        for _ in range(self.pop_size):
            individual = tuple(random.sample(valid_positions, self.num_ambulances))
            population.append(individual)

        best_ever = None
        best_fitness_ever = float('-inf')

        for gen in range(self.generations):
            # Evaluate fitness
            fitness_scores = [(ind, self._fitness(ind)) for ind in population]
            fitness_scores.sort(key=lambda x: x[1], reverse=True)

            # Track best
            if fitness_scores[0][1] > best_fitness_ever:
                best_fitness_ever = fitness_scores[0][1]
                best_ever = fitness_scores[0][0]

            if gen % 25 == 0:
                self.graph.log_event(
                    f"  GA gen {gen}: best fitness = {best_fitness_ever:.2f} "
                    f"(worst-case cost = {-best_fitness_ever:.2f})")

            # Create next generation
            new_pop = []

            # Elitism
            for i in range(self.elitism):
                new_pop.append(fitness_scores[i][0])

            # Fill rest via selection + crossover + mutation
            while len(new_pop) < self.pop_size:
                parent1 = self._tournament_select(fitness_scores)
                parent2 = self._tournament_select(fitness_scores)
                child = self._crossover(parent1, parent2, valid_positions)
                child = self._mutate(child, valid_positions)
                new_pop.append(child)

            population = new_pop

        return best_ever, best_fitness_ever

    def _fitness(self, individual):
        """
        Fitness = negative of worst-case response time.
        We minimize the maximum distance from any residential node
        to its nearest ambulance.
        """
        max_dist = 0
        for res_pos in self.residential:
            min_amb_dist = min(
                self._get_distance(amb, res_pos) for amb in individual
            )
            max_dist = max(max_dist, min_amb_dist)

        return -max_dist  # Negative because GA maximizes fitness

    def _average_response_time(self, individual):
        """Calculate the average response time across all residential nodes."""
        if not self.residential:
            return 0
        total = 0
        for res_pos in self.residential:
            min_dist = min(
                self._get_distance(amb, res_pos) for amb in individual
            )
            total += min_dist
        return total / len(self.residential)

    def _tournament_select(self, fitness_scores):
        """Tournament selection: pick best from random subset."""
        tournament = random.sample(fitness_scores, min(self.tournament_size, len(fitness_scores)))
        return max(tournament, key=lambda x: x[1])[0]

    def _crossover(self, parent1, parent2, valid_positions):
        """Uniform crossover: each gene from either parent."""
        child = []
        used = set()

        for i in range(self.num_ambulances):
            if random.random() < 0.5:
                gene = parent1[i]
            else:
                gene = parent2[i]
            # Avoid duplicates
            if gene in used:
                available = [p for p in valid_positions if p not in used]
                gene = random.choice(available)
            child.append(gene)
            used.add(gene)

        return tuple(child)

    def _mutate(self, individual, valid_positions):
        """Mutation: randomly move one ambulance to a new position."""
        if random.random() > self.mutation_rate:
            return individual

        mutated = list(individual)
        idx = random.randint(0, len(mutated) - 1)
        used = set(mutated)
        available = [p for p in valid_positions if p not in used]

        if available:
            mutated[idx] = random.choice(available)

        return tuple(mutated)
