from typing import List, Dict, Any, Optional
from datetime import datetime
import inspect
import structlog
from ..bus import event_bus
from ..events import EventType
from ..models import Bottleneck
from ..memory.episodic import EpisodicMemory
from ..memory.semantic import SemanticMemory

logger = structlog.get_logger()

FIELD_CATEGORY_MAP: Dict[str, List[str]] = {
    "Cancer Research": ["cancer", "oncology", "tumor", "CRISPR", "Genome editing", "gene", "Transthyretin"],
    "Drug Discovery": ["drug", "pharma", "molecular", "compound", "discovery", "docking", "screening", "artificial intelligence"],
    "Gene Therapy": ["gene", "CRISPR", "Cas9", "genome", "genetic", "genomics", "editing", "nano"],
    "Quantum Computing": ["quantum", "qubit", "superposition", "entanglement", "NISQ", "photon"],
    "Materials Science": ["superconductiv", "materials", "hydride", "femtosecond", "graphene", "topological"],
    "AI/ML": ["machine learning", "deep learning", "neural", "transformer", "language model", "reinforcement", "vision", "robot"],
    "Genetics": ["genome", "gene", "CRISPR", "genetic", "genomics", "Cas9", "Ribonucleoprotein"],
    "Neuroscience": ["neural", "brain", "neuron", "spiking", "neuromorphic", "cognition", "memory"],
    "Physics": ["quantum", "superconductiv", "topological", "gravitational", "particle", "photon", "astrophysics"],
}


