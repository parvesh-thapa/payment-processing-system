"""Event queue for async payment processing using Redis."""
import os
import json
import redis
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

QUEUE_NAME = "payment_events"


def publish_event(event_type: str, data: Dict[str, Any]) -> None:
    """Publish event to Redis queue."""
    event = {
        "event_type": event_type,
        "data": data,
        "timestamp": data.get("timestamp") or str(data)
    }
    redis_client.rpush(QUEUE_NAME, json.dumps(event))
    logger.info(f"Published event: {event_type}")


def consume_events(callback, timeout: int = 1):
    """Consume events from Redis queue."""
    while True:
        try:
            _, message = redis_client.blpop(QUEUE_NAME, timeout=timeout)
            if message:
                event = json.loads(message)
                callback(event)
        except redis.RedisError as e:
            logger.error(f"Redis error: {e}")
        except Exception as e:
            logger.error(f"Event processing error: {e}", exc_info=True)
