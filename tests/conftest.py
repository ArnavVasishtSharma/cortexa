"""Tests need a PostgreSQL with the pgvector extension, e.g.:
    DATABASE_URL=postgresql+asyncpg://postgres:pw@localhost/cx pytest
Fake embeddings and a fake LLM are used, so no API keys or network are needed."""
import os, uuid
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-that-is-at-least-32-bytes-long")
os.environ.setdefault("GOOGLE_API_KEY", "fake")
os.environ.setdefault("OPENAI_API_KEY", "fake")
os.environ["PLATFORM_ADMIN_KEY"] = "platform-key-123"
assert os.getenv("DATABASE_URL"), "set DATABASE_URL to a PostgreSQL database with pgvector"

import pytest
from fastapi.testclient import TestClient

import api.services.auth_service as auth_service
from api.services.llm_service import LLMService
from api.services.rag_service import RAGService

DIM = 768
TOPICS = ["leave", "parking", "salary"]


def fake_vector(text: str):
    v = [0.0] * DIM
    for i, t in enumerate(TOPICS):
        v[i] = float(text.lower().count(t))
    v[DIM - 1] = 0.01  # avoid an all-zero vector
    return v


class FakeEmbeddings:
    async def aembed_documents(self, texts): return [fake_vector(t) for t in texts]
    async def aembed_query(self, text): return fake_vector(text)


@pytest.fixture(scope="session")
def client():
    import api.main as main
    RAGService.embeddings = property(lambda self: FakeEmbeddings())

    async def fake_generate(self, query, retrieved, history=None): return "fake answer"
    LLMService.generate_response = fake_generate

    @main.app.get("/_boom")
    async def boom(): raise RuntimeError("super-secret-internal-detail")

    with TestClient(main.app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture(scope="session")
def otps():
    """Capture OTPs instead of sending email."""
    sent = {}
    async def fake_send(email, otp): sent[email] = otp
    auth_service.send_email = fake_send
    return sent


def make_org(client, otps, name=None, **overrides):
    name = name or "t" + uuid.uuid4().hex[:8]
    email = f"{name}@example.com"
    assert client.post("/api/auth/signup", params={"email": email}).status_code == 200
    body = dict(email=email, org_name=name, name="Owner", subdomain=name,
                password="password123", otp=otps[email]) | overrides
    r = client.post("/api/auth/create-organization", json=body)
    return name, email, r


@pytest.fixture()
def org(client, otps):
    name, email, r = make_org(client, otps)
    assert r.status_code == 200, r.text
    return {"name": name, "email": email, "h": {"X-Tenant-ID": name,
            "Authorization": "Bearer " + r.json()["data"]["token"]}}


def employee_headers(client, org):
    r = client.post("/api/users/", headers=org["h"], json={
        "name": "Employee", "email": f"e@{org['name']}.com", "password": "password123"})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", headers={"X-Tenant-ID": org["name"]},
                    json={"email": f"e@{org['name']}.com", "password": "password123"})
    return {"X-Tenant-ID": org["name"], "Authorization": "Bearer " + r.json()["data"]["token"]}
