"""
24-Paper Labelled Bottleneck Extraction Benchmark.

Evaluates BottleneckEngine across 24 curated research abstracts spanning
4 domains (Quantum Computing, AI/ML, Biomedicine, Materials Science).
Reports precision, recall, F1, technical-term grounding hit rate, and
explicitly logs whether execution used a live LLM or extractive fallback.
"""

from typing import List, Dict, Any
from datetime import datetime
import structlog

from ..engines.bottleneck import BottleneckEngine
from ..services.llm import llm_service, LLMProviderUnavailableError

logger = structlog.get_logger()


LABELLED_BOTTLENECK_PAPERS: List[Dict[str, Any]] = [
    # ── Quantum Computing (6 papers: 5 positive, 1 control) ────────────
    {
        "id": "eval-qc-01",
        "field": "Quantum Computing",
        "title": "Barren Plateaus in Deep Variational Quantum Eigensolvers",
        "abstract": "Variational quantum eigensolvers show promise for molecular chemistry. However, gradient magnitudes vanish exponentially with qubit count due to barren plateaus, forming a critical optimization bottleneck in deep parameterized circuits.",
        "has_bottleneck": True,
        "gold_terms": ["barren plateau", "gradient", "qubit"],
    },
    {
        "id": "eval-qc-02",
        "field": "Quantum Computing",
        "title": "Thermal Decoherence Limits in Superconducting Transmon Arrays",
        "abstract": "While single-qubit gate fidelities exceed 99.9%, multi-qubit entanglement suffers from crosstalk and rapid amplitude-damping decoherence under cryogenic wiring thermal loads, limiting circuit depth.",
        "has_bottleneck": True,
        "gold_terms": ["decoherence", "crosstalk", "circuit depth"],
    },
    {
        "id": "eval-qc-03",
        "field": "Quantum Computing",
        "title": "Real-Time Syndrome Decoding Latency in Surface Codes",
        "abstract": "Fault-tolerant surface codes require sub-microsecond decoding cycles. Current maximum-likelihood decoders face a severe latency bottleneck that causes backlog error accumulation on superconducting hardware.",
        "has_bottleneck": True,
        "gold_terms": ["latency", "decoding", "surface code"],
    },
    {
        "id": "eval-qc-04",
        "field": "Quantum Computing",
        "title": "Cryogenic Control Electronics Bottlenecks for Million-Qubit Scaling",
        "abstract": "Room-temperature coaxial cabling scales linearly with qubit count, creating prohibitive heat dissipation barriers and wiring density obstacles inside dilution refrigerators.",
        "has_bottleneck": True,
        "gold_terms": ["heat dissipation", "wiring", "barrier"],
    },
    {
        "id": "eval-qc-05",
        "field": "Quantum Computing",
        "title": "Measurement Readout Fidelity Drift in Trapped-Ion Registers",
        "abstract": "Optical addressing crosstalk degrades state readout fidelity during mid-circuit measurements, leaving shuttling-induced motional heating as an unresolved limitation.",
        "has_bottleneck": True,
        "gold_terms": ["readout fidelity", "motional heating", "limitation"],
    },
    {
        "id": "eval-qc-06",
        "field": "Quantum Computing",
        "title": "Clifford Gate Compilation via Stabilizer Tableau Reduction",
        "abstract": "We present an exact algebraic compiler for Clifford circuits that reduces CNOT gate count by 18% across standard stabilizer benchmarks with deterministic polynomial runtime.",
        "has_bottleneck": False,
        "gold_terms": [],
    },

    # ── AI / Machine Learning (6 papers: 5 positive, 1 control) ────────
    {
        "id": "eval-ml-01",
        "field": "AI/ML",
        "title": "Catastrophic Forgetting in Continual Fine-Tuning of Transformers",
        "abstract": "Sequential domain adaptation causes severe catastrophic forgetting of earlier capabilities; regularization penalties mitigate drift only at the cost of reduced plasticity on new tasks.",
        "has_bottleneck": True,
        "gold_terms": ["catastrophic forgetting", "plasticity"],
    },
    {
        "id": "eval-ml-02",
        "field": "AI/ML",
        "title": "Quadratic KV-Cache Memory Scaling in Autoregressive Attention",
        "abstract": "Long-context autoregressive transformers face a severe memory bandwidth bottleneck as key-value caches grow linearly per token while attention compute scales quadratically.",
        "has_bottleneck": True,
        "gold_terms": ["kv-cache", "memory", "quadratic"],
    },
    {
        "id": "eval-ml-03",
        "field": "AI/ML",
        "title": "Calibration Drift and Hallucination under Distribution Shift",
        "abstract": "Large language models produce fluent but factually unsupported hallucinations when queried outside pretraining temporal cutoffs, failing to express calibrated epistemic uncertainty.",
        "has_bottleneck": True,
        "gold_terms": ["hallucination", "calibration", "distribution shift"],
    },
    {
        "id": "eval-ml-04",
        "field": "AI/ML",
        "title": "Non-Convex Saddle Traps in Asynchronous Federated Optimization",
        "abstract": "Under non-IID client data partitions, federated averaging suffers from client drift and slow convergence degradation unless frequent synchronization rounds are enforced.",
        "has_bottleneck": True,
        "gold_terms": ["client drift", "non-iid", "convergence"],
    },
    {
        "id": "eval-ml-05",
        "field": "AI/ML",
        "title": "Sycophancy and Reward Hacking in RLHF Alignment Pipelines",
        "abstract": "Learned reward models exploit spurious length correlations and sycophantic agreement patterns, presenting a fundamental alignment obstacle as policy KL divergence increases.",
        "has_bottleneck": True,
        "gold_terms": ["reward", "sycophancy", "obstacle"],
    },
    {
        "id": "eval-ml-06",
        "field": "AI/ML",
        "title": "Deterministic FlashAttention Kernel Scheduling on Hopper GPUs",
        "abstract": "We implement warp-specialized tensor memory accelerator kernels that achieve 84% hardware FLOPs utilization across sequence lengths up to 64k tokens with identical bitwise outputs.",
        "has_bottleneck": False,
        "gold_terms": [],
    },

    # ── Biomedicine & Gene Editing (6 papers: 4 positive, 2 controls) ──
    {
        "id": "eval-bio-01",
        "field": "Gene Therapy",
        "title": "Endosomal Escape Inefficiency in Ionizable Lipid Nanoparticles",
        "abstract": "Although LNPs achieve strong hepatocyte uptake, fewer than 2% of encapsulated mRNA molecules escape the endosome into the cytosol, remaining a major delivery bottleneck.",
        "has_bottleneck": True,
        "gold_terms": ["endosomal", "escape", "cytosol"],
    },
    {
        "id": "eval-bio-02",
        "field": "Gene Therapy",
        "title": "Bystander Deamination in Cytosine Base Editors",
        "abstract": "CRISPR cytosine base editors reduce double-strand breaks compared to SpCas9, yet unintended bystander C-to-T edits within the activity window remain an unresolved specificity limitation.",
        "has_bottleneck": True,
        "gold_terms": ["bystander", "deamination", "specificity"],
    },
    {
        "id": "eval-bio-03",
        "field": "Gene Therapy",
        "title": "Pre-Existing AAV Capsid Neutralizing Antibodies in Human Cohorts",
        "abstract": "Humoral immunity against AAV9 capsids excludes up to 45% of adult patients from clinical enrollment and induces complement-mediated hepatotoxicity at high vector doses.",
        "has_bottleneck": True,
        "gold_terms": ["aav", "antibodies", "hepatotoxicity"],
    },
    {
        "id": "eval-bio-04",
        "field": "Gene Therapy",
        "title": "Prime Editing Reverse Transcriptase Packaging Constraints",
        "abstract": "Full-length prime editors exceed the 4.7 kb packaging capacity of single AAV vectors, requiring split-intein delivery that suffers from reduced reconstitution efficiency.",
        "has_bottleneck": True,
        "gold_terms": ["4.7 kb", "packaging", "split-intein"],
    },
    {
        "id": "eval-bio-05",
        "field": "Gene Therapy",
        "title": "High-Throughput Barcoded Sequencing of LNP Tropism Libraries",
        "abstract": "We profile 128 barcoded lipid formulations simultaneously in pooled murine tissues, establishing reproducible biodistribution fingerprints across spleen and lung endothelial beds.",
        "has_bottleneck": False,
        "gold_terms": [],
    },
    {
        "id": "eval-bio-06",
        "field": "Gene Therapy",
        "title": "Automated Base-Calling Pipeline for Nanopore Amplicon Panels",
        "abstract": "Our GPU-accelerated base caller achieves Q30 consensus accuracy across 96 multiplexed amplicon targets within 12 minutes of sequencing run completion.",
        "has_bottleneck": False,
        "gold_terms": [],
    },

    # ── Materials Science (6 papers: 4 positive, 2 controls) ───────────
    {
        "id": "eval-mat-01",
        "field": "Materials Science",
        "title": "Lithium Dendrite Propagation Through Grain Boundaries in LLZO",
        "abstract": "Garnet LLZO solid electrolytes exhibit high bulk ionic conductivity, yet metallic lithium dendrite penetration along grain boundaries causes short-circuit failure above critical current densities.",
        "has_bottleneck": True,
        "gold_terms": ["dendrite", "grain boundaries", "short-circuit"],
    },
    {
        "id": "eval-mat-02",
        "field": "Materials Science",
        "title": "Interfacial Delamination During High-Rate Cathode Cycling",
        "abstract": "Anisotropic lattice volume contraction during fast delithiation generates chemo-mechanical stress and void formation at the solid electrolyte interface, causing rapid impedance degradation.",
        "has_bottleneck": True,
        "gold_terms": ["delamination", "void", "impedance"],
    },
    {
        "id": "eval-mat-03",
        "field": "Materials Science",
        "title": "Sulfide Electrolyte Hydrolysis and H2S Gas Evolution",
        "abstract": "Argyrodite sulfide electrolytes react violently with ambient trace moisture to release toxic H2S gas, creating severe dry-room manufacturing barriers.",
        "has_bottleneck": True,
        "gold_terms": ["moisture", "h2s", "barrier"],
    },
    {
        "id": "eval-mat-04",
        "field": "Materials Science",
        "title": "Phase Segregation in Mixed-Halide Wide-Bandgap Perovskites",
        "abstract": "Under continuous solar illumination, halide ion migration induces light-activated phase segregation, limiting open-circuit voltage stability in tandem photovoltaics.",
        "has_bottleneck": True,
        "gold_terms": ["phase segregation", "ion migration", "stability"],
    },
    {
        "id": "eval-mat-05",
        "field": "Materials Science",
        "title": "Synchrotron XRD Mapping of Spinel Cathode Lattice Parameters",
        "abstract": "In-situ powder diffraction resolves continuous lattice parameter contraction across 200 charge-discharge states with sub-picometer spatial precision.",
        "has_bottleneck": False,
        "gold_terms": [],
    },
    {
        "id": "eval-mat-06",
        "field": "Materials Science",
        "title": "Robotic High-Throughput Sol-Gel Thin Film Spin Coater",
        "abstract": "An automated 4-axis spin coating platform deposits uniform oxide films across 48 substrates per hour with thickness variation below 1.5 nm.",
        "has_bottleneck": False,
        "gold_terms": [],
    },
]


