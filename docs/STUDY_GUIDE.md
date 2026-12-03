# STUDY GUIDE (Hinglish): aaj hi project chalao, samjho, resume update karo

## Aaj ka plan (kam time ho to Tier 1 hi kaafi hai)

| Tier | Time | Kya karna hai | Resume mein kya likh sakti ho |
|---|---|---|---|
| **1 (zaroori)** | ~2.5 ghante | Docker pe chalao + code padho + CI push | Python, Flask, Redis, Docker, Compose, DynamoDB/S3 (LocalStack), Bash, GitHub Actions |
| **2** | +45 min | `./scripts/k8s_deploy.sh` minikube pe | Kubernetes (minikube, basic deployments) |
| **3** | +1.5 ghante | Real AWS (DynamoDB, S3, IAM, Lambda) | AWS DynamoDB, S3, IAM, Lambda |

Rule: **jo step chala nahi, uska naam resume mein nahi.** LocalStack pe chalaya hai to likho "AWS services (S3, DynamoDB) via LocalStack", real AWS pe chalaya to hi sirf "AWS S3, DynamoDB, Lambda".

## Tier 1 steps

**Step 1 (30 min): chalao**
```
unzip cloudsim-lab.zip && cd cloudsim-lab
./scripts/deploy.sh
./scripts/smoke_test.sh
```
Browser mein `localhost:8080`: 3-4 jobs submit karo, status badalta dekho, ek FAILED job ke logs kholo.
Phir `docker compose up -d --scale worker=3` chalao aur 10 jobs submit karo: dekho kaise workers share karte hain.
(Windows pe bash scripts ke liye Git Bash ya WSL use karo.)

**Step 2 (90 min): padho, is order mein**
1. `README.md` ka architecture diagram: pura flow ek baar samjho
2. `common/cloudsim_common/models.py`: job kaisa dikhta hai, validation kaise hoti hai
3. `api/cloudsim_api/main.py`: `submit_job()` function line by line
4. `common/.../queue.py` aur `storage.py`: Redis `lpush/brpop`, DynamoDB `put_item/update_item`, S3 `put_object`
5. `worker/cloudsim_worker/runner.py`: `process()` aur `run_forever()`
6. `worker/.../simulator.py`: sirf upar se skim karo, ye fake kaam hai
7. `docker-compose.yml` aur `api/Dockerfile`: har line ka matlab
8. `.github/workflows/ci.yml` aur `scripts/*.sh`

**Step 3 (30 min): GitHub pe push**
Naya repo banao, push karo, Actions tab mein CI green dekho. Repo link resume mein dalo.

## Ek request ka poora safar (ye zubani yaad kar lo)
1. Browser `POST /api/jobs`, nginx `/api/` ko Flask pe proxy karta hai
2. Flask body validate karta hai, job DynamoDB mein `QUEUED` save karta hai, phir job id Redis list mein `LPUSH`
3. Worker `BRPOP` se id nikalta hai (blocking, polling nahi)
4. DynamoDB mein status `RUNNING`, simulate karta hai
5. Logs S3 mein `logs/<id>.json`, status `COMPLETED` ya `FAILED`
6. (AWS pe) S3 event Lambda ko trigger karta hai, jo `log_summary` DynamoDB mein likhti hai
7. Dashboard har 2 sec `/api/jobs` poll karta hai

## File by file, ek line mein
- `common/config.py`: saari settings environment variables se (12-factor)
- `common/models.py`: job types, params ki limits, `validate_job_request`
- `common/storage.py`: DynamoDB (metadata) + S3 (logs). `AWS_ENDPOINT_URL` set ho to LocalStack, khaali ho to real AWS
- `common/queue.py`: Redis queue + cache helper
- `api/.../main.py`: REST endpoints, `/health` (liveness) aur `/ready` (readiness)
- `api/wsgi.py`: gunicorn entrypoint, startup pe table/bucket banata hai (dev mode)
- `worker/.../runner.py`: queue loop, SIGTERM pe current job khatam karke band
- `worker/.../simulator.py`: fake VM/load-test/data jobs, random failures
- `lambda_fn/log_processor.py`: S3 trigger pe log count karke summary likhti hai
- `k8s/*.yaml`: Deployment = replicas maintain, Service = stable DNS, ConfigMap = env vars
- `iam/*.json`: least-privilege policies
- `tests/`: fakes se tests, Redis/AWS ki zaroorat nahi

## Resume bullets (tier ke hisaab se, sirf wahi lo jo ho gaya)

**Tier 1 ke baad:**
> **CloudSim Lab: Cloud Job Simulation Platform** (Python, Flask, Redis, Docker, DynamoDB, S3, GitHub Actions) | GitHub
> - Built a Flask REST API with Redis-backed job queue and scalable worker services; job metadata in DynamoDB and logs in S3 (LocalStack), orchestrated with Docker Compose
> - Wrote bash automation (build, deploy, healthcheck, smoke test) and a GitHub Actions pipeline running lint, unit tests, image builds and an end-to-end smoke test
> - Added React dashboard, liveness/readiness probes and unit tests using in-memory fakes

**Tier 2 add karo:** `- Authored Kubernetes manifests (Deployments, Services, ConfigMap, probes) and deployed on minikube`

**Tier 3 add karo:** `- Deployed on AWS with least-privilege IAM policies and an S3-triggered Lambda for log summarisation`

**Technical Skills mein line add karo** (sirf jo chalaya):
`Cloud & DevOps: Docker, Docker Compose, Kubernetes (minikube), AWS (S3, DynamoDB, Lambda, IAM), GitHub Actions, Bash`
`Other: Python, Flask, Redis`
Summary mein bhi "Python/Flask" aur "Docker" add kar do.

## Agar 6 Dec tak kuch bhi poora na ho paye
Tier 1 ka Step 1 (compose chalana) bhi ho gaya to bhi apply kar do. Resume mein Docker, Redis, Flask honestly likh sakti ho. Apply 5 Dec ko hi kar dena.
