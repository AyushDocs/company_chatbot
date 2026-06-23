from __future__ import annotations

import logging

from celery import Celery

from core.config import settings

logger = logging.getLogger(__name__)

app = Celery(
    "company_chatbot",
    broker=f"redis://{settings.redis_host}:{settings.redis_port}/0",
    backend=f"redis://{settings.redis_host}:{settings.redis_port}/0",
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,
    task_soft_time_limit=3000,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
)


@app.task(name="tasks.check_stale_documents")
def check_stale_documents():
    logger.info("Checking for stale documents...")
    from monitoring.celery_tasks import check_document_staleness
    return check_document_staleness.delay()


@app.task(name="tasks.archive_old_documents")
def archive_old_documents():
    logger.info("Archiving old documents...")


@app.task(name="tasks.run_red_team")
def run_red_team():
    logger.info("Running red team pipeline...")
    from monitoring.celery_tasks import run_red_team as _run_red_team
    return _run_red_team.delay()


@app.task(name="tasks.cleanup_cache")
def cleanup_cache():
    logger.info("Cleaning up cache...")
    from monitoring.celery_tasks import cleanup_expired_cache
    return cleanup_expired_cache.delay()


@app.task(name="tasks.generate_report")
def generate_report():
    logger.info("Generating evaluation report...")
    from monitoring.celery_tasks import generate_evaluation_report
    return generate_evaluation_report.delay()


@app.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    from datetime import timedelta

    sender.add_periodic_task(timedelta(hours=24), check_stale_documents.s(), name="check-stale-docs")
    sender.add_periodic_task(timedelta(days=7), archive_old_documents.s(), name="archive-old-docs")
    sender.add_periodic_task(timedelta(weeks=1), run_red_team.s(), name="weekly-red-team")
    sender.add_periodic_task(timedelta(hours=1), cleanup_cache.s(), name="hourly-cache-cleanup")
    sender.add_periodic_task(timedelta(weeks=1), generate_report.s(), name="weekly-report")
