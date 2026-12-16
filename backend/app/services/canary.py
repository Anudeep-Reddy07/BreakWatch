import asyncio
import socket
from ipaddress import ip_address
from time import perf_counter

import httpx

from app.config import settings


async def check_canary(target: str) -> dict:
    url = httpx.URL(target)
    if url.userinfo:
        raise ValueError("URLs with credentials are unsupported")

    start = perf_counter()
    async with asyncio.timeout(settings.request_timeout_seconds):
        addresses = await asyncio.get_running_loop().getaddrinfo(
            url.raw_host.decode(), url.port, type=socket.SOCK_STREAM
        )
        # Connect to the validated address while preserving the TLS hostname.
        address = ip_address(addresses[0][4][0])
        if not address.is_global or address.is_multicast:
            raise ValueError("A public HTTP or HTTPS endpoint is required")

        async with httpx.AsyncClient(trust_env=False, timeout=None) as client:
            async with client.stream(
                "GET",
                url.copy_with(host=str(address)),
                headers={"Host": url.netloc.decode()},
                extensions={"sni_hostname": url.raw_host.decode()},
            ) as response:
                latency = round((perf_counter() - start) * 1000, 2)
                return {"status_code": response.status_code, "latency_ms": latency}


async def canary_result(target: str) -> dict:
    try:
        return await check_canary(target)
    except (httpx.TimeoutException, TimeoutError):
        return {"error": "Endpoint timed out"}
    except (httpx.RequestError, OSError):
        return {"error": "Endpoint unreachable"}
