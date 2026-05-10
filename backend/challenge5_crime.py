"""
Challenge 5: Crime Risk Prediction and Integration
====================================================

Pipeline:
  1. K-Means Clustering (Unsupervised Learning)
     - Groups neighborhoods by population density & industrial proximity
     - No pre-labeled data required
     
  2. Synthetic Crime Dataset Generation
     - Assigns crime incident rates based on node properties
     - Factors: population density, location type, industrial proximity
     
  3. Decision Tree Classification (Supervised Learning)
     - Trained on synthetic data to predict High/Medium/Low risk
     - Predictions fed back into the shared city graph

  4. Integration: risk levels become cost multipliers for pathfinding
     and ambulance placement

Algorithm Justifications:

  K-Means (Step 1):
    Unsupervised clustering is appropriate because we have no labeled data
    about neighborhood types.  K-Means partitions data into K clusters by
    minimizing within-cluster variance — simple, fast, and interpretable.
    Alternative: DBSCAN — density-based, doesn't require K, but K=3 is
    natural for our risk categories.

  Decision Tree (Step 3):
    Supervised classification is appropriate because we now have labeled
    training data (from our synthetic generator).  Decision trees are
    highly interpretable (important for city planners), handle mixed
    feature types well, and don't require feature scaling.
    Alternative: Random Forest — more accurate but less interpretable
    and harder to explain in a viva.

Why they're different:
  Step 1 is UNSUPERVISED — we discover patterns without labels.
  Step 3 is SUPERVISED — we train a model on labeled examples to predict
  categories for new data.
"""

import random
import math
import numpy as np
from collections import deque


