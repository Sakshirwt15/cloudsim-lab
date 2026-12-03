"""Pure simulation logic: no Redis/AWS here, so it is easy to unit test."""
import random
import time

from cloudsim_common.models import now_iso


class SimulationFailed(Exception):
    """Raised when a simulated job fails. Carries the log lines produced so far."""

    def __init__(self, message: str, lines: list):
        super().__init__(message)
        self.lines = lines


def simulate(job_type, params, *, speed=1.0, failure_rate=0.0, sleep=time.sleep, rng=None):
    """Run a simulated job. Returns (log_lines, result_dict) or raises SimulationFailed."""
    rng = rng or random.Random()
    lines = []

    def log(level, msg):
        lines.append({"ts": now_iso(), "level": level, "msg": msg})

    def pause(seconds):
        sleep(seconds / max(speed, 0.01))

    handler = _HANDLERS[job_type]
    try:
        result = handler(params, log, pause, rng, failure_rate)
    except _Injected as exc:
        log("ERROR", str(exc))
        raise SimulationFailed(str(exc), lines) from exc
    log("INFO", "Job finished successfully")
    return lines, result


class _Injected(Exception):
    pass


def _maybe_fail(rng, failure_rate, message):
    if rng.random() < failure_rate:
        raise _Injected(message)


def _vm_start(params, log, pause, rng, failure_rate):
    count, itype = params["count"], params["instance_type"]
    log("INFO", f"Requesting {count} x {itype}")
    instances = []
    for n in range(count):
        log("INFO", f"Provisioning instance {n + 1}/{count}")
        pause(rng.uniform(0.5, 1.5))
        _maybe_fail(rng, failure_rate / count, "InsufficientInstanceCapacity in simulated AZ")
        instances.append({
            "id": f"i-{rng.getrandbits(40):010x}",
            "type": itype,
            "state": "running",
            "private_ip": f"10.0.{rng.randint(0, 255)}.{rng.randint(1, 254)}",
        })
        log("INFO", f"Instance {instances[-1]['id']} is running")
    return {"instances": instances}


def _load_test(params, log, pause, rng, failure_rate):
    total, conc = params["requests"], params["concurrency"]
    log("INFO", f"Starting load test: {total} requests, concurrency {conc}")
    latencies, errors = [], 0
    batches = 5
    for b in range(batches):
        pause(rng.uniform(0.4, 1.0))
        n = max(1, total // batches)
        # Higher concurrency => slightly higher latency (simple queueing effect)
        base = 40 + conc * 0.2
        batch = [max(1.0, rng.gauss(base, base * 0.25)) for _ in range(min(n, 500))]
        latencies.extend(batch)
        batch_errors = sum(1 for _ in range(min(n, 500)) if rng.random() < 0.01)
        errors += batch_errors
        log("INFO", f"Batch {b + 1}/{batches} done, {batch_errors} errors")
        if b == batches // 2:
            _maybe_fail(rng, failure_rate, "Target endpoint timed out (simulated)")
    latencies.sort()
    pick = lambda p: round(latencies[min(len(latencies) - 1, int(len(latencies) * p))], 1)
    duration_s = max(0.1, sum(latencies) / 1000 / max(conc, 1))
    return {
        "requests": total,
        "concurrency": conc,
        "p50_ms": pick(0.50),
        "p95_ms": pick(0.95),
        "p99_ms": pick(0.99),
        "error_rate_pct": round(100 * errors / max(len(latencies), 1), 2),
        "throughput_rps": round(total / duration_s, 1),
    }


def _data_processing(params, log, pause, rng, failure_rate):
    records = params["records"]
    chunks = max(1, min(10, records // 1000 or 1))
    log("INFO", f"Processing {records} records in {chunks} chunks")
    dupes = 0
    for c in range(chunks):
        pause(rng.uniform(0.3, 0.9))
        removed = int(records / chunks * rng.uniform(0.0, 0.03))
        dupes += removed
        log("INFO", f"Chunk {c + 1}/{chunks}: removed {removed} duplicates")
        if c == chunks // 2:
            _maybe_fail(rng, failure_rate, "Corrupt record batch detected (simulated)")
    return {
        "records_in": records,
        "duplicates_removed": dupes,
        "records_out": records - dupes,
        "chunks": chunks,
    }


_HANDLERS = {
    "vm_start": _vm_start,
    "load_test": _load_test,
    "data_processing": _data_processing,
}
