"""Edge-case tests covering cloud deployment scenarios, connection fallbacks, and error boundaries."""

import pytest
import numpy as np
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport


@pytest.fixture
def mock_all_services():
    with patch('src.memory.episodic.AsyncQdrantClient') as mock_qdrant, \
         patch('src.memory.semantic.GraphDatabase.driver') as mock_neo4j, \
         patch('src.services.embeddings.SentenceTransformer', create=True) as mock_st:

        mock_qdrant_instance = MagicMock()
        mock_qdrant_instance.get_collections = AsyncMock(return_value=MagicMock(collections=[]))
        mock_qdrant_instance.search = AsyncMock(return_value=[])
        mock_qdrant.return_value = mock_qdrant_instance

        mock_neo4j_instance = MagicMock()
        mock_session = MagicMock()
        mock_session.run.return_value = MagicMock()
        mock_session.__enter__.return_value = mock_session
        mock_neo4j_instance.session.return_value = mock_session
        mock_neo4j.return_value = mock_neo4j_instance

        mock_model = MagicMock()
        mock_model.encode.return_value = np.zeros(384)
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
async def auth_headers():
    from src.database import db
    from src.auth.models import UserCreate, UserRole
    from src.auth.service import auth_service
    email = "edge-tester@example.com"
    existing = await db.get_user_by_email(email)
    if existing:
        user = await auth_service._row_to_user(existing)
    else:
        user = await auth_service.register(
            UserCreate(
                email=email,
                password="EdgePassword123!",
                name="Edge Tester",
                role=UserRole.RESEARCHER,
            )
        )
    tokens = await auth_service.create_tokens(user)
    return {"Authorization": f"Bearer {tokens.access_token}"}


class TestApiPrefixNormalization:
    @pytest.mark.asyncio
    async def test_api_prefix_routes_seamlessly(self, client):
        # Direct /health
        res1 = await client.get("/health")
        assert res1.status_code == 200

        # Proxied /api/health
        res2 = await client.get("/api/health")
        assert res2.status_code == 200
        assert res2.json()["status"] == "healthy"


class TestDatabaseAndMemoryEdgeCases:
    @pytest.mark.asyncio
    async def test_sqlite_ping(self):
        from src.database_sqlite import SQLiteBackend
        db_backend = SQLiteBackend(":memory:")
        await db_backend.connect()
        assert await db_backend.ping() is True
        await db_backend.close()

    @pytest.mark.asyncio
    async def test_postgres_ping_and_lazy_connection(self):
        from src.database_postgres import PostgresBackend
        pg = PostgresBackend("postgresql://test:test@localhost:5432/test")
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_conn.fetchval = AsyncMock(return_value=1)
        mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=None)
        pg._pool = mock_pool

        assert await pg.ping() is True
        mock_conn.fetchval.assert_called_with("SELECT 1")

    def test_qdrant_cloud_initialization(self):
        from src.config import settings
        from src.memory.episodic import EpisodicMemory
        with patch.object(settings, "QDRANT_URL", "https://xyz.aws.cloud.qdrant.io:6333"), \
             patch.object(settings, "QDRANT_API_KEY", "secret-key-123"), \
             patch("src.memory.episodic.AsyncQdrantClient") as mock_client:
            _ = EpisodicMemory()
            mock_client.assert_called_once_with(
                url="https://xyz.aws.cloud.qdrant.io:6333",
                api_key="secret-key-123",
                prefer_grpc=False,
            )


class TestRedisCloudConnection:
    @pytest.mark.asyncio
    async def test_rate_limiter_uses_redis_url(self):
        from src.config import settings
        from src.middleware.rate_limit import RateLimiter
        with patch.object(settings, "REDIS_URL", "rediss://default:pwd@upstash.io:6379"), \
             patch("redis.asyncio.from_url") as mock_from_url:
            mock_redis = MagicMock()
            mock_redis.ping = AsyncMock(return_value=True)
            mock_from_url.return_value = mock_redis
            limiter = RateLimiter()
            client = await limiter._ensure_redis()
            assert client is mock_redis
            mock_from_url.assert_called_once_with(
                "rediss://default:pwd@upstash.io:6379",
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )


class TestAuthValidationEdgeCases:
    @pytest.mark.asyncio
    async def test_auth_invalid_token_returns_401(self, client):
        from src.config import settings
        with patch.object(settings, "ENVIRONMENT", "production"):
            res = await client.get("/auth/me", headers={"Authorization": "Bearer malformed.fake.token"})
            assert res.status_code == 401

    @pytest.mark.asyncio
    async def test_auth_wrong_password_returns_401(self, client):
        res = await client.post("/auth/login", json={"email": "nonexistent@gsm-os.org", "password": "WrongPassword!"})
        assert res.status_code == 401

    @pytest.mark.asyncio
    async def test_require_role_forbids_unauthorized_tier(self, client, auth_headers):
        # Attempt to call an admin-only endpoint with researcher token
        res = await client.delete(
            "/admin/users/target@example.com",
            headers=auth_headers,
        )
        assert res.status_code == 403


class TestEngineRouteEdgeCases:
    @pytest.mark.asyncio
    async def test_gaps_analyze_empty_subject_returns_400(self, client, auth_headers):
        res = await client.post("/gaps/analyze", json={"subject": "   "}, headers=auth_headers)
        assert res.status_code == 400
        assert "empty" in res.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_gaps_status_nonexistent_task_returns_404(self, client, auth_headers):
        res = await client.get("/gaps/analyze/status/non-existent-uuid-1234", headers=auth_headers)
        assert res.status_code == 404

    @pytest.mark.asyncio
    async def test_publish_generate_empty_topic_returns_400(self, client, auth_headers):
        res = await client.post(
            "/papers/publish/generate",
            json={"topic": "", "gap": "some gap"},
            headers=auth_headers,
        )
        assert res.status_code == 400

    @pytest.mark.asyncio
    async def test_embed_texts_returns_numpy_arrays(self):
        from src.services.embeddings import EmbeddingService
        svc = EmbeddingService()
        vecs = await svc.embed_texts(["quantum physics", "superconducting qubits"])
        assert len(vecs) == 2
        assert isinstance(vecs[0], np.ndarray)
        assert vecs[0].shape == (384,)

    @pytest.mark.asyncio
    async def test_llm_groq_failover_to_openrouter(self):
        from src.services.llm import LLMService
        from src.config import settings
        svc = LLMService()
        svc._groq_client = None
        with patch.object(settings, "GROQ_API_KEY", None), \
             patch.object(settings, "OPENROUTER_API_KEY", "sk-or-test"), \
             patch.object(svc, "_chat_openrouter", new=AsyncMock(return_value="OpenRouter response")):
            res = await svc.chat([{"role": "user", "content": "hi"}])
            assert res == "OpenRouter response"
