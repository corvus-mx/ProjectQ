from __future__ import annotations

from typing import Any

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.workers.tasks import process_conversion


async def startup(_ctx: dict[str, Any]) -> None:
    configure_logging()


async def shutdown(_ctx: dict[str, Any]) -> None:
    from app.db.session import dispose_engine

    await dispose_engine()


class WorkerSettings:
    functions = [process_conversion]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 2
    job_timeout = 600

    @staticmethod
    def _redis_settings() -> RedisSettings:
        return RedisSettings.from_dsn(get_settings().redis_url)

    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
