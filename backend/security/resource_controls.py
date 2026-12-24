"""Shared Redis-backed rate/job controls with explicit local fallback.

When ``REDIS_URL`` is configured, counters are shared by application workers.
When it is empty, the local fallback is suitable only for development or a
single-process deployment. ``REQUIRE_DISTRIBUTED_CONTROLS=true`` fails closed
instead of silently falling back when Redis cannot be reached.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import contextmanager
from typing import Deque, Iterator, Optional

from fastapi import HTTPException, status

from backend.config import Settings

logger = logging.getLogger(__name__)


class ProcessingTimeoutError(TimeoutError):
    """Raised when a document job exceeds its cooperative processing deadline."""


class QueueFullError(RuntimeError):
    """Raised when the bounded document admission queue is full."""


class DistributedControlUnavailable(RuntimeError):
    """Raised when Redis-backed controls are required but unavailable."""


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - max(1, window_seconds)
        with self._lock:
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= max(1, limit):
                return False
            events.append(now)
            if len(self._events) > 2048:
                stale = [name for name, values in self._events.items() if not values]
                for name in stale[:512]:
                    self._events.pop(name, None)
            return True


_REDIS_RATE_SCRIPT = """
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, now - window)
if redis.call('ZCARD', KEYS[1]) >= limit then return 0 end
redis.call('ZADD', KEYS[1], now, member)
redis.call('PEXPIRE', KEYS[1], window)
return 1
"""

_REDIS_ADMIT_SCRIPT = """
local global_count = redis.call('INCR', KEYS[1])
if global_count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[3]) end
if global_count > tonumber(ARGV[1]) then
  redis.call('DECR', KEYS[1])
  return 0
end
local user_count = redis.call('INCR', KEYS[2])
if user_count == 1 then redis.call('EXPIRE', KEYS[2], ARGV[3]) end
if user_count > tonumber(ARGV[2]) then
  redis.call('DECR', KEYS[2])
  redis.call('DECR', KEYS[1])
  return 0
end
return 1
"""

_REDIS_START_SCRIPT = """
local global_active = redis.call('GET', KEYS[1]) or '0'
local user_active = redis.call('GET', KEYS[2]) or '0'
if tonumber(global_active) >= tonumber(ARGV[1]) or tonumber(user_active) >= tonumber(ARGV[2]) then
  return 0
end
redis.call('INCR', KEYS[1])
redis.call('INCR', KEYS[2])
redis.call('EXPIRE', KEYS[1], ARGV[3])
redis.call('EXPIRE', KEYS[2], ARGV[3])
return 1
"""

_REDIS_RELEASE_SCRIPT = """
for _, key in ipairs(KEYS) do
  local value = tonumber(redis.call('GET', key) or '0')
  if value > 0 then redis.call('DECR', key) end
