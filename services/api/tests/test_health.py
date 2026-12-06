async def test_healthz_reports_version(client) -> None:
    response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}


async def test_readyz_checks_the_database(client) -> None:
    response = await client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "up"}}


async def test_healthz_sets_request_id(client) -> None:
    response = await client.get("/healthz")

    assert response.headers["X-Request-ID"].startswith("req_")


async def test_openapi_is_served_in_test_environment(client) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/healthz" in paths
    assert "/api/v1/me" in paths
