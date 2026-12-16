import asyncio, uuid
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from tests.conftest import make_org, employee_headers


# ---------- 1. retrieval ----------
def test_retrieval_ranks_by_similarity_not_insertion_order(client, org):
    h = org["h"]
    cat = client.post("/api/categories/", headers=h, json={"name": "HR"}).json()["id"]
    paragraphs = [f"Office parking rule {i}. " + "parking filler " * 60 for i in range(8)]
    paragraphs.append("Annual leave is 24 days per year. " + "leave " * 60)
    r = client.post("/api/kb/upload", headers=h, data={"category_id": cat},
                    files={"file": ("handbook.txt", "\n\n".join(paragraphs), "text/plain")})
    assert r.status_code in (200, 201, 202), r.text
    r = client.post("/api/kb/chat", headers=h, json={"query": "annual leave?", "top_k": 3})
    assert r.status_code == 200, r.text
    assert any("24 days" in s for s in r.json()["sources"]), "the relevant chunk was not retrieved"


# ---------- 2. authentication and roles ----------
def test_chat_history_needs_login(client, org):
    assert client.get("/api/chat/", headers={"X-Tenant-ID": org["name"]}).status_code == 401


def test_platform_routes_need_platform_key(client, org):
    assert client.post("/api/admin/sync-tenants").status_code == 403
    assert client.post("/api/admin/sync-tenants", headers=org["h"]).status_code == 403  # tenant owner is not enough
    assert client.post("/api/admin/sync-tenants", headers={"X-Platform-Key": "platform-key-123"}).status_code == 200


def test_employee_cannot_use_admin_routes(client, org):
    e = employee_headers(client, org)
    assert client.post("/api/users/", headers=e, json={"name": "Evil", "email": "z@x.com",
            "password": "password123", "role": "ROLE_ADMIN"}).status_code == 403
    assert client.get("/api/users/", headers=e).status_code == 403
    assert client.post("/api/categories/", headers=e, json={"name": "X"}).status_code == 403
    assert client.get("/api/chat/", headers=e).status_code == 403


def test_users_cannot_read_each_others_chats(client, org):
    e = employee_headers(client, org)
    tab = client.post("/api/chat/tabs", headers=org["h"], json={"name": "owner chat"})
    assert tab.status_code in (200, 201), tab.text
    tab_id = tab.json()["id"]
    assert client.get(f"/api/chat/tabs/{tab_id}/messages", headers=org["h"]).status_code == 200
    assert client.get(f"/api/chat/tabs/{tab_id}/messages", headers=e).status_code == 404


def test_token_only_works_for_its_own_tenant(client, org, otps):
    other, _, r = make_org(client, otps)
    assert r.status_code == 200
    wrong = {**org["h"], "X-Tenant-ID": other}
    assert client.get("/api/users/", headers=wrong).status_code == 401


def test_deleted_user_loses_access_immediately(client, org):
    e = employee_headers(client, org)
    users = client.get("/api/users/", headers=org["h"]).json()
    emp = next(u for u in users if not u["is_owner"])
    assert client.delete(f"/api/users/{emp['id']}", headers=org["h"]).status_code in (200, 204)
    assert client.get("/api/users/me", headers=e).status_code == 401


def test_admin_cannot_edit_owner(client, org):
    users = client.get("/api/users/", headers=org["h"]).json()
    owner = next(u for u in users if u["is_owner"])
    r = client.post("/api/users/", headers=org["h"], json={"name": "Admin2", "email": f"a@{org['name']}.com",
            "password": "password123", "role": "ROLE_ADMIN"})
    assert r.status_code == 201
    login = client.post("/api/auth/login", headers={"X-Tenant-ID": org["name"]},
                        json={"email": f"a@{org['name']}.com", "password": "password123"})
    a = {"X-Tenant-ID": org["name"], "Authorization": "Bearer " + login.json()["data"]["token"]}
    assert client.put(f"/api/users/{owner['id']}", headers=a, json={"password": "hacked12345"}).status_code == 403


def test_organisation_needs_a_valid_otp(client, otps):
    name = "t" + uuid.uuid4().hex[:8]
    email = f"{name}@example.com"
    base = dict(email=email, org_name=name, name="Owner", subdomain=name, password="password123")
    assert client.post("/api/auth/create-organization", json=base).status_code == 422       # no otp field
    assert client.post("/api/auth/create-organization", json=base | {"otp": 123456}).status_code == 400  # never requested
    client.post("/api/auth/signup", params={"email": email})
    wrong = 100000 if otps[email] != 100000 else 100001
    assert client.post("/api/auth/create-organization", json=base | {"otp": wrong}).status_code == 400
    assert client.post("/api/auth/create-organization", json=base | {"otp": otps[email]}).status_code == 200
    # an OTP is single-use
    again = base | {"otp": otps[email], "subdomain": name + "x", "org_name": name + "x"}
    assert client.post("/api/auth/create-organization", json=again).status_code == 400


@pytest.mark.parametrize("bad", ['a"; DROP SCHEMA public; --', "has space", "x", "a/b"])
def test_subdomain_is_validated(client, otps, bad):
    _, _, r = make_org(client, otps, subdomain=bad)
    assert r.status_code == 422


# ---------- 3. no leaking of internals ----------
def test_500_does_not_leak_stack_trace(client):
    r = client.get("/_boom")
    assert r.status_code == 500
    assert "super-secret-internal-detail" not in r.text and "Traceback" not in r.text


def test_tokens_and_secret_are_not_printed(client, org, capsys):
    client.get("/api/users/me", headers=org["h"])
    out = capsys.readouterr().out
    assert "test-secret-key" not in out and org["h"]["Authorization"].split()[1] not in out


# ---------- 4. tenant scoping survives connection pooling ----------
def test_search_path_does_not_stick_to_pooled_connections(org):
    import os
    from api.db.tenant import use_schema
    async def run():
        eng = create_async_engine(os.environ["DATABASE_URL"], pool_size=1, max_overflow=0)
        Session = async_sessionmaker(eng, expire_on_commit=False)
        async with Session() as s:
            schema = (await s.execute(text("SELECT schema_name FROM public.organizations WHERE subdomain = :n"),
                                      {"n": org["name"]})).scalar_one()
            await s.rollback()
            await use_schema(s, schema)
            await s.execute(text("SELECT count(*) FROM users"))   # tenant table resolves
            await s.commit()
        async with Session() as s:                                 # same single pooled connection
            path = (await s.execute(text("SHOW search_path"))).scalar()
            with pytest.raises(Exception):
                await s.execute(text("SELECT count(*) FROM users"))  # must not see the tenant's table
        await eng.dispose()
        return schema, path
    schema, path = asyncio.run(run())
    assert schema not in path


# ---------- 5. middleware order ----------
def test_unknown_tenant_404_has_cors_headers(client):
    r = client.get("/api/users/", headers={"X-Tenant-ID": "does-not-exist",
                                           "Origin": "http://localhost:3000"})
    assert r.status_code == 404
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
