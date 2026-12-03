"""Job persistence: DynamoDB for metadata, S3 for logs.

boto3 is imported lazily so unit tests (which use in-memory fakes) do not need it.
"""
import json
import time
from decimal import Decimal

from .config import Settings

JSON_FIELDS = ("params", "result", "log_summary")


def _clean(value):
    """DynamoDB returns Decimal; convert to int/float so Flask can jsonify."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


def _deserialize(item: dict) -> dict:
    item = _clean(item)
    for field in JSON_FIELDS:
        if isinstance(item.get(field), str):
            item[field] = json.loads(item[field])
    return item


def _serialize(fields: dict) -> dict:
    # Nested structures are stored as JSON strings (DynamoDB has no float type).
    return {k: json.dumps(v) if k in JSON_FIELDS else v for k, v in fields.items()}


def log_key(job_id: str) -> str:
    return f"logs/{job_id}.json"


class JobStore:
    def __init__(self, settings: Settings):
        import boto3

        self.settings = settings
        kwargs = {"region_name": settings.aws_region}
        if settings.aws_endpoint_url:
            kwargs["endpoint_url"] = settings.aws_endpoint_url
        self._ddb = boto3.resource("dynamodb", **kwargs)
        self._s3 = boto3.client("s3", **kwargs)
        self._table = self._ddb.Table(settings.table_name)

    # ---- setup -------------------------------------------------------
    def ensure_resources(self, retries: int = 15, delay: float = 3.0) -> None:
        last = None
        for _ in range(retries):
            try:
                self._ensure_table()
                self._ensure_bucket()
                return
            except Exception as exc:  # LocalStack may still be booting
                last = exc
                time.sleep(delay)
        raise RuntimeError(f"Could not prepare AWS resources: {last}") from last

    def _ensure_table(self) -> None:
        client = self._ddb.meta.client
        name = self.settings.table_name
        try:
            client.describe_table(TableName=name)
            return
        except client.exceptions.ResourceNotFoundException:
            pass
        client.create_table(
            TableName=name,
            KeySchema=[{"AttributeName": "job_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "job_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        client.get_waiter("table_exists").wait(TableName=name)

    def _ensure_bucket(self) -> None:
        from botocore.exceptions import ClientError

        bucket = self.settings.bucket_name
        try:
            self._s3.head_bucket(Bucket=bucket)
            return
        except ClientError:
            pass
        kwargs = {"Bucket": bucket}
        if self.settings.aws_region != "us-east-1":
            kwargs["CreateBucketConfiguration"] = {
                "LocationConstraint": self.settings.aws_region
            }
        self._s3.create_bucket(**kwargs)

    def ping(self) -> bool:
        self._ddb.meta.client.describe_table(TableName=self.settings.table_name)
        return True

    # ---- jobs --------------------------------------------------------
    def put_job(self, job: dict) -> None:
        self._table.put_item(Item=_serialize(job))

    def get_job(self, job_id: str):
        item = self._table.get_item(Key={"job_id": job_id}).get("Item")
        return _deserialize(item) if item else None

    def update_job(self, job_id: str, **fields) -> None:
        fields = _serialize(fields)
        names = {f"#k{i}": k for i, k in enumerate(fields)}
        values = {f":v{i}": v for i, v in enumerate(fields.values())}
        expr = "SET " + ", ".join(f"#k{i} = :v{i}" for i in range(len(fields)))
        self._table.update_item(
            Key={"job_id": job_id},
            UpdateExpression=expr,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
            ConditionExpression="attribute_exists(job_id)",
        )

    def list_jobs(self, limit: int = 50) -> list:
        items, kwargs = [], {}
        while True:  # demo scale: scan everything, sort in memory
            page = self._table.scan(**kwargs)
            items.extend(page.get("Items", []))
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        items.sort(key=lambda i: i.get("created_at", ""), reverse=True)
        return [_deserialize(i) for i in items[:limit]]

    def count_by_status(self) -> dict:
        counts, kwargs = {}, {
            "ProjectionExpression": "#s",
            "ExpressionAttributeNames": {"#s": "status"},
        }
        while True:
            page = self._table.scan(**kwargs)
            for item in page.get("Items", []):
                counts[item["status"]] = counts.get(item["status"], 0) + 1
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        return counts

    # ---- logs (S3) ---------------------------------------------------
    def put_logs(self, job_id: str, lines: list) -> str:
        key = log_key(job_id)
        body = json.dumps({"job_id": job_id, "lines": lines}).encode()
        self._s3.put_object(
            Bucket=self.settings.bucket_name,
            Key=key,
            Body=body,
            ContentType="application/json",
        )
        return key

    def get_logs(self, job_id: str):
        from botocore.exceptions import ClientError

        try:
            obj = self._s3.get_object(Bucket=self.settings.bucket_name, Key=log_key(job_id))
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return None
            raise
        return json.loads(obj["Body"].read())
