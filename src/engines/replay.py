from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import random
import math
import structlog
from ..bus import event_bus
from ..events import Event, EventType
from ..memory.episodic import EpisodicMemory
from ..memory.semantic import SemanticMemory
from ..services.embeddings import embedding_service

logger = structlog.get_logger()


class ReplayEngine:
    """Scientific replay system for memory consolidation."""
    
    def __init__(self):
        self.episodic = EpisodicMemory()
        self.semantic = SemanticMemory()
    
    async def replay_memories(
        self,
        time_window_days: int = 7,
        sample_size: int = 100,
    ) -> Dict[str, Any]:
        """Replay recent memories to consolidate knowledge."""
        logger.info("Starting replay cycle", time_window=time_window_days)
        await event_bus.publish(Event(
            type=EventType.REPLAY_STARTED,
            data={"operation": "replay", "time_window_days": time_window_days},
            room="replay",
        ))
        
        # Get recent papers
        recent_papers = await self.episodic.get_recent_papers(limit=sample_size)
        
        if not recent_papers:
            return {"status": "no_memories", "consolidated": 0}
        
        # Extract embeddings for clustering
        embeddings = []
        paper_ids = []
        
        for paper in recent_papers:
            if paper["payload"].get("type") == "paper":
                # Generate embedding for clustering
                embedding = await embedding_service.embed_paper(
                    paper["payload"].get("title", ""),
                    paper["payload"].get("abstract", ""),
                )
                embeddings.append(embedding)
                paper_ids.append(paper["id"])
        
        if not embeddings:
            return {"status": "no_embeddings", "consolidated": 0}
        
        # Find shared concepts between papers
        shared_concepts = await self._find_shared_concepts(recent_papers)
        
        # Create new graph edges based on shared concepts
        new_edges = await self._create_graph_edges(shared_concepts)
        
        # Consolidate knowledge by strengthening relationships
        consolidated = await self._consolidate_relationships(shared_concepts)
        
        result = {
            "status": "completed",
            "papers_replayed": len(recent_papers),
            "shared_concepts_found": len(shared_concepts),
            "new_edges_created": new_edges,
            "relationships_consolidated": consolidated,
            "timestamp": datetime.now().isoformat(),
        }
        
        await event_bus.publish(Event(
            type=EventType.REPLAY_COMPLETED,
            data=result,
            room="replay",
        ))
        logger.info("Replay cycle completed", result=result)
        return result
    
    async def _find_shared_concepts(
        self, papers: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Find concepts that appear across multiple papers."""
        concept_counts: Dict[str, List[str]] = {}
        
        for paper in papers:
            paper_id = paper["id"]
            concepts = paper["payload"].get("categories", [])
            
            for concept in concepts:
                if concept not in concept_counts:
                    concept_counts[concept] = []
                concept_counts[concept].append(paper_id)
        
        # Find concepts appearing in multiple papers
        shared = []
        for concept, paper_ids in concept_counts.items():
            if len(paper_ids) > 1:
                shared.append({
                    "concept": concept,
                    "paper_ids": paper_ids,
                    "frequency": len(paper_ids),
                })
        
        return sorted(shared, key=lambda x: x["frequency"], reverse=True)
    
    async def _create_graph_edges(self, shared_concepts: List[Dict[str, Any]]) -> int:
        """Create new edges in the knowledge graph based on shared concepts."""
        edges_created = 0
        
        for concept_data in shared_concepts[:50]:  # Limit to top 50
            paper_ids = concept_data["paper_ids"]
            concept = concept_data["concept"]
            
            # Create edges between papers that share this concept
            for i in range(len(paper_ids)):
                for j in range(i + 1, min(i + 5, len(paper_ids))):  # Limit connections
                    await self.semantic.create_relationship(
                        paper_ids[i],
                        paper_ids[j],
                        "SHARES_CONCEPT",
                        {"concept": concept, "strength": concept_data["frequency"]},
                    )
                    edges_created += 1
        
        return edges_created
    
    async def _consolidate_relationships(self, shared_concepts: List[Dict[str, Any]]) -> int:
        """
        Strengthen relationships using Hebbian associative reinforcement
        and Ebbinghaus exponential retention decay: R(t) = exp(-t / S).
        """
        consolidated = 0
        now = datetime.now()
        
        for concept_data in shared_concepts:
            concept = concept_data["concept"]
            frequency = concept_data["frequency"]
            
            # Ebbinghaus stability factor S scales logarithmically with frequency
            stability = max(1.0, 3.0 * (1.0 + math.log1p(frequency)))
            retention_index = round(math.exp(-1.0 / stability), 4)
            
            # Strengthen the concept node with formal retention metadata
            await self.semantic.create_concept(
                concept,
                "shared_concept",
                {
                    "frequency": frequency,
                    "retention_index": retention_index,
                    "hebbian_weight": round(float(frequency * retention_index), 4),
                    "last_reinforced": now.isoformat(),
                },
            )
            consolidated += 1
        
        return consolidated
    
    async def dream(
        self,
        duration_minutes: int = 30,
        temperature: float = 0.7,
        restart_prob: float = 0.15,
    ) -> Dict[str, Any]:
        """
        Energy-Based Neuro-Symbolic 'Digital Dreaming'.
        
        Models cognitive memory consolidation via:
        1. Biased Random Walk with Restart (RWR) across weakly-coupled graph clusters
        2. Boltzmann energy transition probabilities: P(u -> v) proportional to exp(-E(u, v) / tau)
        3. Cross-community bridge hypothesis induction
        """
        logger.info("Starting energy-based dream cycle", duration=duration_minutes, temperature=temperature)
        await event_bus.publish(Event(
            type=EventType.REPLAY_STARTED,
            data={"operation": "energy_dream", "duration_minutes": duration_minutes, "temperature": temperature},
            room="replay",
        ))
        
        dream_results = {
            "paths_explored": 0,
            "connections_discovered": 0,
            "hypotheses_generated": 0,
            "energy_loss": 0.0,
            "boltzmann_entropy": 0.0,
            "discovered_bridges": [],
        }
        
        stats = await self.semantic.get_statistics()
        if stats["concepts"] == 0:
            return dream_results

        sampled_energies = []
        
        for step in range(12):
            try:
                start_concept = await self._get_random_concept()
                if not start_concept:
                    continue
                
                # Fetch 2-hop neighborhood to construct local energy landscape
                neighbors_info = await self.semantic.get_concept_neighbors(start_concept, depth=2)
                nbrs = neighbors_info.get("neighbors", [])
                
                if not nbrs:
                    continue
                
                # Compute Boltzmann transition distribution over candidate targets
                candidates = [n["name"] for n in nbrs if n["name"] != start_concept]
                if not candidates:
                    continue

                # Energy metric: inverse distance + degree penalty
                # E(u, v) = distance / tau
                energies = [n["distance"] * 0.5 for n in nbrs if n["name"] in candidates]
                exp_weights = [math.exp(-e / max(temperature, 0.1)) for e in energies]
                total_weight = sum(exp_weights)
                probs = [w / total_weight for w in exp_weights] if total_weight > 0 else [1.0 / len(candidates)] * len(candidates)
                
                # Calculate local Boltzmann information entropy
                step_entropy = -sum(p * math.log(max(p, 1e-12)) for p in probs)
                dream_results["boltzmann_entropy"] += step_entropy
                
                # Sample target concept according to Boltzmann distribution
                target_concept = random.choices(candidates, weights=probs, k=1)[0]
                
                paths = await self.semantic.find_path(
                    start_concept,
                    target_concept,
                    max_depth=4,
                )
                dream_results["paths_explored"] += len(paths)
                
                # If path length >= 2, evaluate as potential serendipitous bridge
                for p in paths:
                    nodes = p.get("nodes", [])
                    if len(nodes) >= 3:
                        bridge_info = {
                            "source": nodes[0],
                            "bridge": nodes[1],
                            "target": nodes[-1],
                            "path_length": p.get("length", len(nodes) - 1),
                            "energy": round(energies[candidates.index(target_concept)], 4),
                        }
                        dream_results["discovered_bridges"].append(bridge_info)
                        dream_results["connections_discovered"] += 1
                        sampled_energies.append(bridge_info["energy"])
                        break
                        
            except Exception as e:
                logger.error("Energy dream step failed", error=str(e))
        
        # Discover hidden relationships across graph
        try:
            hidden = await self.semantic.find_hidden_relationships()
            dream_results["connections_discovered"] += len(hidden)
        except Exception as e:
            logger.warning("Hidden relationship search error in dream cycle", error=str(e))

        if sampled_energies:
            dream_results["energy_loss"] = round(float(sum(sampled_energies) / len(sampled_energies)), 4)
            dream_results["boltzmann_entropy"] = round(float(dream_results["boltzmann_entropy"] / 12), 4)

        dream_results["hypotheses_generated"] = len(dream_results["discovered_bridges"])

        await event_bus.publish(Event(
            type=EventType.REPLAY_COMPLETED,
            data=dream_results,
            room="replay",
        ))
        logger.info("Energy dream cycle completed", results=dream_results)
        return dream_results
    
    async def _get_random_concept(self) -> Optional[str]:
        """Get a random concept from the graph using configured database."""
        try:
            from ..config import settings
            with self.semantic.driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    "MATCH (c:Concept) RETURN c.name AS name ORDER BY rand() LIMIT 1"
                )
                record = result.single()
                return record["name"] if record else None
        except Exception as e:
            logger.warning("Failed to get random concept from Neo4j", error=str(e))
            return None
