# CloudSim Lab: Mini Cloud Job Simulation Platform

A small, cloud-native platform where users submit simulated cloud jobs (start VMs, run load tests,
process datasets). Jobs are queued in **Redis**, executed by scalable **workers**, tracked in
**DynamoDB**, and their logs are stored in **S3**. An S3-triggered **Lambda** summarises each log.
Everything is containerised with **Docker**, deployable on **Kubernetes (minikube)**, and built/tested
by **GitHub Actions**.

## Architecture

```
                    +-----------+     POST /api/jobs      +-----------+
   Browser  ------> |  Frontend | ----------------------> |  Flask    |
   (React)          |  (nginx)  |   /api/* reverse proxy  |  API      |
                    +-----------+                         +-----+-----+
                                                                |
                         1. put job item (QUEUED)               | 2. push job_id
                    +------------------+                  +-----v-----+
                    |    DynamoDB      | <----------------+   Redis   |  (queue + stats cache)
                    |  (job metadata)  |                  +-----+-----+
                    +--------^---------+                        | 3. BRPOP
                             | 4. RUNNING / COMPLETED / FAILED  |
                             +------------------+---------------v-----+
                                                |  Worker (N copies)  |
                                                +---------+-----------+
                                                          | 5. put logs/<id>.json
                                                    +-----v-----+   6. S3 event   +--------------+
                                                    |    S3     | --------------> |    Lambda    |
                                                    |  (logs)   |                 | log_processor|
                                                    +-----------+                 +------+-------+
                                                                         7. write log_summary to DynamoDB
```

| Component | Tech | Why |
|---|---|---|
| API | Python, Flask, Gunicorn | REST endpoints, validation, health/readiness probes |
| Queue + cache | Redis | Decouples API from workers; caches `/api/stats` |
| Workers | Python | Horizontally scalable consumers with graceful shutdown |
| Metadata | DynamoDB | Serverless key-value store for job state |
| Logs | S3 | Durable object storage for job logs |
| Post-processing | AWS Lambda | Event-driven log summary on S3 upload |
| Frontend | React (CDN build) + nginx | Dashboard, auto-refresh every 2s |
| Containers | Docker, Docker Compose | One-command local stack |
| Orchestration | Kubernetes (minikube) | Deployments, Services, probes, ConfigMap |
| CI | GitHub Actions | Lint, unit tests, image build, end-to-end smoke test |
| Scripts | Bash | build, deploy, healthcheck, smoke test, S3 backup, Lambda deploy |
| Security | IAM least-privilege policies | `iam/*.json` |

## Quick start (Docker Compose + LocalStack, no AWS account needed)

Prerequisites: Docker with Compose v2.

```bash
./scripts/deploy.sh          # builds images, starts everything, waits until healthy
# Dashboard: http://localhost:8080      API: http://localhost:5000
./scripts/smoke_test.sh      # submits a job end-to-end
docker compose up -d --scale worker=3   # scale workers
./scripts/deploy.sh logs     # follow logs
./scripts/deploy.sh down     # stop
```

LocalStack is a local fake of AWS (S3 and DynamoDB). The image is pinned to `3.8.1` because newer
LocalStack releases require an auth token.

## API

| Method | Path | Description |
|---|---|---|
| POST | `/api/jobs` | Submit a job. Returns `202` with the job |
| GET | `/api/jobs?status=&limit=` | List jobs (newest first) |
| GET | `/api/jobs/<id>` | Job details and result |
| GET | `/api/jobs/<id>/logs` | Log lines from S3 |
| GET | `/api/stats` | Counts by status and queue length (Redis-cached, 5s) |
| GET | `/health` | Liveness (process is up) |
| GET | `/ready` | Readiness (Redis and DynamoDB reachable) |

```bash
curl -X POST localhost:5000/api/jobs -H 'Content-Type: application/json' \
  -d '{"type":"load_test","params":{"requests":5000,"concurrency":50}}'
```

Job types and params: `vm_start` (`count` 1-10, `instance_type`), `load_test` (`requests`,
`concurrency`), `data_processing` (`records`). About 10% of jobs fail on purpose
(`FAILURE_RATE`) so you can see the FAILED path and its logs.

## Tests

```bash
PYTHONPATH=common:api:worker:. python3 -m unittest discover -s tests -t . -v
```

