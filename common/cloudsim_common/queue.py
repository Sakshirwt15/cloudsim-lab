"""Redis-backed job queue plus a tiny cache helper."""
import json


class JobQueue:
    def __init__(self, redis_url: str, queue_name: str = "cloudsim:jobs"):
        import redis

        self._r = redis.Redis.from_url(redis_url, decode_responses=True)
        self.queue_name = queue_name

    def push(self, job_id: str) -> None:
        self._r.lpush(self.queue_name, job_id)

    def pop(self, timeout: int = 5):
        """Blocking pop. Returns a job_id or None on timeout."""
        item = self._r.brpop(self.queue_name, timeout=timeout)
        return item[1] if item else None

    def length(self) -> int:
        return int(self._r.llen(self.queue_name))

    def ping(self) -> bool:
        return bool(self._r.ping())

    # ---- cache -------------------------------------------------------
    def cache_get(self, key: str):
        raw = self._r.get(key)
        return json.loads(raw) if raw else None

    def cache_set(self, key: str, value, ttl: int) -> None:
        self._r.setex(key, ttl, json.dumps(value))

    def cache_delete(self, key: str) -> None:
        self._r.delete(key)
