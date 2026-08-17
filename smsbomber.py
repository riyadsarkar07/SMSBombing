from config import Settings
from engine import TestEngine
from jobs import JobManager
from providers import create_provider


class Bomber:
    def __init__(self, user_mobile, number_of_messege=None, settings=None):
        self.settings = settings or Settings()
        self.target = user_mobile
        self.count = number_of_messege
        self.job_manager = JobManager()
        self.provider = create_provider(self.settings.provider, self.settings)
        self.engine = TestEngine(self.settings, self.job_manager, self.provider)

    def startBombing(self):
        if self.count is None:
            self.count = self.settings.default_test_count
        ok, error = self.provider.validate_target(self.target)
        if not ok:
            return {"success": False, "error": error}
        job = self.job_manager.create_job(self.target, self.count, self.provider.name)
        self.engine.run_job(job)
        return job.to_dict()
