from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.asyncio import AsyncIOExecutor
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
SCHEDULE_DB_PATH = os.path.join(PROJECT_ROOT, "scheduled_tasks.db")
jobstores = {"default": SQLAlchemyJobStore(url=f"sqlite:///{SCHEDULE_DB_PATH}")}
executors = {'default': AsyncIOExecutor()}
scheduler = AsyncIOScheduler(jobstores=jobstores, executors=executors)

async def schedule_task(func, run_time, **kwargs):
    """Schedule a one-time task to run at a specific time"""
    job = scheduler.add_job(func, 'date', run_date=run_time, kwargs=kwargs)
    return job.id

async def schedule_recurring_task(func, hour, minute, **kwargs):
    """Schedule a daily recurring task at specific time (HH:MM)"""
    job = scheduler.add_job(func, 'cron', hour=hour, minute=minute, kwargs=kwargs)
    return job.id

def get_scheduled_tasks():
    """Get all scheduled tasks with full details"""
    jobs = scheduler.get_jobs()
    result = []
    for job in jobs:
        task_info = {
            "id": job.id,
            "next_run": str(job.next_run_time),
            "func": job.func.__name__,
            "args": job.args if job.args else [],
            "kwargs": job.kwargs if job.kwargs else {},
            "trigger": str(job.trigger)
        }
        result.append(task_info)
    return result

def cancel_task(job_id):
    """Cancel a scheduled task"""
    scheduler.remove_job(job_id)
