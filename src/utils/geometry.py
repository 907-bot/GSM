"""
Non-Euclidean Geometric and Topological Graph Utilities for GSM-OS.

Provides:
1. Poincaré Ball (Hyperbolic) embeddings, projection, and Riemannian distance
2. Topological graph link prediction metrics (Adamic-Adar, Resource Allocation, Jaccard)
3. Formal Composite Novelty & Serendipity formulations
"""

import math
from typing import List, Dict, Any, Optional, Set
import numpy as np


def project_to_poincare_ball(vector: np.ndarray, max_norm: float = 0.95) -> np.ndarray:
    """
    Conformal projection of a vector into the Poincaré Ball open unit disk B^d.
    Ensures ||v|| < 1.0 with a safety margin (default 0.95).
    """
    v = np.asarray(vector, dtype=float)
    norm = np.linalg.norm(v)
    if norm == 0:
        return v
    # Non-linear squashing via hyperbolic tangent to map R^d -> B^d
    scale = (math.tanh(norm) / norm) * max_norm
    return v * scale


def poincare_distance(u: np.ndarray, v: np.ndarray, eps: float = 1e-6) -> float:
    """
    Riemannian geodesic distance in the Poincaré Ball model of hyperbolic space:
    d_B(u, v) = arcosh(1 + 2 * ||u - v||^2 / ((1 - ||u||^2) * (1 - ||v||^2)))

    Hyperbolic distance expands exponentially with hierarchy depth,
    ideal for tree-like scientific taxonomies and ontology branches.
    """
    u_proj = project_to_poincare_ball(u)
    v_proj = project_to_poincare_ball(v)

    norm_u_sq = float(np.sum(u_proj ** 2))
    norm_v_sq = float(np.sum(v_proj ** 2))
    diff_sq = float(np.sum((u_proj - v_proj) ** 2))
    if diff_sq < 1e-12:
        return 0.0

    denom = (1.0 - norm_u_sq) * (1.0 - norm_v_sq)
    denom = max(denom, eps)

    arg = 1.0 + 2.0 * (diff_sq / denom)
    arg = max(arg, 1.0 + eps)  # arcosh domain is [1, inf)

    return float(np.arccosh(arg))


def adamic_adar_index(
    neighbors_u: Set[str],
    neighbors_v: Set[str],
    degree_map: Dict[str, int],
) -> float:
    """
    Adamic-Adar index for predicting topological link formation:
    AA(u, v) = sum_{z in N(u) cap N(v)} (1 / log(|N(z)|))
    
    Penalizes common neighbors that are ubiquitous 'hub' nodes.
    """
    shared = neighbors_u.intersection(neighbors_v)
    score = 0.0
    for z in shared:
        deg = degree_map.get(z, len(neighbors_u))
        if deg > 1:
            score += 1.0 / math.log(deg)
        elif deg == 1:
            score += 1.0 / math.log(2.0)
    return float(score)


def resource_allocation_index(
    neighbors_u: Set[str],
    neighbors_v: Set[str],
    degree_map: Dict[str, int],
) -> float:
    """
    Resource Allocation (RA) index:
    RA(u, v) = sum_{z in N(u) cap N(v)} (1 / |N(z)|)
    """
    shared = neighbors_u.intersection(neighbors_v)
    score = 0.0
    for z in shared:
        deg = degree_map.get(z, 2)
        score += 1.0 / max(deg, 1)
    return float(score)


def jaccard_neighborhood_similarity(
    neighbors_u: Set[str],
    neighbors_v: Set[str],
) -> float:
    """
    Jaccard coefficient of topological neighborhoods:
    J(u, v) = |N(u) cap N(v)| / |N(u) cup N(v)|
    """
    union = neighbors_u.union(neighbors_v)
    if not union:
        return 0.0
    intersection = neighbors_u.intersection(neighbors_v)
    return float(len(intersection) / len(union))


def calculate_composite_novelty(
    hyperbolic_distance: float,
    adamic_adar: float,
    jaccard_sim: float,
    prior_co_occurrences: int = 0,
    alpha: float = 0.45,
    beta: float = 0.35,
    gamma: float = 0.20,
) -> Dict[str, Any]:
    """
    Formalized Composite Novelty Metric S_novelty:
    
    S_novelty(u, v) = alpha * norm_hyperbolic(u, v)
                    + beta  * (1 - normalized_AA(u, v))
                    + gamma * (1 - Jaccard(u, v))
                    - penalty(prior_papers)
    """
    # Normalize hyperbolic distance using standard sigmoid scaling
    norm_hyp = 2.0 / (1.0 + math.exp(-hyperbolic_distance / 2.0)) - 1.0
    norm_hyp = max(0.0, min(1.0, norm_hyp))

    # Normalize topological scarcity: higher score = fewer common hub connections = more novel
    norm_aa = 1.0 / (1.0 + adamic_adar)
    norm_jaccard = 1.0 - max(0.0, min(1.0, jaccard_sim))

    raw_novelty = (alpha * norm_hyp) + (beta * norm_aa) + (gamma * norm_jaccard)

    # Empirical penalty if papers already directly link these concepts
    if prior_co_occurrences > 0:
        penalty = min(0.85, 0.2 * math.log1p(prior_co_occurrences))
        composite = max(0.05, raw_novelty - penalty)
    else:
        composite = min(1.0, raw_novelty)

    return {
        "composite_novelty_score": round(float(composite), 4),
        "hyperbolic_distance": round(float(hyperbolic_distance), 4),
        "hyperbolic_normalized": round(float(norm_hyp), 4),
        "adamic_adar_index": round(float(adamic_adar), 4),
        "topological_scarcity": round(float(norm_aa), 4),
        "jaccard_divergence": round(float(norm_jaccard), 4),
        "prior_co_occurrences": prior_co_occurrences,
        "theoretical_framework": "Hyperbolic Poincaré Geodesic + Topological Scarcity",
    }
