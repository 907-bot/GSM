"""
GSM-OS Scientific Discovery Benchmarking and Empirical Evaluation Suite.

Provides standardized academic benchmarks for:
1. Scientific Claim Verification & Contradiction Detection (SciFact format)
2. Knowledge Graph Link Prediction & Discovery (MRR, Hits@k)
3. Historical Discovery Backtesting (Swanson's Raynaud-Fish Oil & Migraine-Magnesium)
"""

from .scifact_eval import SciFactBenchmark
from .link_prediction_eval import LinkPredictionBenchmark
from .backtesting import HistoricalDiscoveryBacktest
from .runner import BenchmarkRunner

__all__ = [
    "SciFactBenchmark",
    "LinkPredictionBenchmark",
    "HistoricalDiscoveryBacktest",
    "BenchmarkRunner",
]
