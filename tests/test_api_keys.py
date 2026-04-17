from __future__ import annotations

import pytest
from httpx import AsyncClient


async def _register(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/v1/auth/register", json={"email": email, "password": "supersecret123"}
    )
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_api_key_crud(client: AsyncClient) -> None:
    token = await _register(client, "keys@example.com")
    auth = {"Authorization": f"Bearer {token}"}

    res = await client.post("/v1/api-keys", json={"name": "prod"}, headers=auth)
    assert res.status_code == 201
    created = res.json()
    assert created["key"].startswith("tsk_")
    key_id = created["id"]
    full_key = created["key"]

    # List
    res = await client.get("/v1/api-keys", headers=auth)
    assert res.status_code == 200
    assert len(res.json()) == 1
    assert "key" not in res.json()[0]

    # Use the key to authenticate
    res = await client.get("/v1/users/me", headers={"X-API-Key": full_key})
    assert res.status_code == 200

    # Revoke
    res = await client.delete(f"/v1/api-keys/{key_id}", headers=auth)
    assert res.status_code == 204

    # Revoked key should no longer authenticate
    res = await client.get("/v1/users/me", headers={"X-API-Key": full_key})
    assert res.status_code == 401
