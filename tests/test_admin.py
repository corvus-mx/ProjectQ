from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db.models import User
from app.db.session import session_scope


async def _register(client: AsyncClient, email: str) -> str:
    r = await client.post(
        "/v1/auth/register", json={"email": email, "password": "supersecret123"}
    )
    return r.json()["access_token"]


async def _promote(email: str) -> None:
    async with session_scope() as db:
        res = await db.execute(select(User).where(User.email == email))
        user = res.scalar_one()
        user.is_admin = True


@pytest.mark.asyncio
async def test_non_admin_cannot_access_admin(client: AsyncClient) -> None:
    token = await _register(client, "user@example.com")
    res = await client.get("/v1/admin/users", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "admin_required"


@pytest.mark.asyncio
async def test_admin_can_list_users_and_update_plan(client: AsyncClient) -> None:
    admin_token = await _register(client, "admin@example.com")
    await _register(client, "target@example.com")
    await _promote("admin@example.com")

    res = await client.get(
        "/v1/admin/users", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] >= 2

    target = next(u for u in body["items"] if u["email"] == "target@example.com")
    res = await client.patch(
        f"/v1/admin/users/{target['id']}",
        json={"plan": "pro", "is_active": True},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
    assert res.json()["plan"] == "pro"


@pytest.mark.asyncio
async def test_admin_can_filter_users_by_email(client: AsyncClient) -> None:
    admin_token = await _register(client, "root@example.com")
    await _register(client, "findme@example.com")
    await _promote("root@example.com")

    res = await client.get(
        "/v1/admin/users?q=findme",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
    emails = [u["email"] for u in res.json()["items"]]
    assert "findme@example.com" in emails
    assert "root@example.com" not in emails
