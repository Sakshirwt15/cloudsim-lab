"""Job model, statuses and request validation."""
import uuid
from datetime import datetime, timezone

QUEUED, RUNNING, COMPLETED, FAILED = "QUEUED", "RUNNING", "COMPLETED", "FAILED"
STATUSES = (QUEUED, RUNNING, COMPLETED, FAILED)

INSTANCE_TYPES = ("t3.micro", "t3.small", "t3.medium", "m5.large")

# job type -> {param: (default, min, max)}
INT_PARAMS = {
    "vm_start": {"count": (1, 1, 10)},
    "load_test": {"requests": (1000, 1, 100_000), "concurrency": (10, 1, 500)},
    "data_processing": {"records": (10_000, 1, 1_000_000)},
}
JOB_TYPES = tuple(INT_PARAMS)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_job_request(payload) -> tuple:
    """Validate a POST /api/jobs body. Returns (job_type, params) or raises ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("Body must be a JSON object")
    job_type = payload.get("type")
    if job_type not in JOB_TYPES:
        raise ValueError(f"'type' must be one of {list(JOB_TYPES)}")
    raw = payload.get("params")
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("'params' must be an object")

    params = {}
    for name, (default, lo, hi) in INT_PARAMS[job_type].items():
        value = raw.get(name, default)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"'{name}' must be an integer")
        if not lo <= value <= hi:
            raise ValueError(f"'{name}' must be between {lo} and {hi}")
        params[name] = value

    if job_type == "vm_start":
        itype = raw.get("instance_type", "t3.micro")
        if itype not in INSTANCE_TYPES:
            raise ValueError(f"'instance_type' must be one of {list(INSTANCE_TYPES)}")
        params["instance_type"] = itype

    unknown = set(raw) - set(params)
    if unknown:
        raise ValueError(f"Unknown params: {sorted(unknown)}")
    return job_type, params


def new_job(job_type: str, params: dict) -> dict:
    return {
        "job_id": str(uuid.uuid4()),
        "type": job_type,
        "params": params,
        "status": QUEUED,
        "created_at": now_iso(),
    }