Unit tests use in-memory fakes for Redis and AWS (`tests/fakes.py`), so they run with only Flask
installed. CI additionally builds the images, starts the full stack and runs `scripts/smoke_test.sh`.

## Kubernetes (minikube)

```bash
./scripts/k8s_deploy.sh              # starts minikube, builds images inside it, applies k8s/
minikube service frontend -n cloudsim   # open the dashboard
kubectl -n cloudsim get pods
kubectl -n cloudsim scale deployment/worker --replicas=5
kubectl -n cloudsim logs deployment/worker -f
./scripts/k8s_deploy.sh delete
```

The manifests include: Namespace, ConfigMap, Deployments (API x2 with liveness and readiness probes,
workers x2, Redis, LocalStack, frontend), and Services. If the LocalStack pod restarts its data is
lost (it is in-memory); restart the API and worker pods to recreate the table and bucket.

## Using real AWS

1. Create an IAM user for the app. Attach `iam/app-policy.json` after replacing `REGION`,
   `ACCOUNT_ID` and `YOUR_BUCKET`.
2. Create the table and bucket yourself (the policy intentionally has no create permissions):
   ```bash
   aws dynamodb create-table --table-name cloudsim-jobs \
     --attribute-definitions AttributeName=job_id,AttributeType=S \
     --key-schema AttributeName=job_id,KeyType=HASH --billing-mode PAY_PER_REQUEST --region ap-south-1
   aws s3api create-bucket --bucket cloudsim-logs-<unique> --region ap-south-1 \
     --create-bucket-configuration LocationConstraint=ap-south-1
   ```
3. In `.env`: empty `AWS_ENDPOINT_URL=`, real keys, `AWS_REGION`, `S3_BUCKET`,
   `AUTO_CREATE_RESOURCES=false`.
4. Run without LocalStack: `docker compose up -d --build --no-deps redis api worker frontend`
5. **Set a budget alert** in AWS Billing first. DynamoDB on-demand, S3 and Lambda at this scale
   stay within or near the free tier.

### Deploy the Lambda

```bash
aws iam create-role --role-name cloudsim-lambda-role \
  --assume-role-policy-document file://iam/lambda-trust-policy.json
aws iam put-role-policy --role-name cloudsim-lambda-role --policy-name cloudsim-lambda \
  --policy-document file://iam/lambda-policy.json      # edit placeholders first
export LAMBDA_ROLE_ARN=arn:aws:iam::<ACCOUNT_ID>:role/cloudsim-lambda-role
export S3_BUCKET=cloudsim-logs-<unique> AWS_REGION=ap-south-1
./scripts/deploy_lambda.sh
```

After deployment each finished job gains a `log_summary` (`lines`, `errors`, `warnings`) in
DynamoDB, visible in the dashboard's job detail panel.

## Other scripts

- `scripts/build.sh [tag]`: build all three images
- `scripts/healthcheck.sh [url] [timeout]`: wait for `/ready`
- `scripts/backup_logs.sh`: `aws s3 sync` all logs into a timestamped tarball

## Project layout

```
common/        shared config, models/validation, DynamoDB+S3 store, Redis queue
api/           Flask app (factory pattern) + Dockerfile
worker/        simulator (pure logic) + runner (queue loop) + Dockerfile
frontend/      React dashboard + nginx reverse proxy + Dockerfile
lambda_fn/     S3-triggered log processor
k8s/           Kubernetes manifests
iam/           least-privilege IAM policies
scripts/       bash automation
tests/         unit tests (fakes, no external services)
.github/       CI workflow
```

## Design notes

- **Persist before enqueue:** the API writes the job to DynamoDB first, then pushes to Redis, so a
  worker never sees an id it cannot find.
- **Idempotent workers:** a job is only processed if its status is `QUEUED`, so a duplicate queue
  message does not re-run it.
- **Graceful shutdown:** workers handle SIGTERM and finish the current job (matches Kubernetes
  `terminationGracePeriodSeconds`).
- **Liveness vs readiness:** `/health` never touches dependencies (so a Redis blip does not restart
  pods); `/ready` does (so traffic is withheld until dependencies work).
- **Known limitations:** `list_jobs` scans the table (fine for a demo; production would use a GSI or
  pagination), there is no auth, and a worker crash mid-job leaves it in RUNNING (production would add
  a visibility timeout or use SQS).
