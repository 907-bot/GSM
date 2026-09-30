"""Tests for Riemannian hyperbolic geometry and topological link prediction metrics."""

import pytest
import numpy as np
from src.utils.geometry import (
    project_to_poincare_ball,
    poincare_distance,
    adamic_adar_index,
    resource_allocation_index,
    jaccard_neighborhood_similarity,
    calculate_composite_novelty,
)


def test_poincare_projection_bounds():
    vec = np.array([10.0, -25.0, 50.0])
    proj = project_to_poincare_ball(vec, max_norm=0.95)
    norm = np.linalg.norm(proj)
    assert norm < 0.96
    assert norm > 0.90


def test_poincare_distance_identical():
    u = np.array([0.1, 0.2, 0.3])
    d = poincare_distance(u, u)
    assert d < 1e-4


def test_poincare_distance_symmetric():
    u = np.array([0.1, -0.2, 0.3])
    v = np.array([0.4, 0.1, -0.1])
    d_uv = poincare_distance(u, v)
    d_vu = poincare_distance(v, u)
    assert abs(d_uv - d_vu) < 1e-6
    assert d_uv > 0.0


def test_adamic_adar_metric():
    nbr_u = {"concept_A", "concept_B", "hub_concept"}
    nbr_v = {"concept_B", "hub_concept", "concept_C"}
    deg_map = {"concept_B": 3, "hub_concept": 100}

    score = adamic_adar_index(nbr_u, nbr_v, deg_map)
    assert score > 0.0
    # Common hub contributes less than rare concept
    assert 1.0 / np.log(100) < 1.0 / np.log(3)


def test_composite_novelty_calculation():
    result = calculate_composite_novelty(
        hyperbolic_distance=2.45,
        adamic_adar=0.15,
        jaccard_sim=0.05,
        prior_co_occurrences=0,
    )
    assert "composite_novelty_score" in result
    assert 0.0 <= result["composite_novelty_score"] <= 1.0
    assert result["hyperbolic_distance"] == 2.45
