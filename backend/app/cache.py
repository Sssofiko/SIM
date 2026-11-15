import json
import logging
import os

import redis


logger = logging.getLogger(__name__)
LIST_KEY = "incidents:list:v1"
TTL_SECONDS = 60


def item_key(incident_id: int) -> str:
    return f"incidents:item:{incident_id}:v1"


def client() -> redis.Redis:
    return redis.Redis(
        host=os.environ.get("REDIS_HOST", "redis"),
        port=6379,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
    )


def get(key: str):
    try:
        value = client().get(key)
    except redis.RedisError as exc:
        logger.warning("CACHE UNAVAILABLE key=%s: %s", key, exc)
        logger.info("CACHE MISS key=%s", key)
        return None
    if value is None:
        logger.info("CACHE MISS key=%s", key)
        return None
    try:
        result = json.loads(value)
    except json.JSONDecodeError:
        logger.warning("CACHE INVALID value key=%s", key)
        logger.info("CACHE MISS key=%s", key)
        return None
    logger.info("CACHE HIT key=%s", key)
    return result


def put(key: str, value) -> None:
    try:
        client().setex(key, TTL_SECONDS, json.dumps(value, ensure_ascii=False))
    except redis.RedisError as exc:
        logger.warning("CACHE UNAVAILABLE set key=%s: %s", key, exc)


def invalidate(incident_id: int) -> None:
    keys = [LIST_KEY, item_key(incident_id)]
    try:
        client().delete(*keys)
        logger.info("CACHE INVALIDATED keys=%s", ",".join(keys))
    except redis.RedisError as exc:
        logger.warning("CACHE INVALIDATION FAILED keys=%s: %s", ",".join(keys), exc)

