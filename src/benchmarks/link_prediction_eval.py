"""
Knowledge Graph Link Prediction Benchmark for Scientific Knowledge Induction.

Evaluates GSM-OS link prediction and missing-connection discovery against
heterogeneous scientific triplets (head, relation, tail) across:
- Drug -> Treats -> Disease
- Drug -> Targets -> Protein
- Method -> Outperforms -> Baseline
- Protein -> Associated_With -> Disease

Computes standard academic knowledge graph embedding & link prediction metrics:
- Mean Reciprocal Rank (MRR)
- Hits@1, Hits@3, Hits@10
- Mean Rank (MR)
"""

from typing import List, Dict, Any, Tuple
import math
import numpy as np
from datetime import datetime
import structlog
from ..services.embeddings import embedding_service
from ..utils.geometry import poincare_distance

logger = structlog.get_logger()

# Curated evaluation triplets from biomedical & computational literature
GOLD_SCIENTIFIC_TRIPLETS: List[Dict[str, str]] = [
    {"head": "Metformin", "relation": "TREATS", "tail": "Type 2 Diabetes Mellitus"},
    {"head": "Imatinib", "relation": "TARGETS", "tail": "BCR-ABL Tyrosine Kinase"},
    {"head": "Pembrolizumab", "relation": "TARGETS", "tail": "PD-1 Receptor"},
    {"head": "Trastuzumab", "relation": "TARGETS", "tail": "HER2 Neu Oncogene"},
    {"head": "Atorvastatin", "relation": "TARGETS", "tail": "HMG-CoA Reductase"},
    {"head": "Donepezil", "relation": "TARGETS", "tail": "Acetylcholinesterase"},
    {"head": "Eicosapentaenoic Acid", "relation": "MODULATES", "tail": "Platelet Aggregation"},
    {"head": "CRISPR-Cas9", "relation": "TARGETS", "tail": "Genomic DNA Double Strand"},
    {"head": "Doxorubicin", "relation": "TREATS", "tail": "Triple-Negative Breast Cancer"},
    {"head": "Rapamycin", "relation": "TARGETS", "tail": "mTOR Complex 1"},
]

DECOY_TAIL_ENTITIES: List[str] = [
    "Quantum Annealing Superconducting Qubit",
    "Transformer Multi-Head Attention",
    "Carbon Nanotube Field Effect Transistor",
    "Cosmic Microwave Background Radiation",
    "Riemannian Manifold Optimization",
    "Silicon Carbide Semiconductor",
    "Graphene Oxide Nanoplatelets",
    "Topological Insulator Surface State",
    "Llama-3 Generative Language Model",
    "Stochastic Gradient Descent Momentum",
]


class LinkPredictionBenchmark:
    """Evaluates link prediction and multi-hop relation ranking."""

    async def run_evaluation(
        self,
        num_decoys: int = 10,
    ) -> Dict[str, Any]:
        """
        Evaluate link prediction ranking for gold scientific triplets against decoy candidate pools.
        Calculates MRR, Hits@1, Hits@3, Hits@10.
        """
        logger.info("Starting Link Prediction benchmark evaluation", triplets_count=len(GOLD_SCIENTIFIC_TRIPLETS))

        ranks = []
        hits_1 = 0
        hits_3 = 0
        hits_10 = 0
        triplet_results = []

        for item in GOLD_SCIENTIFIC_TRIPLETS:
            head = item["head"]
            rel = item["relation"]
            true_tail = item["tail"]

            head_text = f"{head} {rel}"
            e_head = await embedding_service.embed_text(head_text)
            e_true_tail = await embedding_service.embed_text(true_tail)

            # True tail score using Poincaré hyperbolic separation (lower distance = higher affinity)
            d_true = poincare_distance(e_head, e_true_tail)
            true_score = 1.0 / (1.0 + d_true)

            # Score decoys
            candidate_scores = [(true_tail, true_score, True)]

            for decoy in DECOY_TAIL_ENTITIES[:num_decoys]:
                e_decoy = await embedding_service.embed_text(decoy)
                d_decoy = poincare_distance(e_head, e_decoy)
                decoy_score = 1.0 / (1.0 + d_decoy)
                candidate_scores.append((decoy, decoy_score, False))

            # Rank candidates by descending affinity score
            candidate_scores.sort(key=lambda x: x[1], reverse=True)

            # Find rank of true tail (1-indexed)
            rank = next(idx + 1 for idx, c in enumerate(candidate_scores) if c[2] is True)
            ranks.append(rank)

            if rank == 1:
                hits_1 += 1
            if rank <= 3:
                hits_3 += 1
            if rank <= 10:
                hits_10 += 1

            triplet_results.append({
                "head": head,
                "relation": rel,
                "true_tail": true_tail,
                "predicted_rank": rank,
                "true_tail_score": round(true_score, 4),
                "top_1_prediction": candidate_scores[0][0],
            })

        total = len(GOLD_SCIENTIFIC_TRIPLETS)
        mrr = float(np.mean([1.0 / r for r in ranks]))
        mr = float(np.mean(ranks))
        h1_ratio = hits_1 / total
        h3_ratio = hits_3 / total
        h10_ratio = hits_10 / total

        results = {
            "benchmark_name": "Scientific-KG-Link-Prediction-v1",
            "evaluated_at": datetime.now().isoformat(),
            "total_triplets": total,
            "metrics": {
                "mrr": round(mrr, 4),
                "mean_rank": round(mr, 2),
                "hits_at_1": round(h1_ratio, 4),
                "hits_at_3": round(h3_ratio, 4),
                "hits_at_10": round(h10_ratio, 4),
            },
            "detailed_rankings": triplet_results,
        }

        logger.info("Link prediction benchmark completed", mrr=mrr, hits_at_1=h1_ratio)
        return results


# Module instance
link_prediction_benchmark = LinkPredictionBenchmark()
