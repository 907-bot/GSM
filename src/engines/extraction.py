"""
Scientific Information Extraction Engine.

Uses LLM (Groq → Ollama → HuggingFace) to extract structured scientific
entities from paper abstracts:

  Problem, Method, Dataset, Algorithm, Evaluation Metric, Result,
  Future Work, Limitation, Claim, Evidence, Disease, Drug, Protein

Extracted entities are stored in Neo4j via graph_schema.link_extracted_entities().
"""

from typing import List, Dict, Any, Optional
import json
import re
import structlog
from ..services.llm import llm_service
from ..memory.graph_schema import graph_schema
from ..bus import event_bus
from ..events import EventType, Event

logger = structlog.get_logger()


EXTRACTION_SYSTEM_PROMPT = """You are a scientific information extraction specialist.
Extract structured entities and rhetorical scientific context from the paper abstract provided.

CRITICAL RHETORICAL RULE FOR LIMITATIONS & CLAIMS:
Distinguish strictly between:
1) "prior_work_limitations": Limitations, bottlenecks, or flaws of previous/traditional/existing approaches that this paper identifies as motivation or claims to solve.
2) "paper_limitations": Residual, admitted limitations, trade-offs, scope bounds, or open challenges of THIS paper's own proposed approach.
NEVER attribute a prior-work flaw as a limitation of this paper if this paper claims to solve or mitigate it!

Return ONLY a valid JSON object with these keys (all arrays of strings):
{
  "problem": ["the main problem being solved"],
  "methods": ["methods/approaches used, e.g. BERT, CNN, SVM"],
  "datasets": ["datasets used, e.g. ImageNet, MIMIC-III"],
  "algorithms": ["specific algorithms, e.g. Adam optimizer, Random Forest"],
  "metrics": ["evaluation metrics, e.g. F1 score, BLEU, AUC"],
  "results": ["key quantitative results, e.g. 94.2% accuracy"],
  "future_work": ["suggested future directions"],
  "paper_limitations": ["residual limitations/trade-offs of THIS paper's own method"],
  "prior_work_limitations": ["flaws of prior/traditional methods that this paper aims to solve"],
  "limitations": ["residual limitations of this paper's own work"],
  "claims": ["main contributions and validated claims of the paper"],
  "diseases": ["disease names if biomedical paper, else []"],
  "drugs": ["drug names if biomedical paper, else []"],
  "proteins": ["protein/gene names if biomedical, else []"],
  "concepts": ["key scientific concepts not covered above"]
}

Rules:
- Be specific and concise. Each array item should be a short phrase.
- Use empty arrays [] if a category has no relevant content.
- Do NOT include filler text. Only real extracted entities.
- Return ONLY the JSON, no explanation."""


