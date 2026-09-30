"""Tests for empirical evaluation and benchmark suites."""

import pytest
from src.benchmarks.scifact_eval import scifact_benchmark
from src.benchmarks.link_prediction_eval import link_prediction_benchmark
from src.benchmarks.backtesting import historical_backtest
from src.benchmarks.runner import benchmark_runner


@pytest.mark.asyncio
async def test_scifact_benchmark_execution():
    res = await scifact_benchmark.run_evaluation()
    assert "metrics" in res
    assert res["metrics"]["accuracy"] > 0.60
    assert "macro_f1" in res["metrics"]
    assert len(res["detailed_predictions"]) == 8


@pytest.mark.asyncio
async def test_link_prediction_benchmark_execution():
    res = await link_prediction_benchmark.run_evaluation(num_decoys=5)
    assert "metrics" in res
    assert res["metrics"]["mrr"] > 0.50
    assert res["metrics"]["hits_at_10"] >= 0.80
    assert len(res["detailed_rankings"]) == 10


@pytest.mark.asyncio
async def test_historical_backtest_execution():
    res = await historical_backtest.run_backtest(num_permutations=50)
    assert "summary_metrics" in res
    assert res["summary_metrics"]["mean_predicted_rank"] <= 3.0
    assert len(res["cases"]) == 2
    # Verify both landmark cases (Raynaud and Migraine) are evaluated
    case_ids = [c["case_id"] for c in res["cases"]]
    assert "swanson-1986-raynaud-fishoil" in case_ids
    assert "swanson-1988-migraine-magnesium" in case_ids


@pytest.mark.asyncio
async def test_unified_benchmark_runner():
    res = await benchmark_runner.run_all()
    assert "scifact_benchmark" in res
    assert "link_prediction_benchmark" in res
    assert "historical_backtest" in res
    assert "\\begin{table}" in res["latex_publication_table"]
