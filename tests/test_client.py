from __future__ import annotations

import httpx
from pytest_httpx import HTTPXMock

from tossinvest_extensions import AsyncTossInvestExtensionsClient, TossInvestExtensionsClient

from .conftest import BASE_URL, CERT_BASE_URL, make_client


def test_context_manager_closes_owned_client() -> None:
    with make_client() as client:
        assert not client.is_closed

    assert client.is_closed


def test_injected_http_client_is_not_closed() -> None:
    http_client = httpx.Client()
    client = TossInvestExtensionsClient(http_client=http_client)

    client.close()

    assert not http_client.is_closed
    http_client.close()


def test_device_cookie_is_shared_across_wts_hosts_only(httpx_mock: HTTPXMock) -> None:
    urls = [BASE_URL, CERT_BASE_URL, "https://example.org", "http://wts-info-api.tossinvest.com"]
    with make_client() as client:
        for url in urls:
            httpx_mock.add_response(url=f"{url}/test")
            client.request("GET", f"{url}/test")

    info, cert, external, insecure = httpx_mock.get_requests()
    device = info.headers["Cookie"]
    assert device.startswith("deviceId=")
    assert device.removeprefix("deviceId=")
    assert cert.headers["Cookie"] == device
    assert "Cookie" not in external.headers
    assert "Cookie" not in insecure.headers


def test_injected_device_cookie_takes_precedence(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(url=f"{BASE_URL}/test")
    with (
        httpx.Client(cookies={"deviceId": "existing"}) as transport,
        TossInvestExtensionsClient(http_client=transport) as client,
    ):
        client.request("GET", "/test")

    (request,) = httpx_mock.get_requests()
    assert request.headers["Cookie"] == "deviceId=existing"


async def test_async_device_cookie_is_local_to_each_sdk_client(httpx_mock: HTTPXMock) -> None:
    async with httpx.AsyncClient(cookies={"language": "ko"}) as transport:
        for _ in range(2):
            httpx_mock.add_response(url=f"{CERT_BASE_URL}/test")
            async with AsyncTossInvestExtensionsClient(http_client=transport) as client:
                await client.request("GET", f"{CERT_BASE_URL}/test")
        assert "deviceId" not in transport.cookies

    first, second = httpx_mock.get_requests()
    assert first.headers["Cookie"].startswith("language=ko; deviceId=")
    assert second.headers["Cookie"].startswith("language=ko; deviceId=")
    assert first.headers["Cookie"] != second.headers["Cookie"]
