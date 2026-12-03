"""Worker process: pops job ids from Redis, simulates them, stores results."""
import logging
import signal
import time

from cloudsim_common.config import Settings
from cloudsim_common.models import COMPLETED, FAILED, QUEUED, RUNNING, now_iso

from .simulator import SimulationFailed, simulate

STATS_CACHE_KEY = "cloudsim:stats"
log = logging.getLogger("cloudsim.worker")


class Worker:
    def __init__(self, store, queue, settings, sleep=time.sleep, rng=None):
        self.store, self.queue, self.settings = store, queue, settings
        self.sleep, self.rng = sleep, rng
        self._running = True

    def stop(self, *_):
        log.info("Shutdown requested, finishing current job...")
        self._running = False

    def process(self, job_id: str) -> None:
        job = self.store.get_job(job_id)
        if job is None:
            log.warning("Job %s not found, skipping", job_id)
            return
        if job["status"] != QUEUED:
            log.info("Job %s already %s, skipping", job_id, job["status"])
            return

        self.store.update_job(job_id, status=RUNNING, started_at=now_iso())
        self.queue.cache_delete(STATS_CACHE_KEY)
        log.info("Running job %s (%s)", job_id, job["type"])
        try:
            lines, result = simulate(
                job["type"], job["params"],
                speed=self.settings.sim_speed,
                failure_rate=self.settings.failure_rate,
                sleep=self.sleep, rng=self.rng,
            )
            key = self.store.put_logs(job_id, lines)
            self.store.update_job(
                job_id, status=COMPLETED, result=result,
                log_key=key, finished_at=now_iso(),
            )
        except SimulationFailed as exc:
            key = self.store.put_logs(job_id, exc.lines)
            self.store.update_job(
                job_id, status=FAILED, error=str(exc),
                log_key=key, finished_at=now_iso(),
            )
        except Exception as exc:  # unexpected: never leave a job stuck in RUNNING
            log.exception("Job %s crashed", job_id)
            self.store.update_job(job_id, status=FAILED, error=f"internal error: {exc}",
                                  finished_at=now_iso())
        finally:
            self.queue.cache_delete(STATS_CACHE_KEY)

    def run_forever(self) -> None:
        log.info("Worker started, waiting for jobs on '%s'", self.settings.queue_name)
        while self._running:
            try:
                job_id = self.queue.pop(timeout=5)
                if job_id:
                    self.process(job_id)
            except Exception:
                log.exception("Worker loop error, retrying in 2s")
                time.sleep(2)
        log.info("Worker stopped")


def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    from cloudsim_common.queue import JobQueue
    from cloudsim_common.storage import JobStore

    settings = Settings.from_env()
    store = JobStore(settings)
    if settings.auto_create_resources:
        store.ensure_resources()
    worker = Worker(store, JobQueue(settings.redis_url, settings.queue_name), settings)
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run_forever()


if __name__ == "__main__":
    main()
