from apscheduler.schedulers.background import BackgroundScheduler

from app.cleanup import cleanup_expired_files


scheduler = BackgroundScheduler()


def start_scheduler():
    if not scheduler.running:
        scheduler.add_job(
            cleanup_expired_files,
            trigger="interval",
            days=1,
            id="cleanup_expired_files",
            replace_existing=True
        )

        scheduler.start()


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
