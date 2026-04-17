from __future__ import annotations

import io

import pytest
from httpx import AsyncClient


async def _register(client: AsyncClient, email: str = "conv@example.com") -> str:
    r = await client.post(
        "/v1/auth/register", json={"email": email, "password": "supersecret123"}
    )
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_conversion_enqueue_flow(client: AsyncClient) -> None:
    token = await _register(client)
    auth = {"Authorization": f"Bearer {token}"}

    fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    res = await client.post(
        "/v1/conversions",
        headers=auth,
        files={"file": ("table.png", io.BytesIO(fake_png), "image/png")},
        data={"lang": "es"},
    )
    assert res.status_code == 202, res.text
    body = res.json()
    assert body["status"] == "queued"
    assert body["input_filename"] == "table.png"
    assert body["ocr_language"] == "es"
    conv_id = body["id"]

    res = await client.get("/v1/conversions", headers=auth)
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == conv_id

    res = await client.get(f"/v1/conversions/{conv_id}", headers=auth)
    assert res.status_code == 200

    # Download endpoint should reject while not completed
    res = await client.get(f"/v1/conversions/{conv_id}/download", headers=auth)
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_rejects_unsupported_content_type(client: AsyncClient) -> None:
    token = await _register(client, "ct@example.com")
    res = await client.post(
        "/v1/conversions",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("doc.pdf", io.BytesIO(b"%PDF-1.4"), "application/pdf")},
        data={"lang": "es"},
    )
    assert res.status_code == 422
