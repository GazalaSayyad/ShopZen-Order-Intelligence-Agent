# 🛒 ShopZen — Order Intelligence Agent
## Complete Setup & Deployment Guide

---

## 📁 Your Complete File Structure


shopzen/                             ← YOUR PROJECT ROOT (keep all files here)
│
├── 📋 WHAT YOU NEED TO RUN
│   ├── main.py                      ← FastAPI server entry point
│   ├── callback_logging.py          ← Logging helper (works locally + GKE)
│   ├── requirements.txt             ← Python packages to install
│   ├── .env               ← Copy this to .env
│   └── workflow_agents/
│       ├── __init__.py              ← ⚠️ REQUIRED — marks as Python package
│       └── agent.py                 ← All 4 AI agents defined here
│
├── 🪟 WINDOWS CMD SCRIPTS (double-click to run)
│   ├── setup_local.bat              ← Run FIRST — installs everything
│   ├── run_local.bat                ← Starts backend on localhost:8080
│   └── deploy_gke.bat               ← Full GKE deployment (9 steps)
│
├── 🪟 WINDOWS POWERSHELL SCRIPTS
│   ├── setup_windows.ps1            ← PowerShell setup alternative
│   └── run_local.ps1                ← PowerShell run alternative
│
├── 🐳 DOCKER + KUBERNETES
│   ├── Dockerfile                   ← Container image blueprint
│   ├── deployment.yaml              ← GKE Deployment + LoadBalancer
│   ├── hpa.yaml                     ← Auto-scaling (1–10 pods)
│   └── substitute_deploy.py         ← Fixes deployment.yaml for Windows
│
└── 🎨 FRONTEND
    └── frontend/
        └── index.html               ← Open in browser — support dashboard UI


---

## ✅ What Was Missing (Now Fixed)

| Missing File | Why It's Needed | Status |
|---|---|---|
| `workflow_agents/__init__.py` | ADK cannot discover agents without this | ✅ Added |
| `deployment.yaml` | Kubernetes cannot deploy without this | ✅ Added |
| `substitute_deploy.py` | Windows CMD has no `envsubst` — this replaces it | ✅ Added |
| `deploy_gke.bat` | CMD-compatible deployment script | ✅ Added |
| `setup_local.bat` | CMD-compatible setup script | ✅ Added |
| `run_local.bat` | CMD-compatible local run script | ✅ Added |
| `frontend/index.html` | UI to talk to the agents | ✅ Added |
| Fixed `callback_logging.py` | Original crashes locally — now has fallback | ✅ Fixed |

---

## 🚀 PART 1 — Run Locally on Windows

### Prerequisites (install once)

**1. Python 3.11+**
```
Download: https://www.python.org/downloads/
⚠️  During install → tick "Add Python to PATH"
Verify:  python --version
```

**2. Google Cloud CLI**
```
Download: https://cloud.google.com/sdk/docs/install#windows
Run the installer → restart CMD after
Verify:  gcloud --version
```

**3. Authenticate with your GCP account**
```cmd
gcloud auth login
gcloud auth application-default login
```

---

### Step 1 — Open CMD in project folder

```
Option A: In File Explorer → navigate to shopzen folder
          → click address bar → type cmd → Enter

Option B: Press Win+R → type cmd → Enter
          → cd C:\path\to\shopzen
```

---

### Step 2 — First-time setup

```cmd
setup_local.bat
```

This will:
- ✅ Check Python and pip
- ✅ Create `.venv` virtual environment
- ✅ Install all packages from `requirements.txt`
- ✅ Create `.env` from template and open Notepad

Your `.env` already has the right values (project ID is filled in):

GOOGLE_CLOUD_PROJECT="cres-v7"
GOOGLE_CLOUD_PROJECT_NUMBER="19030"
GOOGLE_CLOUD_LOCATION="us-central1"
GOOGLE_GENAI_USE_VERTEXAI=true
MODEL="gemini-2.5-flash"

Just save and close it.

---

### Step 3 — Authenticate Application Default Credentials

cmd
gcloud auth application-default login


A browser opens → sign in → come back to CMD.
This lets the agent call Vertex AI / Gemini locally.

---

### Step 4 — Start the backend

cmd
python main.py


You will see:

[1/4] Activating virtual environment...   OK
[2/4] Loading environment variables...    OK
[3/4] Creating ticket_reports directory... OK
[4/4] Starting backend on http://localhost:8080

  Backend API : http://localhost:8080
  ADK Web UI  : http://localhost:8080
  Frontend    : Open frontend\index.html in browser