class CrimeRiskPredictor:
    """Crime risk prediction using K-Means clustering + Decision Tree classification."""

    def __init__(self, city_graph, num_clusters=3, num_officers=10):
        self.graph = city_graph
        self.num_clusters = num_clusters
        self.num_officers = num_officers
        self.cluster_centers = None
        self.feature_matrix = None
        self.labels = None
        self.tree = None  # Decision tree model

    def solve(self):
        """Run the full crime prediction pipeline."""
        self.graph.log_event("═══ Challenge 5: Crime Risk Prediction ═══")

        # Step 1: Extract features
        features, positions = self._extract_features()
        self.graph.log_event(f"Extracted features for {len(positions)} locations")

        # Step 2: K-Means clustering (unsupervised)
        self.graph.log_event("Step 1: K-Means clustering (unsupervised learning)")
        clusters = self._kmeans_clustering(features, positions)

        # Step 3: Generate synthetic crime dataset
        self.graph.log_event("Step 2: Generating synthetic crime dataset")
        X_train, y_train = self._generate_synthetic_data(features, positions)

        # Step 4: Train Decision Tree (supervised)
        self.graph.log_event("Step 3: Training Decision Tree classifier (supervised learning)")
        self._train_decision_tree(X_train, y_train)

        # Step 5: Predict risk for all locations
        self.graph.log_event("Step 4: Predicting crime risk for all locations")
        self._predict_and_update(features, positions)

        # Step 6: Deploy police officers
        self._deploy_officers()

        # Report
        risk_counts = {'High': 0, 'Medium': 0, 'Low': 0}
        for node in self.graph.nodes.values():
            risk_counts[node.crime_risk] += 1
        self.graph.log_event(f"Risk distribution: {risk_counts}")
        self.graph.log_event("═══ Challenge 5 complete ═══")
        return True

    # ─── Feature Extraction ─────────────────────────────────────────────

    def _extract_features(self):
        """Extract feature vectors for each node."""
        features = []
        positions = []

        industrials = self.graph.get_locations_by_type('Industrial')

        for pos, node in self.graph.nodes.items():
            # Feature 1: Population density (normalized)
            pop = node.population_density / 200.0

            # Feature 2: Is industrial (binary)
            is_industrial = 1.0 if node.location_type == 'Industrial' else 0.0

            # Feature 3: Proximity to industrial zones (inverse distance)
            if industrials:
                min_dist = min(self.graph.manhattan_distance(pos, ind)
                               for ind in industrials)
                industrial_proximity = 1.0 / (1.0 + min_dist)
            else:
                industrial_proximity = 0.0

            # Feature 4: Is residential (binary)
            is_residential = 1.0 if node.location_type == 'Residential' else 0.0

            # Feature 5: Grid position (normalized)
            grid_x = pos[0] / max(1, self.graph.rows - 1)
            grid_y = pos[1] / max(1, self.graph.cols - 1)

            features.append([pop, is_industrial, industrial_proximity,
                             is_residential, grid_x, grid_y])
            positions.append(pos)

        return np.array(features), positions

    # ─── K-Means Clustering (Unsupervised) ──────────────────────────────

    def _kmeans_clustering(self, features, positions):
        """
        K-Means clustering implementation.
        Groups neighborhoods by their feature similarity.
        This is UNSUPERVISED learning — no labels needed.
        """
        n = len(features)
        k = self.num_clusters

        # Use only population density and industrial proximity for clustering
        cluster_features = features[:, [0, 2]]  # pop density, industrial proximity

        # Initialize centroids using K-Means++ initialization
        centroids = self._kmeans_plus_plus_init(cluster_features, k)

        # Iterate
        max_iter = 50
        for iteration in range(max_iter):
            # Assign each point to nearest centroid
            assignments = []
            for i in range(n):
                dists = [np.linalg.norm(cluster_features[i] - centroids[j])
                         for j in range(k)]
                assignments.append(np.argmin(dists))

            # Update centroids
            new_centroids = np.zeros_like(centroids)
            counts = np.zeros(k)
            for i in range(n):
                c = assignments[i]
                new_centroids[c] += cluster_features[i]
                counts[c] += 1

            for j in range(k):
                if counts[j] > 0:
                    new_centroids[j] /= counts[j]

            # Check convergence
            if np.allclose(centroids, new_centroids, atol=1e-6):
                self.graph.log_event(f"  K-Means converged after {iteration + 1} iterations")
                break

            centroids = new_centroids

        self.cluster_centers = centroids

        # Update graph nodes with cluster assignments
        for i, pos in enumerate(positions):
            self.graph.nodes[pos].cluster_id = int(assignments[i])

        # Report cluster sizes
        for j in range(k):
            size = sum(1 for a in assignments if a == j)
            self.graph.log_event(f"  Cluster {j}: {size} locations")

        return assignments

    def _kmeans_plus_plus_init(self, data, k):
        """K-Means++ initialization for better starting centroids."""
        n = len(data)
        # Choose first centroid randomly
        centroids = [data[random.randint(0, n - 1)].copy()]

        for _ in range(1, k):
            # Compute distances to nearest centroid
            distances = np.array([
                min(np.linalg.norm(data[i] - c) ** 2 for c in centroids)
                for i in range(n)
            ])
            # Probability proportional to distance squared
            probs = distances / (distances.sum() + 1e-10)
            idx = np.random.choice(n, p=probs)
            centroids.append(data[idx].copy())

        return np.array(centroids)

    # ─── Synthetic Crime Data Generation ────────────────────────────────

    def _generate_synthetic_data(self, features, positions):
        """
        Generate synthetic crime incident data based on node properties.
        
        Logic for crime likelihood:
          - Higher population density → higher crime
          - Industrial zones → higher crime (less surveillance)
          - Proximity to industrial → moderate increase
          - Residential areas → moderate crime
          - Hospitals/Schools → lower crime (more surveillance)
        """
        X_train = []
        y_train = []

        for i, pos in enumerate(positions):
            node = self.graph.nodes[pos]
            feat = features[i]

            # Crime score calculation
            score = 0.0

            # Population density factor (0-1 normalized)
            score += feat[0] * 0.4  # 40% weight

            # Industrial proximity factor
            score += feat[2] * 0.3  # 30% weight

            # Location type factor
            if node.location_type == 'Industrial':
                score += 0.2
            elif node.location_type == 'Residential':
                score += 0.1
            elif node.location_type in ('Hospital', 'School'):
                score -= 0.1

            # Add some noise for realism
            score += random.gauss(0, 0.05)
            score = max(0, min(1, score))

            # Assign risk category
            if score > 0.5:
                risk = 'High'
                label = 2
            elif score > 0.3:
                risk = 'Medium'
                label = 1
            else:
                risk = 'Low'
                label = 0

            X_train.append(list(feat))
            y_train.append(label)

        self.graph.log_event(
            f"  Generated {len(X_train)} training samples: "
            f"High={y_train.count(2)}, Medium={y_train.count(1)}, Low={y_train.count(0)}")

        return np.array(X_train), np.array(y_train)

    # ─── Decision Tree Classifier (Supervised) ──────────────────────────

    def _train_decision_tree(self, X, y):
        """
        Train a Decision Tree classifier.
        
        This is SUPERVISED learning — we use labeled training data.
        The tree learns decision boundaries in feature space.
        
        Implementation: ID3-style with information gain (entropy).
        """
        self.tree = self._build_tree(X, y, depth=0, max_depth=5)
        
        # Training accuracy
        correct = sum(1 for i in range(len(X))
                      if self._predict_one(self.tree, X[i]) == y[i])
        accuracy = correct / len(X)
        self.graph.log_event(f"  Decision Tree training accuracy: {accuracy:.1%}")

    def _build_tree(self, X, y, depth, max_depth):
        """Recursively build the decision tree using information gain."""
        # Base cases
        if len(set(y)) == 1:
            return {'type': 'leaf', 'class': int(y[0])}
        if depth >= max_depth or len(y) < 5:
            return {'type': 'leaf', 'class': int(np.bincount(y).argmax())}

        # Find best split
        best_feature = None
        best_threshold = None
        best_gain = -1
        parent_entropy = self._entropy(y)

        for feat_idx in range(X.shape[1]):
            thresholds = np.unique(X[:, feat_idx])
            for t in thresholds:
                left_mask = X[:, feat_idx] <= t
                right_mask = ~left_mask
                if left_mask.sum() == 0 or right_mask.sum() == 0:
                    continue

                gain = parent_entropy - (
                    left_mask.sum() / len(y) * self._entropy(y[left_mask]) +
                    right_mask.sum() / len(y) * self._entropy(y[right_mask])
                )

                if gain > best_gain:
                    best_gain = gain
                    best_feature = feat_idx
                    best_threshold = t

        if best_feature is None:
            return {'type': 'leaf', 'class': int(np.bincount(y).argmax())}

        # Split
        left_mask = X[:, best_feature] <= best_threshold
        right_mask = ~left_mask

        return {
            'type': 'split',
            'feature': best_feature,
            'threshold': float(best_threshold),
            'left': self._build_tree(X[left_mask], y[left_mask], depth + 1, max_depth),
            'right': self._build_tree(X[right_mask], y[right_mask], depth + 1, max_depth),
        }

    def _entropy(self, y):
        """Calculate entropy of label distribution."""
        if len(y) == 0:
            return 0
        counts = np.bincount(y, minlength=3)
        probs = counts / len(y)
        probs = probs[probs > 0]
        return -np.sum(probs * np.log2(probs))

    def _predict_one(self, tree, x):
        """Predict class for a single sample using the trained tree."""
        if tree['type'] == 'leaf':
            return tree['class']
        if x[tree['feature']] <= tree['threshold']:
            return self._predict_one(tree['left'], x)
        else:
            return self._predict_one(tree['right'], x)

    # ─── Prediction & Graph Integration ─────────────────────────────────

    def _predict_and_update(self, features, positions):
        """
        Predict crime risk for all locations and update the shared graph.
        
        Integration: risk levels act as cost multipliers:
          - High risk:   1.5× travel cost
          - Medium risk: 1.2× travel cost
          - Low risk:    1.0× travel cost
        """
        risk_map = {0: 'Low', 1: 'Medium', 2: 'High'}

        for i, pos in enumerate(positions):
            prediction = self._predict_one(self.tree, features[i])
            risk_label = risk_map[prediction]

            node = self.graph.nodes[pos]
            node.crime_risk = risk_label

            # Update risk index (used for visualization)
            if risk_label == 'High':
                node.risk_index = 0.8 + random.uniform(0, 0.2)
            elif risk_label == 'Medium':
                node.risk_index = 0.4 + random.uniform(0, 0.2)
            else:
                node.risk_index = random.uniform(0, 0.2)

        self.graph.log_event("✓ Risk predictions integrated into city graph")
        self.graph.log_event("  Cost multipliers active: High=1.5×, Medium=1.2×, Low=1.0×")

    # ─── Police Deployment ──────────────────────────────────────────────

    def _deploy_officers(self):
        """Deploy 10 police officers to highest-risk areas."""
        # Clear previous deployments
        for node in self.graph.nodes.values():
            node.has_police = False
        self.graph.police_positions = []

        risk_scores = []
        for pos, node in self.graph.nodes.items():
            risk_scores.append((node.risk_index, pos))

        risk_scores.sort(reverse=True)
        deployments = risk_scores[:self.num_officers]

        self.graph.log_event(f"Police deployment ({self.num_officers} officers):")
        for score, pos in deployments:
            self.graph.nodes[pos].has_police = True
            self.graph.police_positions.append(pos)
            self.graph.log_event(f"  Officer → {pos} (risk: {score:.2f})")
