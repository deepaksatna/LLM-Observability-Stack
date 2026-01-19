# LLM Observability Stack - Deployment Steps
Author: Deepak Soni

## Overview
This document details all steps to deploy and access the LLM Observability Stack on OKE.

---

## Step 1: Copy Project Files to FSS

```bash
# SSH to bastion
SSH_KEY="<path-to-ssh-key>"
ssh -i "$SSH_KEY" opc@<BASTION_IP>

# Create directory on FSS
mkdir -p /mnt/coecommonfss/llmcore/2026-LLM-Observability-Stack

# Copy files (from local machine)
scp -r /path/to/2026-LLM-Observability-Stack/* opc@<BASTION_IP>:/mnt/coecommonfss/llmcore/2026-LLM-Observability-Stack/
```

---

## Step 2: Fix Image Names for CRI-O

**Why:** OKE uses CRI-O container runtime which requires fully qualified image names (docker.io prefix).

```bash
# Fix image names in deployment files
sed -i 's|image: prom/prometheus:|image: docker.io/prom/prometheus:|g' deployments/prometheus/03-prometheus-deployment.yaml
sed -i 's|image: prom/alertmanager:|image: docker.io/prom/alertmanager:|g' deployments/alertmanager/02-alertmanager-deployment.yaml
sed -i 's|image: grafana/grafana:|image: docker.io/grafana/grafana:|g' deployments/grafana/03-grafana-deployment.yaml
```

---

## Step 3: Fix Grafana Alerting Configuration

**Why:** Grafana 10.x doesn't allow both legacy and unified alerting enabled simultaneously.

Edit `deployments/grafana/01-grafana-config.yaml`:
```yaml
[alerting]
enabled = false    # Disable legacy alerting

[unified_alerting]
enabled = true     # Enable unified alerting only
```

---

## Step 4: Deploy Components

```bash
cd /mnt/coecommonfss/llmcore/2026-LLM-Observability-Stack

# 1. Create namespace and RBAC
kubectl apply -f deployments/common/

# 2. Deploy DCGM Exporter (GPU metrics - runs on all GPU nodes)
kubectl apply -f deployments/dcgm-exporter/

# 3. Deploy Prometheus
kubectl apply -f deployments/prometheus/

# 4. Deploy AlertManager
kubectl apply -f deployments/alertmanager/

# 5. Deploy Grafana
kubectl apply -f deployments/grafana/
```

---

## Step 5: Verify Deployment

```bash
# Check all pods are running
kubectl get pods -n llm-observability

# Expected output:
# NAME                            READY   STATUS
# alertmanager-xxx                1/1     Running
# dcgm-exporter-xxx (per node)    1/1     Running
# grafana-xxx                     1/1     Running
# prometheus-xxx                  1/1     Running
```

---

## Step 6: Access Services

### Option A: Port-Forward via Bastion (Recommended)

**Why:** Worker nodes are on private subnet, bastion provides access.

```bash
# SSH to bastion and start port-forwards
ssh -i "$SSH_KEY" opc@<BASTION_IP>

# Start port-forwards (bind to 0.0.0.0 for external access)
nohup kubectl port-forward svc/prometheus-external 9090:9090 -n llm-observability --address=0.0.0.0 &
nohup kubectl port-forward svc/grafana-external 3000:3000 -n llm-observability --address=0.0.0.0 &
nohup kubectl port-forward svc/alertmanager-external 9093:9093 -n llm-observability --address=0.0.0.0 &
```

Access URLs:
- Prometheus: http://<BASTION_IP>:9090
- Grafana: http://<BASTION_IP>:3000 (admin/admin)
- AlertManager: http://<BASTION_IP>:9093

### Option B: SSH Tunnel from Local Machine

```bash
ssh -L 9090:10.0.10.75:30090 \
    -L 3000:10.0.10.75:30030 \
    -L 9093:10.0.10.75:30093 \
    -i "$SSH_KEY" opc@<BASTION_IP>
```

Access via localhost:
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000
- AlertManager: http://localhost:9093

### Option C: LoadBalancer (if OCI LB is configured)

```bash
# Change services to LoadBalancer type
kubectl patch svc prometheus-external -n llm-observability -p '{"spec": {"type": "LoadBalancer"}}'
kubectl patch svc grafana-external -n llm-observability -p '{"spec": {"type": "LoadBalancer"}}'
kubectl patch svc alertmanager-external -n llm-observability -p '{"spec": {"type": "LoadBalancer"}}'

# Wait for external IPs
kubectl get svc -n llm-observability
```

