"""Redis client — cache, rate limits, queues. Never a durable store."""

from redis import Redis

from app.core.config import get_settings

settings = get_settings()

redis_client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)


def check_redis() -> None:
    """Raises on failure — used by /readyz."""
    redis_client.ping()
