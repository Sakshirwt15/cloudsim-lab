import random
import unittest

from cloudsim_common.config import Settings
from cloudsim_common.models import new_job
from cloudsim_worker.runner import Worker
from cloudsim_worker.simulator import SimulationFailed, simulate
from tests.fakes import FakeQueue, FakeStore

NO_SLEEP = lambda s: None


class SimulatorTests(unittest.TestCase):
    def run_sim(self, job_type, params, failure_rate=0.0):
        return simulate(job_type, params, failure_rate=failure_rate,
                        sleep=NO_SLEEP, rng=random.Random(42))

    def test_vm_start(self):
        _, result = self.run_sim("vm_start", {"count": 3, "instance_type": "t3.small"})
        self.assertEqual(len(result["instances"]), 3)
        self.assertTrue(all(i["state"] == "running" for i in result["instances"]))

    def test_load_test_percentiles_ordered(self):
        _, r = self.run_sim("load_test", {"requests": 2000, "concurrency": 50})
        self.assertLessEqual(r["p50_ms"], r["p95_ms"])
        self.assertLessEqual(r["p95_ms"], r["p99_ms"])

    def test_data_processing_counts_add_up(self):
        _, r = self.run_sim("data_processing", {"records": 5000})
        self.assertEqual(r["records_in"], r["records_out"] + r["duplicates_removed"])

    def test_failure_injection(self):
        with self.assertRaises(SimulationFailed) as ctx:
            self.run_sim("load_test", {"requests": 100, "concurrency": 5}, failure_rate=1.0)
        self.assertTrue(any(l["level"] == "ERROR" for l in ctx.exception.lines))


class WorkerTests(unittest.TestCase):
    def make(self, failure_rate):
        store, queue = FakeStore(), FakeQueue()
        worker = Worker(store, queue, Settings(failure_rate=failure_rate),
                        sleep=NO_SLEEP, rng=random.Random(1))
        job = new_job("data_processing", {"records": 3000})
        store.put_job(job)
        queue.push(job["job_id"])
        return store, queue, worker, job["job_id"]

    def test_successful_job(self):
        store, queue, worker, jid = self.make(0.0)
        worker.process(queue.pop())
        job = store.get_job(jid)
        self.assertEqual(job["status"], "COMPLETED")
        self.assertIn("records_out", job["result"])
        self.assertEqual(job["log_key"], f"logs/{jid}.json")
        self.assertIsNotNone(store.get_logs(jid))

    def test_failed_job_keeps_logs(self):
        store, queue, worker, jid = self.make(1.0)
        worker.process(queue.pop())
        job = store.get_job(jid)
        self.assertEqual(job["status"], "FAILED")
        self.assertIn("error", job)
        self.assertIsNotNone(store.get_logs(jid))

    def test_unknown_and_duplicate_jobs_are_skipped(self):
        store, queue, worker, jid = self.make(0.0)
        worker.process("does-not-exist")  # must not raise
        worker.process(jid)
        worker.process(jid)  # already COMPLETED -> skipped, not re-run
        self.assertEqual(store.get_job(jid)["status"], "COMPLETED")


if __name__ == "__main__":
    unittest.main()
