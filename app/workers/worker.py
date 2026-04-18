from __future__ import annotations

from typing import Any

from arq import cron
from arq.connections import RedisSettings

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.workers.tasks import cleanup_expired_files, process_conversion


async def startup(_ctx: dict[str, Any]) -> None:
    configure_logging()


async def shutdown(_ctx: dict[str, Any]) -> None:
    from app.db.session import dispose_engine

    await dispose_engine()


class WorkerSettings:
    functions = [process_conversion, cleanup_expired_files]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 2
    job_timeout = 600

    # Every day at 03:17 UTC. Change via env / fork as needed.
    cron_jobs = [cron(cleanup_expired_files, hour=3, minute=17, keep_result=0)]

    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
