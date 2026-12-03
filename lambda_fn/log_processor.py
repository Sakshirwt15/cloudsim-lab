"""AWS Lambda: triggered when a job log lands in S3 (logs/<job_id>.json).

It reads the log, counts INFO/WARN/ERROR lines and stores a summary on the
job's DynamoDB item. Env vars: TABLE_NAME.
"""
import json
import os
import re
from urllib.parse import unquote_plus

KEY_RE = re.compile(r"^logs/([0-9a-fA-F-]{36})\.json$")


def extract_job_id(key: str):
    match = KEY_RE.match(key)
    return match.group(1) if match else None


def summarize(log_doc: dict) -> dict:
    lines = log_doc.get("lines", [])
    levels = [l.get("level", "INFO") for l in lines]
    return {
        "lines": len(lines),
        "errors": levels.count("ERROR"),
        "warnings": levels.count("WARN"),
    }


def handler(event, context=None):
    import boto3  # available in the Lambda runtime

    s3 = boto3.client("s3")
    table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    processed = 0

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])
        job_id = extract_job_id(key)
        if not job_id:
            print(f"Ignoring unexpected key: {key}")
            continue

        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
        summary = summarize(json.loads(body))
        table.update_item(
            Key={"job_id": job_id},
            UpdateExpression="SET log_summary = :s",
            ExpressionAttributeValues={":s": json.dumps(summary)},
            ConditionExpression="attribute_exists(job_id)",
        )
        print(f"Job {job_id}: {summary}")
        processed += 1

    return {"processed": processed}
