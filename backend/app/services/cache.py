import json
from contextlib import suppress

from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.config import settings

client = Redis.from_url(
    settings.redis_url,
    socket_timeout=0.5,
    socket_connect_timeout=0.5,
    retry=Retry(NoBackoff(), 0),
)
SUMMARY_KEY = "breakwatch:packages:v1"


def get_summary() -> list[dict] | None:
    with suppress(RedisError, ValueError):
        value = client.get(SUMMARY_KEY)
        if value:
            return json.loads(value)
    return None


def set_summary(rows: list[dict]):
    with suppress(RedisError):
        client.set(SUMMARY_KEY, json.dumps(rows), ex=60)


def invalidate_summary():
    with suppress(RedisError):
        client.delete(SUMMARY_KEY)
