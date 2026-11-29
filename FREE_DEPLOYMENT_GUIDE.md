# 🚀 GSM-OS Zero-Cost Production Deployment Guide

This guide details how to deploy the entire **GSM-OS** stack (Backend API, React Frontend, Vector Memory, Knowledge Graph, Cache, and LLM Inference) **100% free forever** with **zero dollars spent** and **no credit card required** on any service.

---

## 🏛️ Free Cloud Architecture Overview

| Component | Free Cloud Provider | Free Tier Limits | Credit Card Required? |
|---|---|---|---|
| **Frontend** | [Vercel](https://vercel.com) / [Cloudflare Pages](https://pages.cloudflare.com) | Unlimited traffic, automatic CI/CD, SSL | ❌ No |
| **Backend API** | [Render](https://render.com) / [Railway](https://railway.app) | 512MB RAM, automatic TLS, Git webhooks | ❌ No |
| **LLM Inference** | [Groq Cloud](https://console.groq.com) | 14,400 req/day (Llama 3.3 70B & 3.1 8B) | ❌ No |
| **Vector DB** | [Qdrant Cloud](https://cloud.qdrant.io) | 1 permanent cluster, 1GB RAM, 0.5 vCPU | ❌ No |
| **Knowledge Graph** | [Neo4j AuraDB](https://neo4j.com/cloud/platform/aura-graph-database/) | 1 instance (200k nodes, 400k relationships) | ❌ No |
| **Redis & Queue** | [Upstash](https://upstash.com) *(Optional)* | 10,000 commands/day *(or run standalone)* | ❌ No |
| **Text Embeddings** | [HuggingFace Inference](https://huggingface.co/settings/tokens) | Free User Access Token for MiniLM-L6-v2 | ❌ No |
| **Relational DB** | SQLite *(embedded)* or [Neon](https://neon.tech) | Local volume or 0.5GB serverless Postgres | ❌ No |

---

## 🔑 Step 1: Obtain Your Free API Keys & Cloud Database Credentials

All steps take less than 5 minutes total:

### 1.1 Groq Cloud API Key (LLM Inference)
1. Go to [https://console.groq.com/keys](https://console.groq.com/keys) and sign in with GitHub or Google.
2. Click **Create API Key**.
3. Name it `GSM-OS` and copy the generated key (`gsk_...`).

### 1.2 Qdrant Cloud Free Tier (Vector Search)
1. Go to [https://cloud.qdrant.io](https://cloud.qdrant.io) and register with GitHub or Google.
2. Click **Create Cluster**, choose the **Free Forever** tier (1GB RAM, AWS region of your choice).
3. Under cluster settings, copy:
   - **Cluster URL**: `https://<cluster-id>.<region>.aws.cloud.qdrant.io:6333`
   - **API Key**: Under the **Data Access Control** tab, click **Create API Key** and copy it.

### 1.3 Neo4j AuraDB Free Tier (Knowledge Graph)
1. Go to [https://console.neo4j.io](https://console.neo4j.io).
2. Click **New Instance** and choose **AuraDB Free** (Instance type: Free).
3. Name your instance (e.g. `gsm-graph`).
4. **Important**: Download or copy the generated password and connection URI (e.g., `neo4j+s://<instance-id>.databases.neo4j.io`).
   - Username: `neo4j`
   - Database name: `neo4j`

### 1.4 HuggingFace Free Token (Remote Embeddings)
1. Go to [https://huggingface.co/settings/tokens](https://huggingface.co/settings/tokens).
2. Click **Create new token**, choose **Read** permissions, and copy the token (`hf_...`).

### 1.5 Upstash Serverless Redis *(Optional)*
1. Go to [https://console.upstash.com/redis](https://console.upstash.com/redis).
2. Click **Create Database**, select the free tier, and choose your preferred region.
3. Under **Connect to your database**, select **redis-py** and copy the `rediss://...` connection string.
*(Note: If omitted, GSM-OS automatically operates in local async event-loop mode at zero cost).*

---

## ⚙️ Step 2: Deploy the Backend on Render (1-Click or Manual)

### Option A: Using the Blueprint (`render.yaml`)
1. Fork or push this repository to your GitHub account.
2. Sign in to [Render](https://dashboard.render.com).
3. Click **New +** $\to$ **Blueprint**.
4. Select your forked repository. Render reads `render.yaml` and auto-configures the Web Service.
5. In the Environment Variables prompt, fill in:
   - `GROQ_API_KEY`: Your Groq key from Step 1.1
   - `QDRANT_URL`: Your Qdrant Cloud URL from Step 1.2
   - `QDRANT_API_KEY`: Your Qdrant API key from Step 1.2
   - `NEO4J_URI`: Your Neo4j AuraDB URI (`neo4j+s://...`) from Step 1.3
   - `NEO4J_PASSWORD`: Your AuraDB password from Step 1.3
   - `HUGGINGFACE_API_KEY`: Your HF token from Step 1.4
   - `REDIS_URL`: *(Optional)* Your Upstash URL from Step 1.5
6. Click **Apply**. Render will build and deploy your API.
7. Once deployed, note your service URL: `https://gsm-os-backend.onrender.com`.

### Option B: Deploy via Docker (`Dockerfile.free`)
If deploying to Railway, Fly.io, or Render Docker:
1. Select Docker as runtime.
2. Set Dockerfile path to `Dockerfile.free`.
3. Set the environment variables listed in `.env.free.example`.
4. The service will build in under 60 seconds and use ~150MB of RAM.

---

## 💻 Step 3: Deploy the Frontend on Vercel

1. Go to [https://vercel.com](https://vercel.com) and click **Add New...** $\to$ **Project**.
2. Select your GitHub repository.
3. In the project setup:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
4. Expand **Environment Variables** and add:
   - `VITE_API_URL`: Your backend URL from Step 2 (e.g. `https://gsm-os-backend.onrender.com`)
5. Click **Deploy**.
6. Vercel will build and assign you a free production domain: `https://gsm-os.vercel.app`.

---

## 👤 Step 4: Create Your Admin Account

In production mode, default test credentials are completely removed for security.

Create your initial administrator account using either:

### Method 1: Via the Render Shell CLI
1. Open the **Shell** tab on your Render dashboard.
2. Run:
   ```bash
   gsm create-admin --email "admin@yourdomain.com" --password "YourStrongPassword123!" --name "Lead Investigator"
   ```

### Method 2: Via Self-Registration
1. Navigate to your deployed frontend (`https://gsm-os.vercel.app`).
2. Switch to the **Register** tab and sign up with your email and password.
3. The platform immediately creates your researcher session with full access to literature discovery, contradiction detection, and the automated paper publishing suite!

---

## 🔍 Step 5: Verification & Production Health Checks

Test that all components are connected and operational:

```bash
# 1. Basic Health Check
curl https://gsm-os-backend.onrender.com/health
# Response: {"status":"healthy","version":"0.1.0",...}

# 2. Comprehensive Readiness Probe (verifies live Neo4j, Qdrant, and SQLite)
curl https://gsm-os-backend.onrender.com/health/readiness
# Response: {"status":"ready","checks":{"database":"up","qdrant":"up","neo4j":"up"}}
```

You are now ready to run real autonomous scientific discoveries, detect domain bottlenecks, and synthesize full research papers with zero ongoing infrastructure costs!
