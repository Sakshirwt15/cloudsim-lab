"""In-memory stand-ins for JobStore and JobQueue so tests need no Redis/AWS."""
import copy
from collections import deque


class FakeStore:
    def __init__(self):
        self.jobs, self.logs = {}, {}

    def ping(self):
        return True

    def put_job(self, job):
        self.jobs[job["job_id"]] = copy.deepcopy(job)

    def get_job(self, job_id):
        job = self.jobs.get(job_id)
        return copy.deepcopy(job) if job else None

    def update_job(self, job_id, **fields):
        if job_id not in self.jobs:
            raise KeyError(job_id)
        self.jobs[job_id].update(copy.deepcopy(fields))

    def list_jobs(self, limit=50):
        jobs = sorted(self.jobs.values(), key=lambda j: j["created_at"], reverse=True)
        return copy.deepcopy(jobs[:limit])

    def count_by_status(self):
        counts = {}
        for j in self.jobs.values():
            counts[j["status"]] = counts.get(j["status"], 0) + 1
        return counts

    def put_logs(self, job_id, lines):
        self.logs[job_id] = {"job_id": job_id, "lines": lines}
        return f"logs/{job_id}.json"

    def get_logs(self, job_id):
        return self.logs.get(job_id)


class FakeQueue:
    def __init__(self):
        self.items, self.cache = deque(), {}

    def ping(self):
        return True

    def push(self, job_id):
        self.items.appendleft(job_id)

    def pop(self, timeout=5):
        return self.items.pop() if self.items else None

    def length(self):
        return len(self.items)

    def cache_get(self, key):
        return self.cache.get(key)

    def cache_set(self, key, value, ttl):
        self.cache[key] = value

    def cache_delete(self, key):
        self.cache.pop(key, None)