end
return 1
"""


def _create_redis_client(settings: Settings):
    if not settings.redis_url:
        return None
    try:
        import redis  # type: ignore

        return redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_timeout=settings.redis_timeout_seconds,
            socket_connect_timeout=settings.redis_timeout_seconds,
        )
    except Exception as exc:
        raise DistributedControlUnavailable(f"Redis client unavailable: {type(exc).__name__}.") from exc


def _redis_or_fallback(settings: Settings):
    try:
        client = _create_redis_client(settings)
        if client is None:
            return None
        client.ping()
        return client
    except Exception as exc:
        if settings.require_distributed_controls:
            raise DistributedControlUnavailable("Redis-backed controls are required but Redis is unavailable.") from exc
        logger.warning("redis_controls_fallback reason=%s", type(exc).__name__)
        return None


class DocumentJobController:
    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._admitted = 0
        self._running = 0
        self._user_admitted: dict[str, int] = defaultdict(int)
        self._user_running: dict[str, int] = defaultdict(int)

    @contextmanager
    def acquire(self, settings: Settings, subject: str = "anonymous") -> Iterator[None]:
        concurrency = max(1, settings.max_concurrent_document_jobs)
        capacity = concurrency + max(0, settings.max_queue_length)
        user_concurrency = max(1, settings.max_concurrent_jobs_per_user)
        user_capacity = user_concurrency + max(0, settings.max_queue_jobs_per_user)
        deadline = time.monotonic() + max(1, settings.max_processing_seconds)
        with self._condition:
            if self._admitted >= capacity or self._user_admitted[subject] >= user_capacity:
                raise QueueFullError("Document processing queue is full.")
            self._admitted += 1
            self._user_admitted[subject] += 1
            while self._running >= concurrency or self._user_running[subject] >= user_concurrency:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._admitted -= 1
                    self._user_admitted[subject] -= 1
                    self._condition.notify_all()
                    raise ProcessingTimeoutError("Document processing queue wait timed out.")
                self._condition.wait(timeout=remaining)
            self._running += 1
            self._user_running[subject] += 1
        try:
            yield
        finally:
            with self._condition:
                self._running -= 1
                self._admitted -= 1
                self._user_running[subject] -= 1
                self._user_admitted[subject] -= 1
                self._condition.notify_all()


class RedisDocumentJobController:
    @contextmanager
    def acquire(self, settings: Settings, subject: str = "anonymous") -> Iterator[None]:
        client = _redis_or_fallback(settings)
        if client is None:
            with LOCAL_JOB_CONTROLLER.acquire(settings, subject):
                yield
            return

        ttl_seconds = max(1, settings.max_processing_seconds + 30)
        global_admitted = "patramguard:jobs:admitted"
        user_admitted = f"patramguard:jobs:admitted:{subject}"
        global_active = "patramguard:jobs:active"
        user_active = f"patramguard:jobs:active:{subject}"
        admitted = client.eval(
            _REDIS_ADMIT_SCRIPT,
            2,
            global_admitted,
            user_admitted,
            settings.max_concurrent_document_jobs + max(0, settings.max_queue_length),
            settings.max_concurrent_jobs_per_user + max(0, settings.max_queue_jobs_per_user),
            ttl_seconds,
        )
        if not admitted:
            raise QueueFullError("Document processing queue is full.")

        deadline = time.monotonic() + max(1, settings.max_processing_seconds)
        started = False
        try:
            while time.monotonic() < deadline:
                started = bool(
                    client.eval(
                        _REDIS_START_SCRIPT,
                        2,
                        global_active,
                        user_active,
                        settings.max_concurrent_document_jobs,
                        settings.max_concurrent_jobs_per_user,
                        ttl_seconds,
                    )
                )
                if started:
                    break
                time.sleep(0.05)
            if not started:
                raise ProcessingTimeoutError("Document processing queue wait timed out.")
            yield
        finally:
            client.eval(_REDIS_RELEASE_SCRIPT, 4, global_active, user_active, global_admitted, user_admitted)


RATE_LIMITER = SlidingWindowLimiter()
LOCAL_JOB_CONTROLLER = DocumentJobController()
REDIS_JOB_CONTROLLER = RedisDocumentJobController()


def enforce_rate_limit(
    key: str,
    limit: int,
    window_seconds: int,
    message: str,
    settings: Optional[Settings] = None,
) -> None:
    allowed = None
    if settings is not None and settings.redis_url:
        try:
            client = _redis_or_fallback(settings)
        except DistributedControlUnavailable as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error_code": "DISTRIBUTED_CONTROL_UNAVAILABLE",
                    "message": "Shared rate limiting is unavailable.",
                },
            ) from exc
        if client is not None:
            try:
                allowed = bool(
                    client.eval(
                        _REDIS_RATE_SCRIPT,
                        1,
                        f"patramguard:rate:{key}",
                        int(time.time() * 1000),
                        max(1, window_seconds) * 1000,
                        max(1, limit),
                        uuid.uuid4().hex,
                    )
                )
            except Exception as exc:
                if settings.require_distributed_controls:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail={
                            "error_code": "DISTRIBUTED_CONTROL_UNAVAILABLE",
                            "message": "Shared rate limiting is unavailable.",
                        },
                    ) from exc
                logger.warning("redis_rate_limit_fallback reason=%s", type(exc).__name__)
    if allowed is None:
        allowed = RATE_LIMITER.allow(key, limit, window_seconds)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error_code": "RATE_LIMITED", "message": message},
            headers={"Retry-After": str(max(1, window_seconds))},
        )


def enforce_upload_rate(subject: str, settings: Settings) -> None:
    enforce_rate_limit(
        f"upload:{subject}",
        settings.upload_rate_limit_per_minute,
        settings.rate_limit_window_seconds,
        "Upload rate limit exceeded.",
        settings=settings,
    )


def enforce_processing_rate(subject: str, settings: Settings) -> None:
    enforce_rate_limit(
        f"processing:{subject}",
        settings.processing_rate_limit_per_minute,
        settings.rate_limit_window_seconds,
        "Document processing rate limit exceeded.",
        settings=settings,
    )


@contextmanager
def document_job(settings: Settings, subject: str = "anonymous") -> Iterator[None]:
    try:
        controller = REDIS_JOB_CONTROLLER if settings.redis_url else LOCAL_JOB_CONTROLLER
        with controller.acquire(settings, subject):
            yield
    except DistributedControlUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error_code": "DISTRIBUTED_CONTROL_UNAVAILABLE",
                "message": "Shared job admission is unavailable.",
            },
        ) from exc
    except QueueFullError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error_code": "QUEUE_FULL", "message": str(exc)},
            headers={"Retry-After": "1"},
        ) from exc
    except ProcessingTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error_code": "PROCESSING_TIMEOUT", "message": str(exc)},
        ) from exc
