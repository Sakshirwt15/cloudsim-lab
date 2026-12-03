"""Flask REST API for CloudSim Lab."""
import logging

from flask import Flask, jsonify, request

from cloudsim_common.config import Settings
from cloudsim_common.models import STATUSES, JOB_TYPES, new_job, validate_job_request

STATS_CACHE_KEY = "cloudsim:stats"
log = logging.getLogger("cloudsim.api")


def create_app(store=None, queue=None, settings=None) -> Flask:
    """App factory. `store` and `queue` can be injected (used by the unit tests)."""
    settings = settings or Settings.from_env()
    if store is None:
        from cloudsim_common.storage import JobStore

        store = JobStore(settings)
    if queue is None:
        from cloudsim_common.queue import JobQueue

        queue = JobQueue(settings.redis_url, settings.queue_name)

    app = Flask(__name__)

    @app.get("/health")
    def health():
        """Liveness probe: process is up (no dependency checks)."""
        return jsonify(status="ok")

    @app.get("/ready")
    def ready():
        """Readiness probe: Redis and DynamoDB are reachable."""
        try:
            queue.ping()
            store.ping()
        except Exception as exc:
            log.warning("readiness check failed: %s", exc)
            return jsonify(status="unavailable"), 503
        return jsonify(status="ready")

    @app.get("/api/job-types")
    def job_types():
        return jsonify(job_types=list(JOB_TYPES))

    @app.post("/api/jobs")
    def submit_job():
        try:
            job_type, params = validate_job_request(request.get_json(silent=True))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        job = new_job(job_type, params)
        store.put_job(job)       # persist first so the worker can always find it
        queue.push(job["job_id"])
        queue.cache_delete(STATS_CACHE_KEY)
        return jsonify(job), 202

    @app.get("/api/jobs")
    def list_jobs():
        try:
            limit = max(1, min(int(request.args.get("limit", 50)), 200))
        except ValueError:
            return jsonify(error="'limit' must be an integer"), 400
        jobs = store.list_jobs(limit)
        status = request.args.get("status")
        if status:
            if status not in STATUSES:
                return jsonify(error=f"'status' must be one of {list(STATUSES)}"), 400
            jobs = [j for j in jobs if j["status"] == status]
        return jsonify(jobs=jobs)

    @app.get("/api/jobs/<job_id>")
    def get_job(job_id):
        job = store.get_job(job_id)
        if job is None:
            return jsonify(error="Job not found"), 404
        return jsonify(job)

    @app.get("/api/jobs/<job_id>/logs")
    def get_logs(job_id):
        if store.get_job(job_id) is None:
            return jsonify(error="Job not found"), 404
        logs = store.get_logs(job_id)
        if logs is None:
            return jsonify(error="Logs not available yet"), 404
        return jsonify(logs)

    @app.get("/api/stats")
    def stats():
        cached = queue.cache_get(STATS_CACHE_KEY)
        if cached is not None:
            return jsonify({**cached, "cached": True})
        counts = store.count_by_status()
        data = {
            "by_status": {s: counts.get(s, 0) for s in STATUSES},
            "total": sum(counts.values()),
            "queue_length": queue.length(),
        }
        queue.cache_set(STATS_CACHE_KEY, data, settings.stats_cache_ttl)
        return jsonify({**data, "cached": False})

    return app
