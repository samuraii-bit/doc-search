from datetime import datetime

import pytest

pytestmark = pytest.mark.asyncio(loop_scope="session")

TOKEN = "zqxmarker"  # уникальный токен, не пересекается с боевыми данными


async def test_search_returns_all_fields_ordered_by_date(client, seed):
    await seed(1001, f"старый {TOKEN}", datetime(2020, 1, 1, 10, 0, 0))
    await seed(1002, f"новый {TOKEN}", datetime(2022, 5, 5, 10, 0, 0))
    await seed(1003, f"средний {TOKEN}", datetime(2021, 3, 3, 10, 0, 0))

    resp = await client.get("/search", params={"query": TOKEN})

    assert resp.status_code == 200
    results = resp.json()["results"]
    # порядок по created_date DESC
    assert [d["id"] for d in results] == [1002, 1003, 1001]
    # все поля БД присутствуют
    assert set(results[0]) == {"id", "rubrics", "text", "created_date"}
    assert results[0]["rubrics"] == ["VK-test"]


async def test_search_empty_query_returns_422(client):
    resp = await client.get("/search", params={"query": ""})
    assert resp.status_code == 422


async def test_search_skips_ids_missing_in_db(client, seed):
    # обычный документ (в БД и ES)
    await seed(2001, f"валидный {TOKEN}", datetime(2021, 1, 1))
    # «висячий» id: есть в индексе, но нет в БД (имитация рассинхрона)
    await seed(2002, f"висячий {TOKEN}", datetime(2022, 1, 1), in_db=False)

    resp = await client.get("/search", params={"query": TOKEN})

    assert resp.status_code == 200
    ids = [d["id"] for d in resp.json()["results"]]
    assert ids == [2001]  # 2002 пропущен, не падаем


async def test_search_returns_at_most_20(client, seed):
    for i in range(25):
        await seed(3000 + i, f"пачка {TOKEN}", datetime(2020, 1, 1))

    resp = await client.get("/search", params={"query": TOKEN})

    assert resp.status_code == 200
    assert len(resp.json()["results"]) == 20