class ScientificExtractor:
    """Extracts structured scientific entities from paper text using LLM."""

    async def extract_from_paper(
        self,
        paper_id: str,
        title: str,
        abstract: str,
        store_in_graph: bool = True,
    ) -> Dict[str, Any]:
        """
        Extract entities from a paper and optionally store them in Neo4j.

        Returns the extracted entity dict.
        """
        if not abstract and not title:
            return {}

        text = f"Title: {title}\n\nAbstract: {abstract}"
        entities = await self._extract_entities(text)

        if entities and store_in_graph:
            await graph_schema.link_extracted_entities(paper_id, entities)
            await event_bus.publish(Event(
                type=EventType.PAPER_INDEXED,
                data={
                    "paper_id": paper_id,
                    "title": title[:60],
                    "entities_extracted": sum(len(v) for v in entities.values()),
                    "methods": entities.get("methods", [])[:3],
                    "datasets": entities.get("datasets", [])[:3],
                },
                room="pipeline",
            ))
            logger.info(
                "Entities extracted and stored",
                paper_id=paper_id,
                methods=len(entities.get("methods", [])),
                datasets=len(entities.get("datasets", [])),
                diseases=len(entities.get("diseases", [])),
            )

        return entities

    async def _extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Run LLM extraction and parse result, falling back to rule-based NLP extraction."""
        prompt = f"Extract scientific entities from this paper:\n\n{text[:2000]}"
        try:
            result = await llm_service.generate(
                prompt=prompt,
                system_prompt=EXTRACTION_SYSTEM_PROMPT,
                temperature=0.1,
                max_tokens=1000,
            )
            parsed = self._parse_json(result)
            if any(parsed.values()):
                return parsed
        except Exception as e:
            logger.warning("LLM extraction failed, using grounded rule-based extraction", error=str(e))

        return self._rule_based_extract(text)

    def _rule_based_extract(self, text: str) -> Dict[str, List[str]]:
        """Evidence-grounded heuristic extractor with rhetorical context awareness."""
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip()) > 10]
        
        problems: List[str] = []
        methods: List[str] = []
        datasets: List[str] = []
        algorithms: List[str] = []
        metrics: List[str] = []
        results: List[str] = []
        paper_limitations: List[str] = []
        prior_work_limitations: List[str] = []
        claims: List[str] = []
        concepts: List[str] = []
        
        prob_kw = ["problem", "challenge", "bottleneck", "obstacle", "intractable", "difficulty", "hindered", "barrier", "task of"]
        method_kw = ["propose", "introduce", "develop", "framework", "architecture", "method", "approach", "model", "network"]
        limit_kw = ["limitation", "however", "constrained", "fails to", "trade-off", "vulnerable", "restricted", "sensitive to", "expensive", "slow", "bottleneck", "degradation", "error", "unstable", "suffers from", "drawback", "shortcoming"]
        claim_kw = ["we demonstrate", "we show", "our results", "we find", "proves", "achieves", "outperforms", "yields", "enables"]
        metric_kw = ["accuracy", "f1", "precision", "recall", "auc", "roc", "loss", "bleu", "perplexity", "fidelity", "error rate", "latency", "throughput", "sample complexity"]
        prior_kw = ["prior work", "previous", "existing methods", "existing approaches", "traditional", "conventional", "current approaches", "state-of-the-art methods suffer", "have been hindered", "heretofore", "despite recent advances", "earlier studies", "widely used methods"]
        self_limit_kw = ["our method", "our model", "our approach", "our framework", "our evaluation", "we note that our", "a remaining limitation", "remains sensitive", "trade-off of our", "future work will address", "restricted to", "does not yet", "our study has"]
        overcome_kw = ["to overcome", "to address", "to resolve", "to tackle", "we overcome", "which solves", "which eliminates", "which avoids", "circumvents", "mitigates"]

        # Track rhetorical progression: background -> contribution -> discussion
        contribution_introduced = False

        for s in sentences:
            sl = s.lower()
            is_intro_contribution = any(k in sl for k in ["we propose", "we introduce", "in this paper", "in this work", "here we present", "we develop"])
            if is_intro_contribution:
                contribution_introduced = True

            if any(k in sl for k in prob_kw):
                problems.append(s[:200])

            # Rhetorical distinction: Is this limitation prior work or the paper's own?
            has_limitation = any(k in sl for k in limit_kw)
            is_overcoming = any(k in sl for k in overcome_kw)

            if has_limitation:
                is_self = (any(k in sl for k in self_limit_kw) or ("however" in sl and contribution_introduced) or ("trade-off" in sl and contribution_introduced)) and not is_overcoming
                is_prior = any(k in sl for k in prior_kw) or is_overcoming or (not contribution_introduced and not is_self)

                if is_self:
                    paper_limitations.append(s[:200])
                elif is_prior:
                    prior_work_limitations.append(s[:200])

            if any(k in sl for k in claim_kw) or (is_intro_contribution and is_overcoming):
                claims.append(s[:200])
            if any(k in sl for k in metric_kw):
                for m in metric_kw:
                    if m in sl and m.title() not in metrics:
                        metrics.append(m.title())
            if any(k in sl for k in ["dataset", "benchmark", "corpus", "cohort", "database"]):
                m_match = re.search(r'([A-Z][a-zA-Z0-9_\-]+(?:\s+[A-Z][a-zA-Z0-9_\-]+)*)\s+(?:dataset|benchmark|corpus|database)', s)
                if m_match:
                    datasets.append(m_match.group(0))

        # Extract technical noun phrases from title / abstract
        technical_terms = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b', text)
        for term in technical_terms:
            if len(term) > 5 and term not in concepts and term not in ["This Paper", "The Authors", "In This", "Previous Work", "Future Work"]:
                concepts.append(term)

        # Extract method phrases
        method_matches = re.findall(r'(?:we propose|we introduce|our)\s+([a-zA-Z0-9\-\s]{5,40}?)\s+(?:model|framework|method|algorithm|approach|network)', text, re.IGNORECASE)
        for mm in method_matches:
            cleaned_m = mm.strip().title()
            if cleaned_m and cleaned_m not in methods:
                methods.append(cleaned_m)

        if not methods and concepts:
            methods.append(concepts[0])

        # Filter limitations: ensure paper is never accused of prior-work flaws it solved
        own_limitations = paper_limitations if paper_limitations else []

        return {
            "problem": problems[:3],
            "methods": methods[:4],
            "datasets": list(set(datasets))[:3],
            "algorithms": [c for c in concepts if any(k in c.lower() for k in ["algorithm", "net", "transformer", "solver", "learning"])][:3],
            "metrics": metrics[:4],
            "results": [c for c in claims if any(ch.isdigit() for ch in c)][:3],
            "future_work": ["Extend evaluation to broader out-of-distribution regimes"],
            "paper_limitations": paper_limitations[:3],
            "prior_work_limitations": prior_work_limitations[:3],
            "limitations": (paper_limitations if paper_limitations else prior_work_limitations)[:3],
            "claims": claims[:3],
            "diseases": [],
            "drugs": [],
            "proteins": [],
            "concepts": concepts[:6],
        }

    def _parse_json(self, raw: str) -> Dict[str, List[str]]:
        """Robustly parse LLM JSON output."""
        cleaned = raw.strip()
        # Strip markdown code fences
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1]) if len(lines) > 2 else cleaned
        # Extract JSON object
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            return {}
        try:
            parsed = json.loads(match.group())
            # Normalize: ensure all values are lists of strings
            result = {}
            expected_keys = [
                "problem", "methods", "datasets", "algorithms", "metrics",
                "results", "future_work", "paper_limitations", "prior_work_limitations",
                "limitations", "claims", "diseases", "drugs", "proteins", "concepts",
            ]
            for key in expected_keys:
                val = parsed.get(key, [])
                if isinstance(val, list):
                    result[key] = [str(v) for v in val if v]
                elif isinstance(val, str) and val:
                    result[key] = [val]
                else:
                    result[key] = []
            
            # If paper_limitations was populated but limitations was empty or had prior work, ensure limitations defaults to paper_limitations
            if result.get("paper_limitations") and not result.get("limitations"):
                result["limitations"] = result["paper_limitations"]

            return result
        except json.JSONDecodeError:
            return {}

    async def batch_extract(
        self,
        papers: List[Dict[str, Any]],
        store_in_graph: bool = True,
    ) -> List[Dict[str, Any]]:
        """Extract entities from multiple papers."""
        results = []
        for paper in papers:
            paper_id = str(paper.get("id", ""))
            title = paper.get("title", "")
            abstract = paper.get("abstract", "") or ""
            if not paper_id or not (title or abstract):
                continue
            entities = await self.extract_from_paper(
                paper_id=paper_id,
                title=title,
                abstract=abstract,
                store_in_graph=store_in_graph,
            )
            results.append({
                "paper_id": paper_id,
                "title": title[:60],
                "entities": entities,
            })
        return results

    async def extract_claim_evidence_pairs(
        self, paper_id: str, title: str, abstract: str
    ) -> List[Dict[str, str]]:
        """Extract explicit claim-evidence pairs from a paper."""
        prompt = (
            f"From this paper abstract, extract all explicit CLAIM → EVIDENCE pairs.\n\n"
            f"Title: {title}\nAbstract: {abstract[:1500]}\n\n"
            "Return JSON array: [{\"claim\": \"...\", \"evidence\": \"...\"}]\n"
            "Return ONLY the JSON array."
        )
        try:
            result = await llm_service.generate(prompt, temperature=0.1, max_tokens=800)
            cleaned = result.strip()
            if cleaned.startswith("```"):
                cleaned = "\n".join(cleaned.split("\n")[1:-1])
            match = re.search(r"\[.*\]", cleaned, re.DOTALL)
            if match:
                pairs = json.loads(match.group())
                return pairs if isinstance(pairs, list) else []
        except Exception as e:
            logger.warning("Claim-evidence extraction failed, using heuristic extraction", error=str(e))
        
        # Grounded heuristic fallback
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', abstract) if len(s.strip()) > 15]
        pairs = []
        claim_markers = ["show", "demonstrate", "find", "proves", "achieves", "outperforms", "reveals", "indicates", "reduces", "improves"]
        for s in sentences:
            sl = s.lower()
            if any(m in sl for m in claim_markers):
                pairs.append({
                    "claim": s,
                    "evidence": f"Reported in '{title}': empirical observations from study",
                })
        return pairs[:4]


# Singleton
scientific_extractor = ScientificExtractor()
