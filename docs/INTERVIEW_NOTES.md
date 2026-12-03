# Interview Notes (Hinglish) - isko samajh ke padho, copy-paste mat karo

Ye notes tumhare liye hain, GitHub pe public karne ke liye nahi. Har sawal ka jawab apne project
ke example ke saath dena.

## 30-second pitch
"CloudSim Lab ek mini cloud job simulation platform hai. User API se job submit karta hai, Flask API
job ko DynamoDB mein save karke Redis queue mein daalti hai, workers queue se uthake simulate karte
hain, aur logs S3 mein jaate hain. S3 upload pe ek Lambda trigger hoti hai jo log ka summary banati
hai. Sab Docker mein chalta hai, minikube pe Kubernetes manifests hain, aur GitHub Actions CI hai."

## Sawal jo zaroor aayenge

**Docker image aur container mein fark?**
Image read-only template hai (code + dependencies). Container us image ka running instance hai.
Mere project mein `api/Dockerfile` se image banti hai, compose us se container chalata hai.

**Redis queue kyun?**
API fast respond kare, kaam worker baad mein kare (async). Workers alag scale ho sakte hain:
`docker compose up --scale worker=3`. Redis `BRPOP` blocking pop use karta hai, to polling nahi karni padti.
Cache ke liye bhi use kiya: `/api/stats` 5 second cached.

**Pehle DynamoDB mein save, phir Redis mein push - kyun?**
Agar ulta karte, worker ko job id mil jaati lekin DynamoDB mein job nahi hoti. Isliye persist first.

**IAM least-privilege matlab?**
Sirf utni permission jitni zaroorat hai. `iam/app-policy.json` mein sirf mere table ke 5 actions
aur sirf `logs/*` prefix pe S3 get/put hai. `*` permission nahi.

**Liveness aur readiness probe mein fark?**
Liveness fail -> pod restart. Readiness fail -> Service se traffic hata do, restart nahi.
`/health` dependency check nahi karta; `/ready` Redis aur DynamoDB check karta hai.

**Pod, Deployment, Service kya hain?**
Pod = ek ya zyada containers ka smallest unit. Deployment = desired replicas maintain karta hai,
rolling update deta hai. Service = pods ke liye stable DNS/IP (jaise `api`, `redis`).

**Pod crash ho to kya karoge?**
`kubectl -n cloudsim get pods`, `kubectl describe pod <name>` (events, probe failures, OOMKilled),
`kubectl logs <pod> --previous`. Phir cause fix karo (config, memory limit, dependency down).

**Lambda kab trigger hoti hai?**
S3 `ObjectCreated` event pe, prefix `logs/` aur suffix `.json` filter ke saath. Lambda ka alag IAM role
hai (`lambda-policy.json`): S3 read, DynamoDB UpdateItem, CloudWatch logs.

**CI pipeline kya karti hai?**
Lint (flake8) -> unit tests -> Docker images build -> compose stack start -> `healthcheck.sh` ->
`smoke_test.sh` (real job end-to-end) -> teardown.

**Distributed system kaise hai ye?**
Stateless API replicas + multiple workers + shared state (Redis, DynamoDB, S3). Kisi bhi component
ko independently scale ya restart kar sakte ho.

**Limitations kya hain? (honest raho, ye impress karta hai)**
- Worker mid-job crash ho to job RUNNING mein atka rehta hai (fix: SQS visibility timeout ya heartbeat)
- `list_jobs` table scan karta hai (fix: GSI + pagination)
- Auth nahi hai (fix: JWT, tumne apne dusre projects mein kiya hai)
- ECS pe deploy nahi kiya; K8s concepts wahi hain, bas AWS-managed (task definition ~ pod spec)

## Resume pe ye sab tabhi likho jab ye chal chuka ho
- [ ] `./scripts/deploy.sh` se local stack chala
- [ ] `./scripts/smoke_test.sh` pass hua
- [ ] minikube pe `k8s_deploy.sh` chala
- [ ] Real AWS pe ek baar deploy kiya (S3 + DynamoDB + IAM) aur Lambda chali
- [ ] GitHub pe push karke CI green dekha

Jo checkbox tick nahi hua, resume mein uska claim mat karo.
