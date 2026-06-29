"""Redis client wrapper. Delegates to the shared Redis connection from settings."""

import redis.asyncio as aioredis

from app.config import settings


async def get_redis() -> aioredis.Redis:
    return settings.redis


async def cache_get(key: str) -> str | None:
    return await settings.redis.get(key)


async def cache_set(key: str, value: str, ttl: int = 3600):
    await settings.redis.setex(key, ttl, value)


async def cache_delete(key: str):
    await settings.redis.delete(key)