class BottleneckEngine:
    """Engine for detecting scientific bottlenecks."""
    
    def __init__(self):
        self.episodic = EpisodicMemory()
        self.semantic = SemanticMemory()
    
    async def detect_bottlenecks(
        self,
        field: str,
        time_window_days: int = 10,
    ) -> List[Bottleneck]:
        """Detect bottlenecks in a scientific field using real papers."""
        bottlenecks = []

        # Get papers matching the field's category keywords
        category_keywords = FIELD_CATEGORY_MAP.get(field, [field.lower()])
        all_papers_result = self.episodic.list_papers(limit=100)
        all_papers = await all_papers_result if inspect.isawaitable(all_papers_result) else all_papers_result
        if not isinstance(all_papers, list):
            all_papers = []
        
        # Filter papers by category match
        matched_papers = []
        for paper in all_papers:
            payload = paper.get("payload", {})
            cats = [c.lower() for c in payload.get("categories", [])]
            title = payload.get("title", "").lower()
            abstract = payload.get("abstract", "").lower()
            combined = " ".join(cats) + " " + title + " " + abstract
            if any(kw.lower() in combined for kw in category_keywords):
                matched_papers.append(paper)
        
        # Also try embedding similarity search for broader coverage
        semantic_papers = await self.episodic.search_similar(
            await self._embed_query(f"{field} challenges limitations bottlenecks obstacles"),
            limit=50,
            filter_type="paper",
        )
        seen_ids = {p.get("id") for p in matched_papers}
        for p in semantic_papers:
            if p.get("id") not in seen_ids:
                matched_papers.append(p)
                seen_ids.add(p.get("id"))

        # If memory has few papers in this field, fetch fresh preprints directly from arXiv
        if len(matched_papers) < 3:
            logger.info("Few papers in memory for field, fetching fresh preprints from arXiv", field=field)
            try:
                from ..agents.sources import ArxivSource
                arxiv = ArxivSource()
                arxiv_field_queries = {
                    "Cancer Research": "cat:q-bio.NC OR (cancer AND oncology)",
                    "Drug Discovery": "cat:q-bio.BM OR (drug discovery AND target)",
                    "AI/ML": "cat:cs.AI OR cat:cs.LG",
                    "Materials Science": "cat:cond-mat.mtrl-sci OR (materials AND crystal)",
                    "Quantum Computing": "cat:quant-ph AND (qubit OR entanglement OR algorithm)",
                    "Physics": "cat:cond-mat OR cat:hep-th OR cat:astro-ph",
                    "Genetics": "cat:q-bio.GN OR (genomics AND CRISPR)",
                    "Neuroscience": "cat:q-bio.NC OR (neuroscience AND synaptic)",
                }
                q = arxiv_field_queries.get(field, field)
                fetched = await arxiv.search(q, max_results=6)
                for p in fetched:
                    pid = p.get("source_id") or p.get("title", "")[:30]
                    if pid not in seen_ids:
                        matched_papers.append({"id": pid, "payload": p})
                        seen_ids.add(pid)
                        try:
                            await self.episodic.add_paper(pid, p)
                        except Exception:
                            pass
            except Exception as e:
                logger.warning("Dynamic arXiv fetch for bottleneck failed", error=str(e))
        
        logger.info("Bottleneck analysis papers", field=field, matched=len(matched_papers))
        
        # Analyze papers with LLM first, fallback to keyword matching
        bottleneck_patterns = await self._analyze_with_llm(matched_papers, field)
        if not bottleneck_patterns:
            bottleneck_patterns = await self._identify_bottleneck_patterns(matched_papers)
        
        # Create bottleneck objects
        for pattern in bottleneck_patterns:
            bottleneck = Bottleneck(
                field=field,
                description=pattern["description"],
                major_bottleneck=pattern["major_bottleneck"],
                confidence=pattern["confidence"],
                evidence_papers=pattern.get("evidence_papers", []),
                suggested_approaches=pattern.get("suggested_approaches", []),
            )
            bottlenecks.append(bottleneck)
            await event_bus.bottleneck_found(bottleneck)
        
        logger.info(
            "Bottleneck detection completed",
            field=field,
            bottlenecks_found=len(bottlenecks),
        )
        
        return bottlenecks
    
    async def _embed_query(self, query: str):
        from ..services.embeddings import embedding_service
        return await embedding_service.embed_text(query)
    
    async def _analyze_with_llm(
        self, papers: List[Dict[str, Any]], field: str
    ) -> List[Dict[str, Any]]:
        """Use LLM to identify bottleneck patterns from paper titles and abstracts."""
        if not papers:
            return []
        try:
            from ..services.llm import llm_service, LLMProviderUnavailableError
            paper_snippets = []
            for p in papers[:8]:
                payload = p.get("payload", {})
                title = payload.get("title", "")
                abstract = (payload.get("abstract") or "")[:600]
                if title:
                    paper_snippets.append(f"- Title: {title}\n  Abstract: {abstract}")
            if not paper_snippets:
                return []

            prompt = (
                f"Analyze these papers in '{field}' and identify genuine scientific bottlenecks reported in the abstracts.\n\n"
                f"Papers:\n" + "\n".join(paper_snippets) +
                '\n\nReturn ONLY a valid JSON array, no other text. Example: '
                '[{"description": "specific reported failure mode", "confidence": 0.75, "major_bottleneck": "name", '
                '"evidence_papers": ["exact title"], "suggested_approaches": ["a"]}]. [] if none.'
            )
            result = await llm_service.generate(
                prompt,
                system_prompt="You are a research analyst. Return ONLY valid JSON arrays grounded strictly in the abstracts.",
                temperature=0.2,
                max_tokens=2000,
            )
            import re as _re
            import json as _json
            cleaned = result.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[-1]
                cleaned = cleaned.rsplit("```", 1)[0]
            match = _re.search(r'\[.*\]', cleaned, _re.DOTALL)
            if not match:
                raise ValueError("No JSON array found in LLM response")
            parsed = _json.loads(match.group())
            if isinstance(parsed, list):
                for p in parsed:
                    if not p.get("evidence_papers"):
                        p["evidence_papers"] = [str(pp.get("id")) for pp in papers[:5]]
                    if "suggested_approaches" not in p:
                        p["suggested_approaches"] = ["Further investigation needed"]
                return parsed
        except Exception as e:
            logger.info("LLM bottleneck analysis skipped/unavailable; using extractive sentence fallback", error=str(e))
        return []
    
    async def _identify_bottleneck_patterns(
        self, papers: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Extract genuine limitation/bottleneck sentences directly from paper abstracts."""
        if not papers:
            return []

        import re as _re
        patterns = []
        
        bottleneck_keywords = {
            "bottleneck": 0.85,
            "limitation": 0.82,
            "barrier": 0.80,
            "obstacle": 0.80,
            "fails to": 0.78,
            "suffers from": 0.78,
            "degradation": 0.76,
            "constrained by": 0.75,
            "trade-off": 0.74,
            "challenge": 0.72,
            "insufficient": 0.72,
            "inadequate": 0.72,
            "difficulty": 0.68,
            "prohibitive": 0.76,
            "gap": 0.70,
            "lack of": 0.70,
            "unstable": 0.75,
            "barren plateau": 0.84,
            "decoherence": 0.84,
            "catastrophic forgetting": 0.84,
            "hallucination": 0.82,
        }
        overcome_markers = ("we overcome", "to overcome this", "which eliminates", "we solve", "mitigates this")

        for paper in papers:
            payload = paper.get("payload", {})
            abstract = (payload.get("abstract") or "").strip()
            title = (payload.get("title") or "Untitled Paper").strip()
            if not abstract:
                continue

            sentences = [s.strip() for s in _re.split(r'(?<=[.!?])\s+', abstract) if len(s.strip()) > 20]
            for sent in sentences:
                sl = sent.lower()
                # Do not report pure solution claims as residual bottlenecks
                if any(om in sl for om in overcome_markers) and not any(k in sl for k in ("however", "remains", "still")):
                    continue

                matched_kw = None
                best_conf = 0.0
                for keyword, conf in bottleneck_keywords.items():
                    if keyword in sl and conf > best_conf:
                        matched_kw = keyword
                        best_conf = conf

                if matched_kw:
                    patterns.append({
                        "description": f"[Extractive — '{title[:65]}'] {sent}",
                        "major_bottleneck": sent[:90] + ("..." if len(sent) > 90 else ""),
                        "confidence": round(best_conf, 2),
                        "evidence_papers": [str(paper.get("id") or title)],
                        "suggested_approaches": self._suggest_approaches(matched_kw),
                    })
                    break  # Top bottleneck sentence per paper
        
        return self._deduplicate_patterns(patterns)
    
    def _extract_bottleneck_context(self, text: str, keyword: str) -> str:
        """Extract context around a bottleneck keyword."""
        words = text.split()
        keyword_idx = None
        
        for i, word in enumerate(words):
            if keyword in word:
                keyword_idx = i
                break
        
        if keyword_idx is None:
            return f"General {keyword} identified"
        
        start = max(0, keyword_idx - 5)
        end = min(len(words), keyword_idx + 10)
        
        return " ".join(words[start:end])
    
    def _suggest_approaches(self, bottleneck_type: str) -> List[str]:
        """Suggest approaches based on bottleneck type."""
        approaches = {
            "challenge": [
                "Review existing solutions",
                "Consider alternative methodologies",
                "Collaborate with domain experts",
            ],
            "limitation": [
                "Identify root causes",
                "Propose technical improvements",
                "Seek interdisciplinary solutions",
            ],
            "barrier": [
                "Analyze barrier components",
                "Develop incremental solutions",
                "Consider novel approaches",
            ],
            "gap": [
                "Conduct literature review",
                "Identify missing research",
                "Propose new experiments",
            ],
        }
        
        return approaches.get(bottleneck_type, [
            "Further investigation needed",
            "Expert consultation recommended",
        ])
    
    def _deduplicate_patterns(self, patterns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Deduplicate similar bottleneck patterns."""
        seen = set()
        unique_patterns = []
        
        for pattern in patterns:
            key = pattern["major_bottleneck"][:50]
            if key not in seen:
                seen.add(key)
                unique_patterns.append(pattern)
        
        return sorted(unique_patterns, key=lambda x: x["confidence"], reverse=True)
    
    async def get_bottleneck_summary(self, field: str) -> Dict[str, Any]:
        """Get a summary of bottlenecks in a field."""
        bottlenecks = await self.detect_bottlenecks(field)
        
        return {
            "field": field,
            "total_bottlenecks": len(bottlenecks),
            "high_confidence": len([b for b in bottlenecks if b.confidence > 0.8]),
            "medium_confidence": len([b for b in bottlenecks if 0.5 < b.confidence <= 0.8]),
            "low_confidence": len([b for b in bottlenecks if b.confidence <= 0.5]),
            "top_bottlenecks": [
                {
                    "description": b.description,
                    "confidence": b.confidence,
                }
                for b in bottlenecks[:5]
            ],
        }
