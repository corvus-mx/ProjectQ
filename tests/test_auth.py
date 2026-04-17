from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_and_login(client: AsyncClient) -> None:
    res = await client.post(
        "/v1/auth/register",
        json={"email": "alice@example.com", "password": "supersecret123", "full_name": "Alice"},
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    assert token

    res = await client.post(
        "/v1/auth/login",
        json={"email": "alice@example.com", "password": "supersecret123"},
    )
    assert res.status_code == 200
    assert res.json()["access_token"]

    res = await client.post(
        "/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrong"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient) -> None:
    payload = {"email": "bob@example.com", "password": "supersecret123"}
    assert (await client.post("/v1/auth/register", json=payload)).status_code == 201
    res = await client.post("/v1/auth/register", json=payload)
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_me_requires_auth(client: AsyncClient) -> None:
    assert (await client.get("/v1/users/me")).status_code == 401


@pytest.mark.asyncio
async def test_me_returns_profile(client: AsyncClient) -> None:
    r = await client.post(
        "/v1/auth/register",
        json={"email": "carol@example.com", "password": "supersecret123"},
    )
    token = r.json()["access_token"]

    res = await client.get("/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == "carol@example.com"
    assert body["plan"] == "free"

    res = await client.get("/v1/users/me/usage", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["used_this_month"] == 0
