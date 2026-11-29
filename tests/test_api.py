import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport


@pytest.fixture
def mock_all_services():
    """Mock all external service dependencies cleanly regardless of import order."""
    with patch('src.memory.episodic.AsyncQdrantClient') as mock_qdrant, \
         patch('src.memory.semantic.GraphDatabase.driver') as mock_neo4j, \
         patch('src.services.embeddings.SentenceTransformer', create=True) as mock_st:

        mock_qdrant_instance = MagicMock()
        mock_qdrant_instance.get_collections = AsyncMock(return_value=MagicMock(collections=[]))
        mock_qdrant_instance.search = AsyncMock(return_value=[])
        mock_qdrant_instance.scroll = AsyncMock(return_value=([], None))
        mock_qdrant.return_value = mock_qdrant_instance

        mock_record = MagicMock()
        mock_record.__getitem__.side_effect = lambda k: 0

        mock_result = MagicMock()
        mock_result.single.return_value = mock_record

        mock_neo4j_instance = MagicMock()
        mock_session = MagicMock()
        mock_session.run.return_value = mock_result
        mock_session.__enter__.return_value = mock_session
        mock_neo4j_instance.session.return_value = mock_session
        mock_neo4j.return_value = mock_neo4j_instance

        mock_model = MagicMock()
        mock_model.encode.return_value = __import__('numpy').zeros(384)
        mock_st.return_value = mock_model

        yield


@pytest.fixture
async def client(mock_all_services):
    from src.api.main import app, rate_limiter
    rate_limiter._local_buckets.clear()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_headers(client):
    from src.database import db
    from src.auth.models import UserCreate, UserRole
    from src.auth.service import auth_service
    email = "api-tester@example.com"
    existing = await db.get_user_by_email(email)
    if existing:
        user = await auth_service._row_to_user(existing)
    else:
        user = await auth_service.register(
            UserCreate(
                email=email,
                password="ApiTestPassword123!",
                name="API Tester",
                role=UserRole.RESEARCHER,
            )
        )
    tokens = await auth_service.create_tokens(user)
    return {"Authorization": f"Bearer {tokens.access_token}"}


class TestAPI:
    @pytest.mark.asyncio
    async def test_root(self, client):
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "GSM-OS"
        assert data["status"] == "running"

    @pytest.mark.asyncio
    async def test_health(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_readiness_fails_honestly_when_stores_down(self, client):
        from src.api.main import episodic_memory, semantic_memory
        with patch.object(episodic_memory, "ping", side_effect=ConnectionError("Qdrant down")), \
             patch.object(semantic_memory, "ping", side_effect=ConnectionError("Neo4j down")):
            response = await client.get("/health/readiness")
            assert response.status_code == 503
            data = response.json()
            assert data["status"] == "not_ready"
            assert data["checks"]["qdrant"].startswith("down")
            assert data["checks"]["neo4j"].startswith("down")

    @pytest.mark.asyncio
    async def test_readiness_ready_when_stores_up(self, client):
        from src.api.main import episodic_memory, semantic_memory
        with patch.object(episodic_memory, "ping", new=AsyncMock(return_value=True)), \
             patch.object(semantic_memory, "ping", new=AsyncMock(return_value=True)):
            response = await client.get("/health/readiness")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ready"
            assert data["checks"]["qdrant"] == "up"
            assert data["checks"]["neo4j"] == "up"

    @pytest.mark.asyncio
    async def test_protected_routes_require_auth_in_production(self, client):
        from src.config import settings
        with patch.object(settings, "ENVIRONMENT", "production"):
            for method, path, body in [
                ("POST", "/llm/generate", {"prompt": "test"}),
                ("POST", "/gaps/analyze", {"subject": "Quantum Computing"}),
                ("POST", "/bottlenecks/detect", {"field": "AI/ML"}),
                ("POST", "/hypotheses/generate", {"num_hypotheses": 2}),
                ("POST", "/search/papers", {"query": "quantum"}),
            ]:
                resp = await client.request(method, path, json=body)
                assert resp.status_code == 401, f"Expected 401 on {path}, got {resp.status_code}"

    @pytest.mark.asyncio
    async def test_llm_generate_fails_honestly_without_live_key(self, client, auth_headers):
        from src.services.llm import llm_service, LLMProviderUnavailableError
        with patch.object(
            llm_service,
            "generate_with_metadata",
            new=AsyncMock(side_effect=LLMProviderUnavailableError("No LLM configured")),
        ):
            resp = await client.post(
                "/llm/generate",
                json={"prompt": "Identify bottlenecks"},
                headers=auth_headers,
            )
            assert resp.status_code == 503

    @pytest.mark.asyncio
    async def test_register_cannot_escalate_to_admin(self, client):
        from src.database import db
        email = "escalate-check@example.com"
        await db._execute("DELETE FROM users WHERE email = ?", (email,))
        resp = await client.post(
            "/auth/register",
            json={
                "email": email,
                "password": "StrongPassword123!",
                "name": "Regular User",
                "role": "admin",
            },
        )
        assert resp.status_code == 200
        created = await db.get_user_by_email(email)
        assert created is not None
        assert created["role"] != "admin"
        await db._execute("DELETE FROM users WHERE email = ?", (email,))

    @pytest.mark.asyncio
    async def test_search_similar_empty(self, client, auth_headers):
        response = await client.post(
            "/search/similar",
            json={"query": "test query", "limit": 5},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "results" in data

    @pytest.mark.asyncio
    async def test_memory_statistics(self, client):
        response = await client.get("/memory/statistics")
        assert response.status_code == 200
        data = response.json()
        assert "episodic" in data
        assert "semantic" in data

    @pytest.mark.asyncio
    async def test_graph_health(self, client):
        response = await client.get("/graph/health")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_hypothesis_generation(self, client, auth_headers):
        response = await client.post(
            "/hypotheses/generate",
            json={"num_hypotheses": 3},
            headers=auth_headers,
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_get_contradiction_summary(self, client):
        response = await client.get("/contradictions/summary")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_bottleneck_summary(self, client):
        response = await client.get("/bottlenecks/summary/Cancer")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_graph_missing_links(self, client):
        response = await client.get("/graph/missing-links")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_graph_clusters(self, client):
        response = await client.get("/graph/clusters/emerging")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_graph_visualize(self, client):
        response = await client.get("/graph/visualize/CRISPR", params={"depth": 2})
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_async_gap_analysis_dispatch_and_status(self, client, auth_headers):
        # 1. Dispatch async gap analysis
        dispatch_resp = await client.post(
            "/gaps/analyze/async",
            json={"subject": "Quantum Error Correction", "max_papers": 3},
            headers=auth_headers,
        )
        assert dispatch_resp.status_code == 200
        dispatch_data = dispatch_resp.json()
        assert "task_id" in dispatch_data
        assert dispatch_data["status"] == "queued"

        task_id = dispatch_data["task_id"]

        # 2. Query status endpoint
        status_resp = await client.get(
            f"/gaps/analyze/status/{task_id}",
            headers=auth_headers,
        )
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        assert status_data["task_id"] == task_id
        assert status_data["status"] in ("queued", "processing", "completed")
        assert "percent" in status_data
        assert "stage" in status_data
