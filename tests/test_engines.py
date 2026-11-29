import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.engines.contradiction import ContradictionEngine
from src.engines.bottleneck import BottleneckEngine
from src.engines.hypothesis import HypothesisGenerator
from src.engines.graph_discovery import GraphDiscoveryEngine


@pytest.fixture
def mock_memory():
    with patch('src.engines.contradiction.EpisodicMemory') as mock_ep, \
         patch('src.engines.contradiction.SemanticMemory') as mock_sem, \
         patch('src.engines.bottleneck.EpisodicMemory') as mock_be, \
         patch('src.engines.bottleneck.SemanticMemory') as mock_bs, \
         patch('src.engines.hypothesis.EpisodicMemory') as mock_he, \
         patch('src.engines.hypothesis.SemanticMemory') as mock_hs, \
         patch('src.engines.graph_discovery.EpisodicMemory') as mock_ge, \
         patch('src.engines.graph_discovery.SemanticMemory') as mock_gs:
        mock_ep.return_value.search_similar = AsyncMock(return_value=[])
        mock_sem.return_value.get_statistics = AsyncMock(return_value={"concepts": 0, "papers": 0, "relationships": 0})
        mock_sem.return_value.find_hidden_relationships = AsyncMock(return_value=[])
        mock_be.return_value.search_similar = AsyncMock(return_value=[])
        mock_be.return_value.get_recent_papers = AsyncMock(return_value=[])
        mock_bs.return_value.get_statistics = AsyncMock(return_value={"concepts": 0, "papers": 0, "relationships": 0})
        mock_he.return_value.search_similar = AsyncMock(return_value=[])
        mock_hs.return_value.get_statistics = AsyncMock(return_value={"concepts": 0, "papers": 0, "relationships": 0})
        mock_hs.return_value.find_hidden_relationships = AsyncMock(return_value=[])
        mock_ge.return_value.get_recent_papers = AsyncMock(return_value=[])
        mock_ge.return_value.search_similar = AsyncMock(return_value=[])
        mock_gs.return_value.get_statistics = AsyncMock(return_value={"concepts": 0, "papers": 0, "relationships": 0})
        mock_gs.return_value.get_concept_neighbors = AsyncMock(return_value={"concept": "test", "neighbors": []})
        mock_gs.return_value.find_hidden_relationships = AsyncMock(return_value=[])
        yield


class TestContradictionEngine:
    @pytest.mark.asyncio
    async def test_detect_contradictions_empty(self, mock_memory):
        engine = ContradictionEngine()
        results = await engine.detect_contradictions([])
        assert results == []

    def test_contradiction_indicators_present(self):
        engine = ContradictionEngine()
        assert hasattr(engine, 'episodic')
        assert hasattr(engine, 'semantic')

    @pytest.mark.asyncio
    async def test_get_contradiction_summary(self, mock_memory):
        engine = ContradictionEngine()
        summary = await engine.get_contradiction_summary()
        assert "total_contradictions" in summary
        assert "by_type" in summary


class TestBottleneckEngine:
    @pytest.mark.asyncio
    async def test_detect_bottlenecks_empty_field(self, mock_memory):
        engine = BottleneckEngine()
        engine.episodic.search_similar = AsyncMock(return_value=[])
        results = await engine.detect_bottlenecks("")
        assert isinstance(results, list)

    def test_suggest_approaches(self):
        engine = BottleneckEngine()
        approaches = engine._suggest_approaches("challenge")
        assert len(approaches) > 0
        assert "Review existing solutions" in approaches

    def test_deduplicate_patterns(self):
        engine = BottleneckEngine()
        patterns = [
            {"major_bottleneck": "Test bottleneck A", "confidence": 0.8},
            {"major_bottleneck": "Test bottleneck A", "confidence": 0.9},
            {"major_bottleneck": "Test bottleneck B", "confidence": 0.7},
        ]
        unique = engine._deduplicate_patterns(patterns)
        assert len(unique) == 2
        # First occurrence of each key is kept, then sorted by confidence
        assert unique[0]["confidence"] == 0.8

    @pytest.mark.asyncio
    async def test_get_bottleneck_summary(self, mock_memory):
        engine = BottleneckEngine()
        engine.episodic.search_similar = AsyncMock(return_value=[])
        summary = await engine.get_bottleneck_summary("Test Field")
        assert "field" in summary
        assert "total_bottlenecks" in summary


