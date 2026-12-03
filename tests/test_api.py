import unittest

from cloudsim_api import create_app
from cloudsim_common.config import Settings
from tests.fakes import FakeQueue, FakeStore


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.store, self.queue = FakeStore(), FakeQueue()
        self.client = create_app(self.store, self.queue, Settings()).test_client()

    def submit(self, body):
        return self.client.post("/api/jobs", json=body)

    def test_health_and_ready(self):
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/ready").status_code, 200)

    def test_submit_job_is_stored_and_queued(self):
        res = self.submit({"type": "load_test", "params": {"requests": 500}})
        self.assertEqual(res.status_code, 202)
        job = res.get_json()
        self.assertEqual(job["status"], "QUEUED")
        self.assertEqual(job["params"], {"requests": 500, "concurrency": 10})
        self.assertIn(job["job_id"], self.store.jobs)
        self.assertEqual(self.queue.length(), 1)

    def test_defaults_applied(self):
        job = self.submit({"type": "vm_start"}).get_json()
        self.assertEqual(job["params"], {"count": 1, "instance_type": "t3.micro"})

    def test_validation_errors(self):
        bad = [
            {},
            {"type": "nope"},
            {"type": "vm_start", "params": {"count": 99}},
            {"type": "vm_start", "params": {"count": "2"}},
            {"type": "vm_start", "params": {"instance_type": "x9.huge"}},
            {"type": "load_test", "params": {"evil": 1}},
            {"type": "load_test", "params": []},
        ]
        for body in bad:
            with self.subTest(body=body):
                self.assertEqual(self.submit(body).status_code, 400)
        self.assertEqual(self.queue.length(), 0)

    def test_non_json_body(self):
        res = self.client.post("/api/jobs", data="hello", content_type="text/plain")
        self.assertEqual(res.status_code, 400)

    def test_get_job_and_404(self):
        job = self.submit({"type": "data_processing"}).get_json()
        self.assertEqual(self.client.get(f"/api/jobs/{job['job_id']}").status_code, 200)
        self.assertEqual(self.client.get("/api/jobs/missing").status_code, 404)

    def test_list_and_filter(self):
        a = self.submit({"type": "vm_start"}).get_json()
        self.submit({"type": "data_processing"})
        self.store.update_job(a["job_id"], status="COMPLETED")
        self.assertEqual(len(self.client.get("/api/jobs").get_json()["jobs"]), 2)
        done = self.client.get("/api/jobs?status=COMPLETED").get_json()["jobs"]
        self.assertEqual([j["job_id"] for j in done], [a["job_id"]])
        self.assertEqual(self.client.get("/api/jobs?status=BOGUS").status_code, 400)
        self.assertEqual(self.client.get("/api/jobs?limit=abc").status_code, 400)

    def test_logs(self):
        job = self.submit({"type": "vm_start"}).get_json()
        jid = job["job_id"]
        self.assertEqual(self.client.get(f"/api/jobs/{jid}/logs").status_code, 404)
        self.store.put_logs(jid, [{"level": "INFO", "msg": "hi"}])
        res = self.client.get(f"/api/jobs/{jid}/logs")
        self.assertEqual(res.get_json()["lines"][0]["msg"], "hi")

    def test_stats_are_cached(self):
        self.submit({"type": "vm_start"})
        first = self.client.get("/api/stats").get_json()
        self.assertEqual(first["by_status"]["QUEUED"], 1)
        self.assertFalse(first["cached"])
        self.assertTrue(self.client.get("/api/stats").get_json()["cached"])
        self.submit({"type": "vm_start"})  # submitting invalidates the cache
        self.assertEqual(self.client.get("/api/stats").get_json()["total"], 2)


if __name__ == "__main__":
    unittest.main()
