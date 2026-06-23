from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any

from celery import Celery

from core.config import settings

logger = logging.getLogger(__name__)

celery_app = Celery(
    "company_chatbot",
    broker=settings.redis_host and f"redis://{settings.redis_host}:{settings.redis_port}/1",
    backend=settings.redis_host and f"redis://{settings.redis_host}:{settings.redis_port}/2",
)

celery_app.conf.update(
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


@celery_app.task(bind=True, name="tasks.run_red_team")
def run_red_team(self):
    logger.info("Starting scheduled red-team evaluation")
    try:
        from security.red_team_pipeline import red_team_pipeline
        import asyncio

        loop = asyncio.new_event_loop()
        results = loop.run_until_complete(red_team_pipeline.run())
        loop.close()

        logger.info(f"Red-team complete: {results['total_attacks']} attacks, "
                    f"bypass rate: {results['bypass_rate']:.2%}")
        return results
    except Exception as e:
        logger.error(f"Red-team task failed: {e}")
        raise


@celery_app.task(bind=True, name="tasks.check_document_staleness")
def check_document_staleness(self):
    logger.info("Starting document staleness check")
    try:
        from ingestion.lifecycle import DocumentLifecycle
        import asyncio

        lifecycle = DocumentLifecycle()
        loop = asyncio.new_event_loop()
        stats = loop.run_until_complete(lifecycle.check_staleness())
        loop.close()

        logger.info(f"Staleness check: {stats}")
        return stats
    except Exception as e:
        logger.error(f"Staleness check failed: {e}")
        raise


@celery_app.task(bind=True, name="tasks.cleanup_expired_cache")
def cleanup_expired_cache(self):
    logger.info("Starting cache cleanup")
    try:
        from retrieval.cache import kv_cache
        import asyncio

        loop = asyncio.new_event_loop()
        loop.run_until_complete(kv_cache.cleanup_expired())
        loop.close()

        logger.info("Cache cleanup complete")
        return {"status": "complete"}
    except Exception as e:
        logger.error(f"Cache cleanup failed: {e}")
        raise


@celery_app.task(bind=True, name="tasks.generate_evaluation_report")
def generate_evaluation_report(self):
    logger.info("Generating weekly evaluation report")
    try:
        from evaluation.feedback_loop import feedback_loop
        from evaluation.secondary_judge import secondary_judge

        stats = feedback_loop.get_feedback_stats()
        demoted = feedback_loop.get_demoted_chunks()
        promoted = feedback_loop.get_promoted_chunks()

        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "feedback_stats": stats,
            "demoted_chunks": len(demoted),
            "promoted_chunks": len(promoted),
        }

        logger.info(f"Evaluation report: {report}")
        return report
    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        raise


celery_app.conf.beat_schedule = {
    "red-team-weekly": {
        "task": "tasks.run_red_team",
        "schedule": 604800.0,
    },
    "staleness-daily": {
        "task": "tasks.check_document_staleness",
        "schedule": 86400.0,
    },
    "cache-cleanup-hourly": {
        "task": "tasks.cleanup_expired_cache",
        "schedule": 3600.0,
    },
    "evaluation-report-weekly": {
        "task": "tasks.generate_evaluation_report",
        "schedule": 604800.0,
    },
}