class TestHypothesisGenerator:
    @pytest.mark.asyncio
    async def test_generate_hypotheses(self, mock_memory):
        engine = HypothesisGenerator()
        engine.episodic.search_similar = AsyncMock(return_value=[])
        hypotheses = await engine.generate_hypotheses(num_hypotheses=3)
        assert isinstance(hypotheses, list)

    @pytest.mark.asyncio
    async def test_evaluate_hypothesis(self, mock_memory):
        from src.models import Hypothesis
        engine = HypothesisGenerator()
        engine.episodic.search_similar = AsyncMock(return_value=[])
        hypothesis = Hypothesis(hypothesis_text="Test hypothesis", confidence=0.5)
        evaluation = await engine.evaluate_hypothesis(hypothesis)
        assert "confidence_adjustment" in evaluation
        assert "recommendations" in evaluation

    @pytest.mark.asyncio
    async def test_create_experiment_recommendation(self, mock_memory):
        from src.models import Hypothesis
        engine = HypothesisGenerator()
        hypothesis = Hypothesis(hypothesis_text="Test hypothesis", confidence=0.5)
        rec = await engine.create_experiment_recommendation(hypothesis)
        assert rec.title is not None
        assert len(rec.methods) > 0


class TestGraphDiscoveryEngine:
    @pytest.mark.asyncio
    async def test_analyze_graph_health(self, mock_memory):
        engine = GraphDiscoveryEngine()
        health = await engine.analyze_graph_health()
        assert "statistics" in health
        assert "density" in health
        assert "connectivity" in health
        assert "health_score" in health

    def test_calculate_density(self):
        engine = GraphDiscoveryEngine()
        stats = {"concepts": 10, "papers": 5, "relationships": 20}
        density = engine._calculate_density(stats)
        assert 0 <= density <= 1

    def test_calculate_density_zero_nodes(self):
        engine = GraphDiscoveryEngine()
        stats = {"concepts": 0, "papers": 0, "relationships": 0}
        density = engine._calculate_density(stats)
        assert density == 0.0

    @pytest.mark.asyncio
    async def test_visualize_subgraph(self, mock_memory):
        engine = GraphDiscoveryEngine()
        result = await engine.visualize_subgraph("CRISPR", depth=2)
        assert "nodes" in result
        assert "edges" in result
        assert "center" in result

    @pytest.mark.asyncio
    async def test_detect_emerging_clusters(self, mock_memory):
        engine = GraphDiscoveryEngine()
        engine.episodic.get_recent_papers = AsyncMock(return_value=[])
        clusters = await engine.detect_emerging_clusters()
        assert isinstance(clusters, list)

    @pytest.mark.asyncio
    async def test_find_missing_links(self, mock_memory):
        engine = GraphDiscoveryEngine()
        links = await engine.find_missing_links()
        assert isinstance(links, list)


def _sample_papers(subject: str):
    return [
        {
            "id": f"sample-1-{subject[:8]}",
            "title": f"Barren Plateaus and Decoherence Constraints in {subject}",
            "abstract": (
                f"We analyze empirical scaling of {subject}. However, our method suffers from "
                f"optimization instability and noise sensitivity at higher dimensionality."
            ),
            "authors": ["A. Researcher"],
            "source": "arxiv",
            "published_at": "2024-05-01",
            "categories": [subject],
            "citations_count": 22,
        },
        {
            "id": f"sample-2-{subject[:8]}",
            "title": f"Generalization Bounds and Inductive Priors for {subject}",
            "abstract": (
                f"In this study on {subject}, we observe sharp performance degradation under "
                f"out-of-distribution shifts. A remaining limitation is prohibitive sample complexity."
            ),
            "authors": ["B. Scientist"],
            "source": "openalex",
            "published_at": "2024-06-15",
            "categories": [subject, "Generalization"],
            "citations_count": 15,
        },
        {
            "id": f"sample-3-{subject[:8]}",
            "title": f"Contrastive Regularization Across {subject} Architectures",
            "abstract": (
                f"By pairing invariant regularization with adaptive operators, {subject} stability improves, "
                f"though computational latency remains a key trade-off."
            ),
            "authors": ["C. Engineer"],
            "source": "arxiv",
            "published_at": "2024-07-20",
            "categories": [subject, "Optimization"],
            "citations_count": 9,
        },
    ]


