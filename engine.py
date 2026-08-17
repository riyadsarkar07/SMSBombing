class TestEngine:
    def __init__(self, settings, job_manager, provider):
        self.settings = settings
        self.job_manager = job_manager
        self.provider = provider

    def run_job(self, job):
        try:
            self.job_manager.mark_running(job)
            for _ in range(job.requested):
                result = self.provider.send_request(job.target)
                job.processed += 1
                if result.success:
                    job.success += 1
                else:
                    job.failure += 1
                job.results.append(result.to_dict())
            self.job_manager.complete(job)
        except Exception as exc:
            self.job_manager.complete(job, error="%s: %s" % (type(exc).__name__, exc))
