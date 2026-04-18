from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_login_rate_limit_kicks_in(client: AsyncClient, monkeypatch) -> None:
    # Tighten the limit for the test to avoid hammering the server.
    from app.core.rate_limit import limiter

    monkeypatch.setattr(limiter, "enabled", True)

    # 11 rapid calls — the 11th should 429 (limit is configured to 10/minute).
    await client.post(
        "/v1/auth/register",
        json={"email": "r@example.com", "password": "supersecret123"},
    )

    statuses = []
    for _ in range(15):
        r = await client.post(
            "/v1/auth/login",
            json={"email": "r@example.com", "password": "supersecret123"},
        )
        statuses.append(r.status_code)

    assert 429 in statuses, f"expected a 429 somewhere, got {statuses}"