class TestGapAnalyzerEngine:
    @pytest.mark.asyncio
    async def test_no_literature_available_does_not_fabricate_papers(self, mock_memory):
        from src.engines.gap_analyzer import GapAnalyzerEngine
        from src.database import db
        engine = GapAnalyzerEngine()
        engine.arxiv.search = AsyncMock(return_value=[])
        engine.openalex.search = AsyncMock(return_value=[])
        with patch.object(db, "search_papers", new=AsyncMock(return_value=([], 0))):
            results = await engine.analyze_subject("Unindexed Obscure Topic", max_papers=3)
            assert results["mode"] == "no_literature_available"
            assert results["papers_analyzed_count"] == 0
            assert results["bottlenecks"] == []
            assert results["hypotheses"] == []
            assert "warning" in results

    @pytest.mark.asyncio
    async def test_analyze_subject_structure(self, mock_memory):
        from src.engines.gap_analyzer import GapAnalyzerEngine
        engine = GapAnalyzerEngine()
        engine.arxiv.search = AsyncMock(return_value=_sample_papers("Quantum Machine Learning"))
        engine.openalex.search = AsyncMock(return_value=[])
        
        results = await engine.analyze_subject("Quantum Machine Learning", max_papers=3)
        assert results["subject"] == "Quantum Machine Learning"
        assert "papers" in results
        assert "key_concepts" in results
        assert len(results["bottlenecks"]) >= 2
        assert len(results["hypotheses"]) >= 2
        assert len(results["missing_links"]) >= 1

    @pytest.mark.asyncio
    async def test_bottlenecks_have_evidence_papers(self, mock_memory):
        from src.engines.gap_analyzer import GapAnalyzerEngine
        engine = GapAnalyzerEngine()
        engine.arxiv.search = AsyncMock(return_value=_sample_papers("Neuroscience"))
        engine.openalex.search = AsyncMock(return_value=[])
        results = await engine.analyze_subject("Neuroscience", max_papers=3)
        
        for b in results["bottlenecks"]:
            assert "evidence_papers" in b
            assert len(b["evidence_papers"]) > 0
            assert 0.5 <= b["confidence"] <= 1.0

    @pytest.mark.asyncio
    async def test_missing_links_have_novelty_scores(self, mock_memory):
        from src.engines.gap_analyzer import GapAnalyzerEngine
        engine = GapAnalyzerEngine()
        engine.arxiv.search = AsyncMock(return_value=_sample_papers("Materials Science"))
        engine.openalex.search = AsyncMock(return_value=[])
        results = await engine.analyze_subject("Materials Science", max_papers=3)
        
        for ml in results["missing_links"]:
            assert "novelty_score" in ml
            assert 0.0 <= ml["novelty_score"] <= 1.0
            assert "suggested_title" in ml

    @pytest.mark.asyncio
    async def test_hypotheses_have_experimental_protocols(self, mock_memory):
        from src.engines.gap_analyzer import GapAnalyzerEngine
        engine = GapAnalyzerEngine()
        engine.arxiv.search = AsyncMock(return_value=_sample_papers("CRISPR Genome Editing"))
        engine.openalex.search = AsyncMock(return_value=[])
        results = await engine.analyze_subject("CRISPR Genome Editing", max_papers=3)
        
        for h in results["hypotheses"]:
            assert "hypothesis_text" in h
            assert "suggested_experiments" in h
            assert len(h["suggested_experiments"]) >= 2
            assert "65%" not in h["hypothesis_text"]

    @pytest.mark.asyncio
    async def test_bottleneck_engine_distinguishes_domains_without_llm(self, mock_memory):
        from src.engines.bottleneck import BottleneckEngine
        engine = BottleneckEngine()
        qc_papers = [
            {"id": "qc1", "payload": {"title": "Transmon Decoherence", "abstract": "Superconducting qubits suffer from severe amplitude-damping decoherence and crosstalk barriers.", "categories": ["Quantum Computing"]}},
        ]
        ml_papers = [
            {"id": "ml1", "payload": {"title": "Transformer KV Cache", "abstract": "Autoregressive attention incurs quadratic KV-cache memory scaling degradation during long-context generation.", "categories": ["AI/ML"]}},
        ]
        qc_patterns = await engine._identify_bottleneck_patterns(qc_papers)
        ml_patterns = await engine._identify_bottleneck_patterns(ml_papers)
        assert len(qc_patterns) == 1
        assert len(ml_patterns) == 1
        assert "decoherence" in qc_patterns[0]["description"].lower()
        assert "kv-cache" in ml_patterns[0]["description"].lower()
        assert qc_patterns[0]["major_bottleneck"] != ml_patterns[0]["major_bottleneck"]

    @pytest.mark.asyncio
    async def test_rhetorical_context_distinguishes_prior_vs_paper_limitations(self, mock_memory):
        from src.engines.extraction import scientific_extractor
        abstract = (
            "Prior work with standard Convolutional Networks suffers from severe spatial distortion and high sample complexity. "
            "To overcome this bottleneck, we propose Spherical Equivariant Networks which eliminate spatial distortion on manifold topologies. "
            "However, our method remains sensitive to extreme non-rigid perturbations."
        )
        entities = scientific_extractor._rule_based_extract(abstract)

        assert "prior_work_limitations" in entities
        assert "paper_limitations" in entities
        assert len(entities["prior_work_limitations"]) > 0
        assert "prior work" in entities["prior_work_limitations"][0].lower() or "suffers" in entities["prior_work_limitations"][0].lower()

        assert len(entities["paper_limitations"]) > 0
        assert "our method" in entities["paper_limitations"][0].lower() or "sensitive" in entities["paper_limitations"][0].lower()

        # Ensure the paper's own limitations do not falsely contain the solved prior-work flaw
        assert "eliminates" not in entities["paper_limitations"][0].lower()
