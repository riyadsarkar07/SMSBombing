import threading
import time
import uuid
from datetime import datetime, timezone

JOB_RETENTION_SECONDS = 3600


class Job:
    def __init__(self, job_id, target, requested, provider_name):
        self.job_id = job_id
        self.target = target
        self.requested = requested
        self.provider_name = provider_name
        self.status = "queued"
        self.processed = 0
        self.success = 0
        self.failure = 0
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.completed_at = None
        self.error = None
        self.results = []

    def to_dict(self):
        return {
            "job_id": self.job_id,
            "target": self.target,
            "requested": self.requested,
            "provider": self.provider_name,
            "status": self.status,
            "processed": self.processed,
            "success": self.success,
            "failure": self.failure,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "error": self.error,
            "results": self.results,
        }


class JobManager:
    def __init__(self):
        self._jobs = {}
        self._lock = threading.Lock()

    def create_job(self, target, requested, provider_name):
        job = Job(uuid.uuid4().hex[:12], target, requested, provider_name)
        with self._lock:
            self._prune()
            self._jobs[job.job_id] = job
        return job

    def get_job(self, job_id):
        with self._lock:
            return self._jobs.get(job_id)

    def mark_running(self, job):
        job.status = "running"

    def complete(self, job, error=None):
        job.status = "failed" if error else "completed"
        job.error = error
        job.completed_at = datetime.now(timezone.utc).isoformat()

    def _prune(self):
        cutoff = time.monotonic() - JOB_RETENTION_SECONDS
        stale = [
            job_id
            for job_id, job in self._jobs.items()
            if job.created_at and self._created_ts(job) < cutoff
        ]
        for job_id in stale:
            del self._jobs[job_id]

    @staticmethod
    def _created_ts(job):
        try:
            return datetime.fromisoformat(job.created_at).timestamp()
        except (TypeError, ValueError):
            return time.monotonic()