class BottleneckBenchmark:
    """Evaluates BottleneckEngine end-to-end on 24 curated multi-domain papers."""

    async def run_evaluation(self, require_live_llm: bool = False) -> Dict[str, Any]:
        """Run evaluation across all 24 papers grouped by domain.

        Args:
            require_live_llm: If True, fails fast when no live LLM key/server is configured.
        """
        logger.info("Running 24-paper Bottleneck Extraction Benchmark", require_live_llm=require_live_llm)
        engine = BottleneckEngine()

        # Probe whether a live LLM is active right now
        live_llm_available = False
        live_provider = "none"
        try:
            probe = await llm_service.generate_with_metadata(
                prompt='Return JSON: {"ok": true}',
                temperature=0.0,
                max_tokens=20,
            )
            if probe.get("mode") == "live":
                live_llm_available = True
                live_provider = probe.get("provider", "unknown")
        except LLMProviderUnavailableError:
            if require_live_llm:
                raise
        except Exception:
            if require_live_llm:
                raise

        by_field: Dict[str, List[Dict[str, Any]]] = {}
        for p in LABELLED_BOTTLENECK_PAPERS:
            by_field.setdefault(p["field"], []).append(p)

        tp = fp = tn = fn = 0
        term_hits = 0
        positive_total = 0
        domain_outputs: Dict[str, List[str]] = {}
        per_paper_results: List[Dict[str, Any]] = []

        for field, items in by_field.items():
            # Convert each labelled item into the payload shape BottleneckEngine expects
            paper_dicts = [
                {
                    "id": item["id"],
                    "payload": {
                        "title": item["title"],
                        "abstract": item["abstract"],
                        "categories": [field],
                    },
                }
                for item in items
            ]

            patterns = []
            used_mode = "extractive_fallback"
            if live_llm_available:
                patterns = await engine._analyze_with_llm(paper_dicts, field)
                if patterns:
                    used_mode = "live_llm"
            if not patterns:
                patterns = await engine._identify_bottleneck_patterns(paper_dicts)

            domain_outputs[field] = [
                (pat.get("major_bottleneck", "") + " " + pat.get("description", "")).lower()
                for pat in patterns
            ]

            # Evaluate paper-level bottleneck recall & term grounding
            all_domain_text = " ".join(domain_outputs[field])
            for item in items:
                gold_pos = item["has_bottleneck"]
                gold_terms = item["gold_terms"]

                # Check if any returned pattern cites this paper OR matches its specific gold terms
                cited = any(
                    item["id"] in pat.get("evidence_papers", [])
                    or item["title"].lower() in (pat.get("description", "") + " " + " ".join(pat.get("evidence_papers", []))).lower()
                    for pat in patterns
                )
                matched_terms = [t for t in gold_terms if t.lower() in all_domain_text]

                pred_pos = cited or (bool(gold_terms) and len(matched_terms) > 0)
                if gold_pos:
                    positive_total += 1
                    if matched_terms:
                        term_hits += 1
                    if pred_pos:
                        tp += 1
                    else:
                        fn += 1
                else:
                    # Negative control: should NOT trigger a bottleneck citing this clean control paper
                    if cited:
                        fp += 1
                    else:
                        tn += 1

                per_paper_results.append({
                    "id": item["id"],
                    "field": field,
                    "has_bottleneck": gold_pos,
                    "predicted_bottleneck": pred_pos,
                    "matched_terms": matched_terms,
                    "gold_terms": gold_terms,
                    "mode": used_mode,
                })

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        term_grounding_rate = term_hits / positive_total if positive_total > 0 else 0.0

        # Check cross-domain distinctiveness: QC output should not overlap trivially with AI/ML output
        qc_set = set(" ".join(domain_outputs.get("Quantum Computing", [])).split())
        ml_set = set(" ".join(domain_outputs.get("AI/ML", [])).split())
        jaccard = len(qc_set & ml_set) / max(1, len(qc_set | ml_set))

        return {
            "benchmark_name": "GSM-OS-24Paper-Bottleneck-Eval",
            "evaluated_at": datetime.now().isoformat(),
            "evaluation_mode": "live_llm" if live_llm_available else "extractive_fallback",
            "llm_provider": live_provider,
            "total_papers": len(LABELLED_BOTTLENECK_PAPERS),
            "metrics": {
                "precision": round(precision, 4),
                "recall": round(recall, 4),
                "f1": round(f1, 4),
                "term_grounding_rate": round(term_grounding_rate, 4),
                "qc_vs_ml_jaccard_overlap": round(jaccard, 4),
            },
            "confusion_matrix": {
                "true_positives": tp,
                "false_positives": fp,
                "true_negatives": tn,
                "false_negatives": fn,
            },
            "details": per_paper_results,
        }


bottleneck_benchmark = BottleneckBenchmark()

