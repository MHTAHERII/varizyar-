import asyncio
import logging
import threading
import time
from collections import deque
from contextlib import asynccontextmanager

import anyio
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.services.sms_parser import PARSER_VERSION
from app.services.webhook_service import process_due_webhook_retries

logger = logging.getLogger(__name__)


class _SlidingWindowLimiter:
    """Lightweight in-memory sliding-window rate limiter for auth & ingest endpoints."""

    def __init__(self, window_seconds: int = 60, max_buckets: int = 5000) -> None:
        self._window = window_seconds
        self._max_buckets = max_buckets
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            if len(self._buckets) > self._max_buckets:
                stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
                for k in stale:
                    del self._buckets[k]
            dq = self._buckets.setdefault(key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(self._window - (now - dq[0])) + 1)
                return False, retry_after
            dq.append(now)
            return True, 0


def _run_retry_tick() -> int:
    db = SessionLocal()
    try:
        deliveries = process_due_webhook_retries(db)
        return len(deliveries)
    except Exception:
        logger.exception("Webhook retry worker tick failed")
        db.rollback()
        return 0
    finally:
        db.close()


async def _webhook_retry_loop(poll_seconds: int) -> None:
    while True:
        await asyncio.sleep(poll_seconds)
        await anyio.to_thread.run_sync(_run_retry_tick)


def create_app(
    *,
    enable_retry_worker: bool | None = None,
    enable_rate_limit: bool | None = None,
) -> FastAPI:
    settings = get_settings()
    configure_logging(logging.DEBUG if settings.app_debug else logging.INFO)

    should_run_worker = (
        enable_retry_worker
        if enable_retry_worker is not None
        else (settings.enable_webhook_retry_worker and settings.app_env.lower() != "test")
    )
    should_rate_limit = (
        enable_rate_limit
        if enable_rate_limit is not None
        else (settings.enable_rate_limit and settings.app_env.lower() != "test")
    )
    limiter = _SlidingWindowLimiter(window_seconds=60)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        retry_task: asyncio.Task | None = None
        if should_run_worker:
            retry_task = asyncio.create_task(
                _webhook_retry_loop(settings.webhook_retry_poll_seconds)
            )
        try:
            yield
        finally:
            if retry_task is not None:
                retry_task.cancel()
                try:
                    await retry_task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="واریزیار — سرویس تأیید خودکار پرداخت کارت‌به‌کارت",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        if should_rate_limit and request.method == "POST":
            path = request.url.path
            client_ip = request.client.host if request.client else "unknown"
            limit: int | None = None
            bucket_prefix = ""
            if path in ("/api/v1/auth/login", "/api/v1/auth/register"):
                limit = settings.auth_rate_limit_per_minute
                bucket_prefix = f"auth:{path}"
            elif path == "/api/v1/sms/ingest":
                limit = settings.sms_rate_limit_per_minute
                bucket_prefix = "sms:ingest"
            if limit is not None:
                allowed, retry_after = limiter.allow(f"{bucket_prefix}:{client_ip}", limit)
                if not allowed:
                    return JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content={"detail": "تعداد درخواست‌ها بیش از حد مجاز است؛ کمی بعد تلاش کنید"},
                        headers={"Retry-After": str(retry_after)},
                    )

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    @app.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "varizyar", "parser_version": PARSER_VERSION}

    app.include_router(api_router)
    return app


app = create_app()
