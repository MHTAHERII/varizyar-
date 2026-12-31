import asyncio
import logging
from contextlib import asynccontextmanager

import anyio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.services.webhook_service import process_due_webhook_retries

logger = logging.getLogger(__name__)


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


def create_app(*, enable_retry_worker: bool | None = None) -> FastAPI:
    settings = get_settings()
    configure_logging(logging.DEBUG if settings.app_debug else logging.INFO)

    should_run_worker = (
        enable_retry_worker
        if enable_retry_worker is not None
        else (settings.enable_webhook_retry_worker and settings.app_env.lower() != "test")
    )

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

    @app.get("/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "varizyar"}

    app.include_router(api_router)
    return app


app = create_app()
