# Docker & Kubernetes Guide — Karnatik Organics

All container images use **multi-stage builds** and **non-root users** (`appuser` UID `10001` for FastAPI, `nginx` UID `101` for Nginx). **No secrets, keys, or passwords are baked into images or committed to Git.**

---

## 1. Local Docker Compose

### Prepare a private `.env` (git-ignored)
Create `.env` in the repository root (never commit it):
```env
MYSQL_DATABASE=karnatik_organics
MYSQL_USER=karnatik_user
MYSQL_PASSWORD=<strong-password>
MYSQL_ROOT_PASSWORD=<strong-root-password>
SECRET_KEY=<64-char-random-secret>
BOOTSTRAP_ADMIN_EMAIL=admin@karnatikorganics.local
BOOTSTRAP_ADMIN_PASSWORD=<strong-admin-password>
WEB_PORT=8080
```

### Build & Start (one command)
```powershell
docker compose up --build -d
```
- Storefront: `http://localhost:8080`
- Backend health: `http://localhost:8080/api/v1/health`
- Alembic migrations run automatically on backend startup (`RUN_MIGRATIONS=true`).

### Check Status & Logs
```powershell
docker compose ps
docker compose logs -f backend
```

### Update After Code Changes
```powershell
docker compose build --pull
docker compose up -d
```

### Backup & Restore Database
```bash
export MYSQL_PASSWORD="<your-db-password>"
./deploy/scripts/docker_backup_restore.sh backup
./deploy/scripts/docker_backup_restore.sh restore ./storage/backups/karnatik_YYYYMMDD_HHMMSS.sql.gz
```

### Stop
```powershell
docker compose down          # keeps MySQL & media volumes
docker compose down -v       # WARNING: deletes persistent volumes
```

---

## 2. Kubernetes (`k8s/`)

### Build & Load Images (example for local `kind` / Docker Desktop)
```powershell
docker build -t karnatik-backend:latest -f backend/Dockerfile .
docker build -t karnatik-frontend:latest -f frontend/Dockerfile .
# If using kind:
# kind load docker-image karnatik-backend:latest karnatik-frontend:latest
```

### Create Namespace & Private Secret
1. Copy `k8s/02-secret.template.yaml` to a private file **outside** the repo, fill in values, and apply:
```powershell
kubectl apply -f k8s/00-namespace.yaml
kubectl apply -f k8s/01-configmap.yaml
kubectl apply -f C:\private\karnatik-secret.yaml
kubectl apply -f k8s/03-storage.yaml
kubectl apply -f k8s/04-mysql.yaml
kubectl wait --for=condition=ready pod -l app=mysql -n karnatik-organics --timeout=120s
```

### Run Safe DB Migration Job Before Rollout
```powershell
kubectl apply -f k8s/05-migration-job.yaml
kubectl wait --for=condition=complete job/karnatik-db-migrate -n karnatik-organics --timeout=120s
```

### Deploy Backend, Frontend, HPA & HTTPS Ingress
```powershell
kubectl apply -f k8s/06-backend.yaml
kubectl apply -f k8s/07-frontend.yaml
kubectl apply -f k8s/08-ingress.yaml
kubectl get pods,svc,hpa,ingress -n karnatik-organics
```

### Update & Roll Back
```powershell
# Update image
kubectl set image deployment/backend backend=karnatik-backend:v2 -n karnatik-organics
kubectl rollout status deployment/backend -n karnatik-organics

# Roll back immediately if needed
kubectl rollout undo deployment/backend -n karnatik-organics
kubectl rollout undo deployment/frontend -n karnatik-organics
```

### Stop / Remove Cluster Resources
```powershell
kubectl delete namespace karnatik-organics
```