INFO: Uvicorn running on http://0.0.0.0:8080
INFO: Application startup complete.


⚠️ **Keep this CMD window open.** Do not close it.

---

### Step 5 — Open the Frontend

1. Browser opens with the ShopZen Support Dashboard
2. Click **⚙ API Config** → set URL to `http://localhost:8080` → Save

---

### Step 6 — Test with a complaint

Click one of the demo orders in the sidebar, or type:
```
My order ORD-1001 hasn't arrived. It was due 2 days ago. Please help.
```

Click **→ Investigate**

Watch the 4 agents run:
```
👋 support_greeter       → captures complaint
🔍 order_investigator    → fetches order + carrier data
⚖  resolution_drafter    → decides REFUND / RESHIP / ESCALATE
📄 ticket_reporter       → saves closure report to ticket_reports/
```

✅ **Local setup complete!**

---

## ☁️ PART 2 — Deploy to Google Kubernetes Engine

### Option A — Automated (CMD batch file)

```cmd
deploy_gke.bat
```

This runs all 9 steps automatically and waits for you at each stage.

---

### Deployement  Step by Step in CMD

Open a **new CMD window** in the project folder.

---

#### Step 1 — Authenticate
```cmd
gcloud auth login
gcloud config set project cres-v7
```

---

#### Step 2 — Enable APIs
```cmd
gcloud services enable container.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com aiplatform.googleapis.com
```

Wait for: `Operation finished successfully`

---

#### Step 3 — Create GKE Cluster
```cmd
gcloud container clusters create-auto order-agent-cluster --location=us-central1 --project=orderrproject-v7
```

⏳ **5–10 minutes** — keep the window open.

---

#### Step 4 — Connect kubectl
```cmd
gcloud container clusters get-credentials order-agent-cluster --location=us-central1 --project=orderrproject-v7
```

Verify:
```cmd
kubectl get nodes
```

You should see cluster nodes listed with status `Ready`.

---

#### Step 5 — Create Artifact Registry
```cmd
gcloud artifacts repositories create order-agent-repo --repository-format=docker --location=us-central1 --project=orderrproject-v7
```

---

#### Step 6 — Build and Push Container Image
```cmd
gcloud builds submit --tag us-central1-docker.pkg.dev/orderrproject-v7/order-agent-repo/order-agent:latest --project=orderrproject-v7 .
```

⚠️ The `.` at the end is important — it means "use current folder".

⏳ **2–3 minutes.** Watch build logs stream in CMD.

Verify image exists:
```cmd
gcloud artifacts docker images list us-central1-docker.pkg.dev/orderrproject-v7/order-agent-repo
```

---

#### Step 7 — Configure Workload Identity
```cmd
kubectl create serviceaccount order-agent-sa
```

```cmd
gcloud projects add-iam-policy-binding projects/orderrproject-v7 --role=roles/aiplatform.user --member=principal://iam.googleapis.com/projects/190025430/locations/global/workloadIdentityPools/creste-v7.svc.id.goog/subject/ns/default/sa/order-agent-sa --condition=None
```

---

#### Step 8 — Apply Kubernetes Manifests
```cmd
python substitute_deploy.py
```

You will see:
```
✅ deployment_final.yaml created
   Image: us-central1-docker.pkg.dev/orderrproject-v7/...
```

Now apply:
```cmd
kubectl apply -f deployment_final.yaml
kubectl apply -f hpa.yaml
```

---

#### Step 9 — Watch Pods Start
```cmd
kubectl get pods -l=app=order-agent --watch
```

Wait for `Running`:
```
NAME                         READY   STATUS              RESTARTS
order-agent-7d9f8-abc        0/1     Pending             0    ← provisioning node
order-agent-7d9f8-abc        0/1     ContainerCreating   0    ← pulling image
order-agent-7d9f8-abc        1/1     Running             0    ← ✅ LIVE!
```

Press `Ctrl+C` to stop watching.

---

#### Step 10 — Get External IP
```cmd
kubectl get service order-agent
```

```
NAME          TYPE           CLUSTER-IP     EXTERNAL-IP      PORT(S)
order-agent   LoadBalancer   10.120.1.234   34.xxx.xxx.xxx   80:31234/TCP
```

If `EXTERNAL-IP` shows `<pending>` → wait 2 minutes → run again.

---

#### Step 11 — Check Autoscaler
```cmd
kubectl get hpa order-agent-hpa
```