---

## Step 7: Deploy Inference Server (vLLM)

**Why:** To collect GPU metrics during LLM inference.

```bash
# Fix image name for CRI-O
sed -i 's|image: vllm/vllm-openai:|image: docker.io/vllm/vllm-openai:|g' \
    /mnt/coecommonfss/llmcore/2026-NIM-vLLM_LLM/llm-inference-benchmark/deployments/vllm/01-vllm-llama.yaml

# Deploy vLLM (uses models from FSS)
kubectl apply -f /mnt/coecommonfss/llmcore/2026-NIM-vLLM_LLM/llm-inference-benchmark/deployments/vllm/01-vllm-llama.yaml

# Wait for model to load
kubectl logs -f -n nim-bench -l app=vllm-llama
```

---

## Step 8: Run Inference Benchmark

```bash
# Test inference
kubectl exec -n nim-bench deployment/vllm-llama -- curl -s http://localhost:8000/v1/completions \
    -H "Content-Type: application/json" \
    -d '{"model":"llama-3-8b-instruct","prompt":"Explain GPU memory management","max_tokens":100}'
```

---

## Step 9: Query GPU Metrics

```bash
# GPU Utilization
kubectl exec -n llm-observability deployment/prometheus -- \
    wget -qO- 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_GPU_UTIL'

# GPU Memory
kubectl exec -n llm-observability deployment/prometheus -- \
    wget -qO- 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_FB_USED'

# GPU Temperature
kubectl exec -n llm-observability deployment/prometheus -- \
    wget -qO- 'http://localhost:9090/api/v1/query?query=DCGM_FI_DEV_GPU_TEMP'
```

---

## Cleanup

```bash
# Delete inference server
kubectl delete -f /mnt/coecommonfss/llmcore/2026-NIM-vLLM_LLM/llm-inference-benchmark/deployments/vllm/

# Delete observability stack
kubectl delete -f deployments/grafana/
kubectl delete -f deployments/alertmanager/
kubectl delete -f deployments/prometheus/
kubectl delete -f deployments/dcgm-exporter/
kubectl delete -f deployments/common/
```

---

## Troubleshooting

### Issue: ImageInspectError / ImagePullBackOff
**Cause:** CRI-O requires fully qualified image names
**Fix:** Add `docker.io/` prefix to image names

### Issue: Grafana CrashLoopBackOff with alerting error
**Cause:** Both legacy and unified alerting enabled
**Fix:** Set `[alerting] enabled = false` in grafana.ini

### Issue: LoadBalancer External-IP stuck on <pending>
**Cause:** OCI LoadBalancer not provisioned or quota limit
**Fix:** Use NodePort with port-forward instead

### Issue: Cannot access services from browser
**Cause:** Worker nodes on private subnet
**Fix:** Use kubectl port-forward via bastion host

---

## Architecture Reference

```
┌─────────────────────────────────────────────────────────────┐
│                     Bastion (<BASTION_IP>)                │
│                     Port-Forward Gateway                     │
└─────────────────────────┬───────────────────────────────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
        ▼                 ▼                 ▼
┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│  Prometheus   │ │    Grafana    │ │ AlertManager  │
│  :30090       │ │    :30030     │ │    :30093     │
└───────┬───────┘ └───────────────┘ └───────────────┘
        │
        ▼
┌───────────────────────────────────────────────────┐
│              DCGM Exporter (DaemonSet)            │
│         Node 10.0.10.75    Node 10.0.10.101       │
│         GPU 0, GPU 1       GPU 0, GPU 1           │
└───────────────────────────────────────────────────┘
```

---

## FSS Directory Structure

```
/mnt/coecommonfss/llmcore/
├── 2026-LLM-Observability-Stack/
│   ├── deployments/
│   ├── prometheus-data/     # Persistent metrics storage
│   ├── grafana-data/        # Persistent dashboards
│   └── alertmanager-data/   # Alert state
└── 2026-NIM-vLLM_LLM/
    ├── models/
    │   ├── llama-3-8b-instruct/
    │   └── pixtral-12b/
    └── llm-inference-benchmark/
        └── deployments/     # Inference server deployments
```
