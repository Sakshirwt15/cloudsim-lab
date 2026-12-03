"""Central configuration, read from environment variables (12-factor style)."""
import os
from dataclasses import dataclass


def _bool(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    aws_region: str = "us-east-1"
    # Empty string => talk to real AWS. Set to http://localstack:4566 for local dev.
    aws_endpoint_url: str = ""
    table_name: str = "cloudsim-jobs"
    bucket_name: str = "cloudsim-logs"
    redis_url: str = "redis://localhost:6379/0"
    queue_name: str = "cloudsim:jobs"
    # Create the DynamoDB table / S3 bucket on startup (dev only; real AWS
    # should use least-privilege IAM without create permissions).
    auto_create_resources: bool = True
    # Simulation speed multiplier (higher = faster jobs) and failure injection.
    sim_speed: float = 1.0
    failure_rate: float = 0.1
    stats_cache_ttl: int = 5

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get
        return cls(
            aws_region=e("AWS_REGION", cls.aws_region),
            aws_endpoint_url=e("AWS_ENDPOINT_URL", cls.aws_endpoint_url),
            table_name=e("DYNAMODB_TABLE", cls.table_name),
            bucket_name=e("S3_BUCKET", cls.bucket_name),
            redis_url=e("REDIS_URL", cls.redis_url),
            queue_name=e("QUEUE_NAME", cls.queue_name),
            auto_create_resources=_bool(e("AUTO_CREATE_RESOURCES", "true")),
            sim_speed=float(e("SIM_SPEED", cls.sim_speed)),
            failure_rate=float(e("FAILURE_RATE", cls.failure_rate)),
            stats_cache_ttl=int(e("STATS_CACHE_TTL", cls.stats_cache_ttl)),
        )