```
NAME              TARGETS   MINPODS   MAXPODS   REPLICAS
order-agent-hpa   3%/50%    1         10        1
```

Automatically scales 1→10 pods under load.

---

#### Step 12 — Update Frontend to GKE
1. Open `frontend` in browser
2. Click **⚙ API Config**
3. Change URL from `http://localhost:8080` to `http://34.xxx.xxx.xxx`
4. Click **Save & Test** — status dot turns 🟢 green

**Your agents are now live on Kubernetes!** 🎉

---

## 🔍 Useful Monitoring Commands

```cmd
REM View live logs from your pod
kubectl logs -l app=order-agent --tail=50 -f

REM Check deployment rollout status
kubectl rollout status deployment/order-agent

REM Describe pod for debugging
kubectl describe pod -l app=order-agent

REM Check all running resources
kubectl get all

REM Restart the deployment (e.g. after code update)
kubectl rollout restart deployment/order-agent
```

---

## 🔄 Updating the Code (after first deploy)

```cmd
REM 1. Make your code changes

REM 2. Rebuild and push new image
gcloud builds submit --tag us-central1-docker.pkg.dev/orderrproject-v7/order-agent-repo/order-agent:latest --project=orderrproject-v7 .

REM 3. Restart deployment to pull new image
kubectl rollout restart deployment/order-agent

REM 4. Watch new pod come up
kubectl get pods --watch
```

---

## 🧹 Cleanup — Stop GCP Charges

```cmd
gcloud container clusters delete order-agent-cluster --location=us-central1 --quiet
gcloud artifacts repositories delete order-agent-repo --location=us-central1 --quiet
```

---

## ❓ Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `python not recognized` | Python not in PATH | Reinstall Python, tick "Add to PATH", restart CMD |
| `No module named google.adk` | venv not activated | Run `call .venv\Scripts\activate.bat` |
| `DefaultCredentialsError` | Not authenticated | Run `gcloud auth application-default login` |
| `workflow_agents not found` | Missing `__init__.py` | Check `workflow_agents\__init__.py` exists |
| `Address already in use` | Port 8080 taken | Close other server or use `--port 8081` |
| Pod stuck `Pending` | GKE provisioning nodes | Wait 3–5 min, normal for Autopilot |
| `EXTERNAL-IP <pending>` | LoadBalancer not ready | Wait 2 min, run `kubectl get service order-agent` again |
| `Permission denied` Vertex AI | IAM not set | Run Step 7 (Workload Identity) again |
| `ALREADY_EXISTS` on cluster create | Cluster exists | Skip Step 3, go to Step 4 |
| `ALREADY_EXISTS` on repo create | Repo exists | Skip Step 5, go to Step 6 |

---

## 📋 Quick Reference — All Commands

```


GKE DEPLOY:
  gcloud auth login
  gcloud config set project orderrproject-v7
  gcloud services enable container.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com aiplatform.googleapis.com
  gcloud container clusters create-auto order-agent-cluster --location=us-central1 --project=orderrproject-v7
  gcloud container clusters get-credentials order-agent-cluster --location=us-central1 --project=orderrproject-v7
  kubectl get nodes
  gcloud artifacts repositories create order-agent-repo --repository-format=docker --location=us-central1 --project=orderrproject-v7
  gcloud builds submit --tag us-central1-docker.pkg.dev/orderrproject-v7/order-agent-repo/order-agent:latest --project=orderrproject-v7 .

  gcloud artifacts docker images list us-central1-docker.pkg.dev/orderrproject-v7/order-agent-repo --project=orderrproject-v7

  kubectl create serviceaccount order-agent-sa

  gcloud iam workload-identity-pools list --location=global --project=orderrproject-v7

  
  gcloud projects add-iam-policy-binding orderrproject-v7 --role=roles/aiplatform.user --member="principal://iam.googleapis.com/projects/900228595430/locations/global/workloadIdentityPools/orderrproject-v7.svc.id.goog/subject/ns/default/sa/order-agent-sa"
  
  gcloud artifacts docker images list us-central1-docker.pkg.dev/orderrproject-v7/order-agent-repo

  kubectl apply -f deployment.yaml
  kubectl describe rs order-agent-7f99977dcb
  
  kubectl describe deployment order-agent
  kubectl get svc order-agent --watch

  kubectl get svc order-agent  ← get EXTERNAL-IP



CLEANUP:
  gcloud container clusters delete order-agent-cluster --location=us-central1 --quiet
  gcloud artifacts repositories delete order-agent-repo --location=us-central1 --quiet
```
