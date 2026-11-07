import logging

from apscheduler.schedulers.blocking import BlockingScheduler

logger = logging.getLogger("divtracker.worker")


def build_scheduler() -> BlockingScheduler:
    return BlockingScheduler(timezone="UTC")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    scheduler = build_scheduler()
    logger.info("worker started with %d jobs", len(scheduler.get_jobs()))
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
