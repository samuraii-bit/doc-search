from datetime import datetime

import pytest

pytestmark = pytest.mark.asyncio(loop_scope="session")

TOKEN = "zqxdelete"


async def test_delete_removes_document(client, seed):
    await seed(5001, f"удаляемый {TOKEN}", datetime(2021, 1, 1))

    # до удаления документ находится
    resp = await client.get("/search", params={"query": TOKEN})
    assert [d["id"] for d in resp.json()["results"]] == [5001]

    # удаление -> 204
    resp = await client.delete("/documents/5001")
    assert resp.status_code == 204

    # после удаления не находится (нет в БД -> пропускается, даже если ES ещё не обновился)
    resp = await client.get("/search", params={"query": TOKEN})
    assert resp.json()["results"] == []


async def test_delete_twice_returns_404(client, seed):
    await seed(5002, f"дважды {TOKEN}", datetime(2021, 1, 1))

    assert (await client.delete("/documents/5002")).status_code == 204
    # повторное удаление -> 404 (строки в БД уже нет)
    assert (await client.delete("/documents/5002")).status_code == 404


async def test_delete_nonexistent_returns_404(client):
    resp = await client.delete("/documents/999999")
    assert resp.status_code == 404
