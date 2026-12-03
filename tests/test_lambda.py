import unittest

from lambda_fn.log_processor import extract_job_id, summarize


class LambdaTests(unittest.TestCase):
    def test_extract_job_id(self):
        jid = "123e4567-e89b-12d3-a456-426614174000"
        self.assertEqual(extract_job_id(f"logs/{jid}.json"), jid)
        self.assertIsNone(extract_job_id("other/file.txt"))
        self.assertIsNone(extract_job_id("logs/../secrets.json"))

    def test_summarize(self):
        doc = {"lines": [{"level": "INFO"}, {"level": "ERROR"}, {"level": "WARN"}, {"level": "INFO"}]}
        self.assertEqual(summarize(doc), {"lines": 4, "errors": 1, "warnings": 1})
        self.assertEqual(summarize({}), {"lines": 0, "errors": 0, "warnings": 0})


if __name__ == "__main__":
    unittest.main()
