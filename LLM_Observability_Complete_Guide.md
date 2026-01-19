# LLM Observability Stack - Complete Deployment Guide

## Overview

This guide provides comprehensive documentation for deploying a complete LLM Observability Stack on Oracle Kubernetes Engine (OKE) with GPU nodes. The stack includes monitoring for inference workloads (vLLM, TGI), training workloads, and GPU cluster health.

### Components

| Component | Purpose | Port |
|-----------|---------|------|
| Prometheus | Metrics collection and storage | 9090 |
| Grafana | Visualization and dashboards | 3000 |
| AlertManager | Alert routing and notifications | 9093 |
| DCGM Exporter | NVIDIA GPU metrics | 9400 |
| kube-state-metrics | Kubernetes cluster metrics | 8080 |
| vLLM | LLM inference server | 8000 |
| TGI | HuggingFace Text Generation | 8000 |
| Training Jobs | PyTorch training with metrics | 8000 |

---

## Architecture

```
+-------------------+     +-------------------+     +-------------------+
|   GPU Node 1      |     |   GPU Node 2      |     |   Load Balancer   |
|   (2x A10 GPU)    |     |   (2x A10 GPU)    |     |                   |
+-------------------+     +-------------------+     +-------------------+
        |                         |                         |
        v                         v                         v
+---------------------------------------------------------------+
|                     OKE Kubernetes Cluster                     |
|  +----------------------------------------------------------+ |
|  |  Namespaces:                                              | |
|  |  - llm-observability (Prometheus, Grafana, AlertManager)  | |
|  |  - nim-bench (vLLM, TGI inference servers)                | |
|  |  - training (LLM training workloads)                      | |
|  |  - load-gen (Load generators)                             | |
|  +----------------------------------------------------------+ |
+---------------------------------------------------------------+
        |
        v
+-------------------+
|  FSS Storage      |
|  (Model cache,    |
|  checkpoints)     |
+-------------------+
```

---

## 1. Prerequisites

### OKE Cluster Requirements

- Kubernetes version: 1.28+
- GPU nodes with NVIDIA drivers installed
- GPU node labels: `nvidia.com/gpu: "true"`
- GPU node taints: `nvidia.com/gpu:NoSchedule`
- FSS (File Storage Service) mounted at `/mnt/coecommonfss`

### Required Images

```yaml
# Observability
prometheus: prom/prometheus:v2.47.0
grafana: grafana/grafana:10.2.0
alertmanager: prom/alertmanager:v0.26.0
dcgm-exporter: nvcr.io/nvidia/k8s/dcgm-exporter:3.3.0-3.2.0-ubuntu22.04
kube-state-metrics: registry.k8s.io/kube-state-metrics/kube-state-metrics:v2.10.1

# Inference
vllm: docker.io/vllm/vllm-openai:v0.6.4
tgi: ghcr.io/huggingface/text-generation-inference:2.0.4

# Training
pytorch: docker.io/pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime
```

---

## 2. Observability Stack Deployment

### 2.1 Namespace and RBAC

```yaml
# File: observability-namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: llm-observability
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus
  namespace: llm-observability
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus
rules:
  - apiGroups: [""]
    resources: ["nodes", "nodes/proxy", "services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["extensions"]
    resources: ["ingresses"]
    verbs: ["get", "list", "watch"]
  - nonResourceURLs: ["/metrics"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: prometheus
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: prometheus
subjects:
  - kind: ServiceAccount
    name: prometheus
    namespace: llm-observability
```

### 2.2 Prometheus Configuration

```yaml
# File: prometheus-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-config
  namespace: llm-observability
data:
  prometheus.yml: |
    global:
      scrape_interval: 15s
      evaluation_interval: 15s

    alerting:
      alertmanagers:
        - static_configs:
            - targets: ['alertmanager:9093']

    scrape_configs:
      # Prometheus self-monitoring
      - job_name: 'prometheus'
        static_configs:
          - targets: ['localhost:9090']

      # Kubernetes pods with prometheus.io annotations
      - job_name: 'kubernetes-pods'
        kubernetes_sd_configs:
          - role: pod
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
            action: keep
            regex: true
          - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
            action: replace
            target_label: __metrics_path__
            regex: (.+)
          - source_labels: [__address__, __meta_kubernetes_pod_annotation_prometheus_io_port]
            action: replace
            regex: ([^:]+)(?::\d+)?;(\d+)
            replacement: $1:$2
            target_label: __address__
          - action: labelmap
            regex: __meta_kubernetes_pod_label_(.+)
          - source_labels: [__meta_kubernetes_namespace]
            action: replace
            target_label: kubernetes_namespace
          - source_labels: [__meta_kubernetes_pod_name]
            action: replace
            target_label: kubernetes_pod_name

      # DCGM Exporter for GPU metrics
      - job_name: 'dcgm-exporter'
        kubernetes_sd_configs:
          - role: pod
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_label_app]
            action: keep
            regex: dcgm-exporter
          - source_labels: [__meta_kubernetes_pod_ip]
            action: replace
            target_label: __address__
            regex: (.+)
            replacement: $1:9400

      # kube-state-metrics
      - job_name: 'kube-state-metrics'
        static_configs:
          - targets: ['kube-state-metrics.llm-observability:8080']
```

### 2.3 Prometheus Deployment

```yaml
# File: prometheus-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus
  namespace: llm-observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: prometheus
  template:
    metadata:
      labels:
        app: prometheus
    spec:
      serviceAccountName: prometheus
      containers:
        - name: prometheus
          image: prom/prometheus:v2.47.0
          args:
            - '--config.file=/etc/prometheus/prometheus.yml'
            - '--storage.tsdb.path=/prometheus'
            - '--storage.tsdb.retention.time=30d'
            - '--web.enable-lifecycle'
          ports:
            - containerPort: 9090
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
            - name: storage
              mountPath: /prometheus
          resources:
            requests:
              memory: "2Gi"
              cpu: "500m"
            limits:
              memory: "4Gi"
              cpu: "2"
      volumes:
        - name: config
          configMap:
            name: prometheus-config
        - name: storage
          emptyDir: {}
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
---
apiVersion: v1
kind: Service
metadata:
  name: prometheus
  namespace: llm-observability
spec:
  type: LoadBalancer
  selector:
    app: prometheus
  ports:
    - port: 9090
      targetPort: 9090
```

### 2.4 DCGM Exporter (GPU Metrics)

```yaml
# File: dcgm-exporter.yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: dcgm-exporter
  namespace: llm-observability
spec:
  selector:
    matchLabels:
      app: dcgm-exporter
  template:
    metadata:
      labels:
        app: dcgm-exporter
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "9400"
    spec:
      containers:
        - name: dcgm-exporter
          image: nvcr.io/nvidia/k8s/dcgm-exporter:3.3.0-3.2.0-ubuntu22.04
          ports:
            - containerPort: 9400
              name: metrics
          securityContext:
            privileged: true
          env:
            - name: DCGM_EXPORTER_LISTEN
              value: ":9400"
            - name: DCGM_EXPORTER_KUBERNETES
              value: "true"
          volumeMounts:
            - name: pod-resources
              mountPath: /var/lib/kubelet/pod-resources
      volumes:
        - name: pod-resources
          hostPath:
            path: /var/lib/kubelet/pod-resources
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
      nodeSelector:
        nvidia.com/gpu: "true"
```

### 2.5 kube-state-metrics

```yaml
# File: kube-state-metrics.yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kube-state-metrics
  namespace: llm-observability
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kube-state-metrics
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets", "nodes", "pods", "services",
                "resourcequotas", "replicationcontrollers", "limitranges",
                "persistentvolumeclaims", "persistentvolumes", "namespaces", "endpoints"]
    verbs: ["list", "watch"]
  - apiGroups: ["apps"]
    resources: ["statefulsets", "daemonsets", "deployments", "replicasets"]
    verbs: ["list", "watch"]
  - apiGroups: ["batch"]
    resources: ["cronjobs", "jobs"]
    verbs: ["list", "watch"]
  - apiGroups: ["autoscaling"]
    resources: ["horizontalpodautoscalers"]
    verbs: ["list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: kube-state-metrics
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: kube-state-metrics
subjects:
  - kind: ServiceAccount
    name: kube-state-metrics
    namespace: llm-observability
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kube-state-metrics
  namespace: llm-observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: kube-state-metrics
  template:
    metadata:
      labels:
        app: kube-state-metrics
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8080"
    spec:
      serviceAccountName: kube-state-metrics
      containers:
        - name: kube-state-metrics
          image: registry.k8s.io/kube-state-metrics/kube-state-metrics:v2.10.1
          ports:
            - containerPort: 8080
              name: http-metrics
            - containerPort: 8081
              name: telemetry
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
---
apiVersion: v1
kind: Service
metadata:
  name: kube-state-metrics
  namespace: llm-observability
spec:
  selector:
    app: kube-state-metrics
  ports:
    - name: http-metrics
      port: 8080
      targetPort: 8080
```

### 2.6 Grafana Deployment

```yaml
# File: grafana-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: grafana
  namespace: llm-observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: grafana
  template:
    metadata:
      labels:
        app: grafana
    spec:
      containers:
        - name: grafana
          image: grafana/grafana:10.2.0
          ports:
            - containerPort: 3000
          env:
            - name: GF_SECURITY_ADMIN_PASSWORD
              value: "admin"
            - name: GF_USERS_ALLOW_SIGN_UP
              value: "false"
          volumeMounts:
            - name: grafana-storage
              mountPath: /var/lib/grafana
            - name: grafana-datasources
              mountPath: /etc/grafana/provisioning/datasources
          resources:
            requests:
              memory: "512Mi"
              cpu: "250m"
            limits:
              memory: "1Gi"
              cpu: "500m"
      volumes:
        - name: grafana-storage
          emptyDir: {}
        - name: grafana-datasources
          configMap:
            name: grafana-datasources
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-datasources
  namespace: llm-observability
data:
  datasources.yaml: |
    apiVersion: 1
    datasources:
      - name: Prometheus
        type: prometheus
        access: proxy
        url: http://prometheus:9090
        isDefault: true
---
apiVersion: v1
kind: Service
metadata:
  name: grafana
  namespace: llm-observability
spec:
  type: LoadBalancer
  selector:
    app: grafana
  ports:
    - port: 3000
      targetPort: 3000
```

---

## 3. Inference Workload Deployment

### 3.1 vLLM Deployment

```yaml
# File: vllm-deployment.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: nim-bench
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vllm-llama
  namespace: nim-bench
  labels:
    app: vllm-llama
spec:
  replicas: 1
  selector:
    matchLabels:
      app: vllm-llama
  template:
    metadata:
      labels:
        app: vllm-llama
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: vllm
          image: docker.io/vllm/vllm-openai:v0.6.4
          command: ["python3", "-m", "vllm.entrypoints.openai.api_server"]
          args:
            - "--model=/models/llama-3-8b-instruct"
            - "--served-model-name=llama-3-8b-instruct"
            - "--port=8000"
            - "--host=0.0.0.0"
            - "--dtype=float16"
            - "--trust-remote-code"
          ports:
            - containerPort: 8000
          env:
            - name: TRANSFORMERS_OFFLINE
              value: "1"
            - name: HF_HUB_OFFLINE
              value: "1"
          resources:
            requests:
              memory: "24Gi"
              cpu: "4"
              nvidia.com/gpu: "1"
            limits:
              memory: "32Gi"
              cpu: "8"
              nvidia.com/gpu: "1"
          volumeMounts:
            - name: models
              mountPath: /models
            - name: dshm
              mountPath: /dev/shm
      volumes:
        - name: models
          hostPath:
            path: /mnt/coecommonfss/llmcore/2026-NIM-vLLM_LLM/models
        - name: dshm
          emptyDir:
            medium: Memory
            sizeLimit: "8Gi"
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
      nodeSelector:
        nvidia.com/gpu: "true"
---
apiVersion: v1
kind: Service
metadata:
  name: vllm-llama-svc
  namespace: nim-bench
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/port: "8000"
spec:
  selector:
    app: vllm-llama
  ports:
    - name: http
      port: 8000
      targetPort: 8000
```

#### vLLM Metrics Exposed

| Metric | Type | Description |
|--------|------|-------------|
| `vllm:request_success_total` | Counter | Total successful requests |
| `vllm:request_failure_total` | Counter | Total failed requests |
| `vllm:prompt_tokens_total` | Counter | Total prompt tokens processed |
| `vllm:generation_tokens_total` | Counter | Total tokens generated |
| `vllm:time_to_first_token_seconds` | Histogram | Time to first token latency |
| `vllm:e2e_request_latency_seconds` | Histogram | End-to-end request latency |
| `vllm:num_requests_running` | Gauge | Currently running requests |
| `vllm:num_requests_waiting` | Gauge | Requests waiting in queue |
| `vllm:gpu_cache_usage_perc` | Gauge | GPU KV cache usage percentage |

### 3.2 TGI (Text Generation Inference) Deployment

```yaml
# File: tgi-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tgi-mistral
  namespace: nim-bench
  labels:
    app: tgi-mistral
spec:
  replicas: 1
  selector:
    matchLabels:
      app: tgi-mistral
  template:
    metadata:
      labels:
        app: tgi-mistral
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
    spec:
      containers:
        - name: tgi
          image: ghcr.io/huggingface/text-generation-inference:2.0.4
          args:
            - "--model-id=mistralai/Mistral-7B-Instruct-v0.2"
            - "--port=8000"
            - "--max-input-length=4096"
            - "--max-total-tokens=8192"
            - "--max-batch-prefill-tokens=8192"
            - "--dtype=float16"
          ports:
            - containerPort: 8000
          env:
            - name: HF_HOME
              value: "/data"
            - name: HUGGINGFACE_HUB_CACHE
              value: "/data"
          resources:
            requests:
              memory: "24Gi"
              cpu: "4"
              nvidia.com/gpu: "1"
            limits:
              memory: "32Gi"
              cpu: "8"
              nvidia.com/gpu: "1"
          volumeMounts:
            - name: model-cache
              mountPath: /data
            - name: dshm
              mountPath: /dev/shm
      volumes:
        - name: model-cache
          emptyDir: {}
        - name: dshm
          emptyDir:
            medium: Memory
            sizeLimit: "8Gi"
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
      nodeSelector:
        nvidia.com/gpu: "true"
---
apiVersion: v1
kind: Service
metadata:
  name: tgi-mistral-svc
  namespace: nim-bench
spec:
  selector:
    app: tgi-mistral
  ports:
    - name: http
      port: 8000
      targetPort: 8000
```

---

## 4. Training Workload Deployment

### 4.1 Training Script with Prometheus Metrics

```python
# File: train_with_metrics.py
#!/usr/bin/env python3
"""
LLM Training Workload with Prometheus Metrics
"""

import os
import time
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from prometheus_client import (
    Counter, Gauge, Histogram,
    generate_latest, CONTENT_TYPE_LATEST,
    CollectorRegistry
)

registry = CollectorRegistry()

# Training Progress Metrics
TRAINING_EPOCH = Gauge('training_epoch_current', 'Current epoch', registry=registry)
TRAINING_STEP = Gauge('training_step_current', 'Current step', registry=registry)
TRAINING_TOTAL_STEPS = Gauge('training_total_steps', 'Total steps', registry=registry)
TRAINING_PROGRESS_PERCENT = Gauge('training_progress_percent', 'Progress %', registry=registry)

# Loss Metrics
TRAINING_LOSS = Gauge('training_loss_current', 'Current loss', registry=registry)
TRAINING_LOSS_AVG = Gauge('training_loss_average', 'Average loss', registry=registry)

# Throughput Metrics
TRAINING_TOKENS_PER_SEC = Gauge('training_tokens_per_second', 'Tokens/sec', registry=registry)
TRAINING_SAMPLES_TOTAL = Counter('training_samples_total', 'Total samples', registry=registry)

# Timing Metrics
BATCH_TIME = Histogram('training_batch_time_seconds', 'Batch time',
                       buckets=[0.1, 0.25, 0.5, 0.75, 1.0, 2.0, 5.0], registry=registry)
FORWARD_TIME = Gauge('training_forward_time_seconds', 'Forward time', registry=registry)
BACKWARD_TIME = Gauge('training_backward_time_seconds', 'Backward time', registry=registry)

# Gradient Metrics
GRADIENT_NORM = Gauge('training_gradient_norm', 'Gradient norm', registry=registry)

# GPU Metrics
GPU_MEMORY_USED = Gauge('training_gpu_memory_used_bytes', 'GPU memory used',
                        ['gpu_id'], registry=registry)
GPU_MEMORY_PERCENT = Gauge('training_gpu_memory_percent', 'GPU memory %',
                           ['gpu_id'], registry=registry)

# Model Metrics
MODEL_PARAMETERS = Gauge('training_model_parameters_total', 'Total parameters', registry=registry)
BATCH_SIZE = Gauge('training_batch_size', 'Batch size', registry=registry)
SEQUENCE_LENGTH = Gauge('training_sequence_length', 'Sequence length', registry=registry)
LEARNING_RATE = Gauge('training_learning_rate', 'Learning rate', registry=registry)

# Status
TRAINING_STATUS = Gauge('training_status', 'Status (1=running, 2=completed)', registry=registry)


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/metrics':
            self.send_response(200)
            self.send_header('Content-Type', CONTENT_TYPE_LATEST)
            self.end_headers()
            self.wfile.write(generate_latest(registry))
        elif self.path == '/health':
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'healthy')
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass


def start_metrics_server(port=8000):
    server = HTTPServer(('0.0.0.0', port), MetricsHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


# ... (rest of training code - see full file)
```

### 4.2 Training Deployment

```yaml
# File: training-deployment.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: training
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: training-config
  namespace: training
data:
  EPOCHS: "50"
  BATCH_SIZE: "4"
  SEQ_LENGTH: "512"
  LEARNING_RATE: "1e-4"
  DATASET_SIZE: "2000"
  CHECKPOINT_INTERVAL: "50"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: llm-training
  namespace: training
  labels:
    app: llm-training
spec:
  replicas: 1
  selector:
    matchLabels:
      app: llm-training
  template:
    metadata:
      labels:
        app: llm-training
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: training
          image: docker.io/pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime
          command: ["bash", "-c", "pip install prometheus_client --quiet && python /app/train_with_metrics.py"]
          ports:
            - containerPort: 8000
              name: metrics
          envFrom:
            - configMapRef:
                name: training-config
          resources:
            requests:
              memory: "16Gi"
              cpu: "4"
              nvidia.com/gpu: "1"
            limits:
              memory: "24Gi"
              cpu: "8"
              nvidia.com/gpu: "1"
          volumeMounts:
            - name: training-script
              mountPath: /app
            - name: dshm
              mountPath: /dev/shm
      volumes:
        - name: training-script
          configMap:
            name: training-script
        - name: dshm
          emptyDir:
            medium: Memory
            sizeLimit: "8Gi"
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
      nodeSelector:
        nvidia.com/gpu: "true"
---
apiVersion: v1
kind: Service
metadata:
  name: llm-training
  namespace: training
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/port: "8000"
spec:
  selector:
    app: llm-training
  ports:
    - name: metrics
      port: 8000
      targetPort: 8000
```

#### Training Metrics Exposed

| Metric | Type | Description | Importance |
|--------|------|-------------|------------|
| `training_epoch_current` | Gauge | Current training epoch | Track progress |
| `training_step_current` | Gauge | Current training step | Track progress |
| `training_loss_current` | Gauge | Current batch loss | Model convergence |
| `training_loss_average` | Gauge | Running average loss | Smoothed convergence |
| `training_tokens_per_second` | Gauge | Training throughput | Performance metric |
| `training_gradient_norm` | Gauge | Gradient magnitude | Training stability |
| `training_gpu_memory_used_bytes` | Gauge | GPU memory usage | Resource monitoring |
| `training_learning_rate` | Gauge | Current learning rate | Hyperparameter tracking |
| `training_batch_time_seconds` | Histogram | Batch processing time | Performance analysis |

---

## 5. Dashboard Configurations

### 5.1 Cluster Management Home Dashboard

**Purpose**: Central landing page providing a unified view of the entire LLM infrastructure including GPU health, inference status, training progress, and Kubernetes cluster state.

**Key Sections**:

| Section | Panels | Description |
|---------|--------|-------------|
| GPU Overview | Total GPUs, Avg Utilization, Avg Memory, Avg Temperature | High-level GPU fleet status |
| Inference Status | Running Requests, Waiting Requests, Throughput, P99 Latency | vLLM inference health |
| Training Status | Current Epoch, Training Loss, Tokens/sec, Progress | Active training job metrics |
| Kubernetes Status | Total Nodes, Running Pods, Pending Pods, Failed Pods | Cluster health overview |
| GPU Health & Alerts | XID Errors, Thermal Violations, Power Violations, Row Remap | Critical GPU error monitoring |

**Key Queries**:
- Total GPUs: `count(count by (UUID)(DCGM_FI_DEV_GPU_UTIL))`
- Avg GPU Utilization: `avg(max by (UUID)(DCGM_FI_DEV_GPU_UTIL))`
- Inference Throughput: `sum(vllm:avg_generation_throughput_toks_per_s)`
- Training Progress: `avg(training_progress_percent)`
- Running Pods: `count(kube_pod_status_phase{phase="Running"}==1)`

### 5.2 GPU Cluster Overview Dashboard

**Purpose**: Monitor GPU health, utilization, and resource allocation across the cluster.

**Key Panels**:

| Panel | Query | Description |
|-------|-------|-------------|
| Total GPUs | `count(count by (UUID)(DCGM_FI_DEV_GPU_UTIL))` | Total unique GPUs |
| Active GPUs | `count(count by (UUID)(DCGM_FI_DEV_GPU_UTIL > 5))` | GPUs with >5% utilization |
| Avg GPU Util | `avg(max by (UUID)(DCGM_FI_DEV_GPU_UTIL))` | Average GPU utilization |
| GPU Temp | `avg(max by (UUID)(DCGM_FI_DEV_GPU_TEMP))` | Average GPU temperature |
| Idle GPUs | `count(max by (UUID)(DCGM_FI_DEV_GPU_UTIL) <= 5)` | GPUs with <=5% utilization |
| Busy GPUs | `count(max by (UUID)(DCGM_FI_DEV_GPU_UTIL) > 5)` | GPUs with >5% utilization |

**Health Alerts Section**:
- XID Errors: `max by (Hostname,gpu)(DCGM_FI_DEV_XID_ERRORS)`
- Thermal Throttling: `max by (Hostname,gpu)(DCGM_FI_DEV_THERMAL_VIOLATION)`
- High Temperature (>80C): `max by (UUID)(DCGM_FI_DEV_GPU_TEMP) > 80`
- High Memory Usage (>95%): `max by (UUID)(DCGM_FI_DEV_FB_USED / DCGM_FI_DEV_FB_FREE) * 100 > 95`

### 5.3 GPU Overview Dashboard

**Purpose**: Detailed view of individual GPU metrics including utilization, memory, temperature, power, and clock frequencies.

**Key Panels**:

| Panel | Query | Description |
|-------|-------|-------------|
| GPU Utilization | `max by (UUID)(DCGM_FI_DEV_GPU_UTIL)` | Per-GPU compute utilization |
| Memory Used | `DCGM_FI_DEV_FB_USED` | Framebuffer memory used (MiB) |
| Memory Free | `DCGM_FI_DEV_FB_FREE` | Framebuffer memory free (MiB) |
| GPU Temperature | `max by (UUID)(DCGM_FI_DEV_GPU_TEMP)` | Per-GPU temperature (C) |
| Power Usage | `DCGM_FI_DEV_POWER_USAGE` | Power draw per GPU (W) |
| SM Clock | `DCGM_FI_DEV_SM_CLOCK` | SM clock frequency (MHz) |
| Memory Clock | `DCGM_FI_DEV_MEM_CLOCK` | Memory clock frequency (MHz) |

**Tensor Core Activity**:
- Tensor Core Active: `DCGM_FI_PROF_PIPE_TENSOR_ACTIVE`
- FP64 Active: `DCGM_FI_PROF_PIPE_FP64_ACTIVE`
- FP32 Active: `DCGM_FI_PROF_PIPE_FP32_ACTIVE`
- FP16 Active: `DCGM_FI_PROF_PIPE_FP16_ACTIVE`

### 5.4 OKE Cluster Overview Dashboard

**Purpose**: Monitor Kubernetes cluster health, pods, nodes, and services.

**Key Panels**:

| Panel | Query | Description |
|-------|-------|-------------|
| Total Nodes | `count(kube_node_info)` | Number of cluster nodes |
| Total Pods | `count(kube_pod_info)` | Total pods |
| Running Pods | `count(kube_pod_status_phase{phase="Running"}==1)` | Running pods |
| Pending Pods | `count(kube_pod_status_phase{phase="Pending"}==1)` | Pending pods |
| Failed Pods | `count(kube_pod_status_phase{phase="Failed"}==1)` | Failed pods |
| Services | `count(kube_service_info)` | Total services |
| Deployments | `count(kube_deployment_status_replicas)` | Total deployments |

**Node Health Alerts**:
- DiskPressure: `kube_node_status_condition{condition="DiskPressure",status="true"}`
- MemoryPressure: `kube_node_status_condition{condition="MemoryPressure",status="true"}`
- PIDPressure: `kube_node_status_condition{condition="PIDPressure",status="true"}`
- NotReady: `kube_node_status_condition{condition="Ready",status="false"}`

### 5.5 LLM Inference Dashboard

**Purpose**: Comprehensive inference monitoring with request metrics, latency distributions, and token throughput.

**Key Panels**:

| Panel | Query | Description |
|-------|-------|-------------|
| Request Rate | `rate(vllm:request_success_total[5m])` | Requests per second |
| Running Requests | `sum(vllm:num_requests_running)` | Currently processing |
| Waiting Requests | `sum(vllm:num_requests_waiting)` | Queue depth |
| Avg Latency | `histogram_quantile(0.50, sum(rate(vllm:e2e_request_latency_seconds_bucket[5m])) by (le))` | P50 latency |
| TTFT | `histogram_quantile(0.50, sum(rate(vllm:time_to_first_token_seconds_bucket[5m])) by (le))` | Time to first token |
| Generation Throughput | `sum(vllm:avg_generation_throughput_toks_per_s)` | Tokens generated/sec |

**Latency Percentiles**:
- P50: `histogram_quantile(0.50, ...)`
- P95: `histogram_quantile(0.95, ...)`
- P99: `histogram_quantile(0.99, ...)`

### 5.6 Training Cluster Dashboard

**Purpose**: Monitor LLM training jobs, loss curves, throughput, and GPU utilization.

**Key Panels**:

| Section | Metrics | Description |
|---------|---------|-------------|
| Training Overview | epoch, step, progress, status | Current training state |
| Loss Metrics | loss_current, loss_average | Training convergence |
| Throughput | tokens_per_second, samples_total | Training speed |
| Timing Analysis | forward_time, backward_time, batch_time | Performance breakdown |
| GPU Resources | gpu_memory_used, gpu_memory_percent | Resource usage |
| Gradient Monitoring | gradient_norm | Training stability |

### 5.7 vLLM Inference Metrics Dashboard

**Purpose**: Detailed vLLM-specific metrics including KV cache, preemptions, and per-model performance.

**Key Panels**:

| Panel | Query | Description |
|-------|-------|-------------|
| Requests/sec | `rate(vllm:request_success_total[5m])` | Request throughput |
| Avg Latency | `histogram_quantile(0.5, vllm:e2e_request_latency_seconds_bucket)` | Median latency |
| P99 Latency | `histogram_quantile(0.99, vllm:e2e_request_latency_seconds_bucket)` | P99 latency |
| Tokens Generated | `rate(vllm:generation_tokens_total[5m])` | Token throughput |
| KV Cache Usage | `vllm:gpu_cache_usage_perc` | GPU cache utilization |
| Running Requests | `vllm:num_requests_running` | Concurrent requests |

---

## 6. DCGM GPU Metrics Reference

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `DCGM_FI_DEV_GPU_UTIL` | GPU compute utilization % | - |
| `DCGM_FI_DEV_GPU_TEMP` | GPU temperature (C) | > 80C warning, > 85C critical |
| `DCGM_FI_DEV_POWER_USAGE` | Power draw (W) | - |
| `DCGM_FI_DEV_FB_USED` | Framebuffer memory used (bytes) | - |
| `DCGM_FI_DEV_FB_FREE` | Framebuffer memory free (bytes) | < 10% warning |
| `DCGM_FI_DEV_SM_CLOCK` | SM clock speed (MHz) | - |
| `DCGM_FI_DEV_MEM_CLOCK` | Memory clock speed (MHz) | - |
| `DCGM_FI_DEV_XID_ERRORS` | XID error count | > 0 critical |
| `DCGM_FI_DEV_THERMAL_VIOLATION` | Thermal throttling events | > 0 warning |
| `DCGM_FI_DEV_POWER_VIOLATION` | Power throttling events | > 0 warning |

---

## 7. Deployment Commands

### Deploy Observability Stack

```bash
# Create namespace
kubectl apply -f observability-namespace.yaml

# Deploy Prometheus
kubectl apply -f prometheus-config.yaml
kubectl apply -f prometheus-deployment.yaml

# Deploy DCGM Exporter
kubectl apply -f dcgm-exporter.yaml

# Deploy kube-state-metrics
kubectl apply -f kube-state-metrics.yaml

# Deploy Grafana
kubectl apply -f grafana-deployment.yaml

# Verify
kubectl get pods -n llm-observability
```

### Deploy Inference Workloads

```bash
# Create namespace
kubectl create namespace nim-bench

# Deploy vLLM
kubectl apply -f vllm-deployment.yaml

# Deploy TGI
kubectl apply -f tgi-deployment.yaml

# Verify
kubectl get pods -n nim-bench
```

### Deploy Training Workloads

```bash
# Create namespace and ConfigMaps
kubectl apply -f training-deployment.yaml

# Verify
kubectl get pods -n training
```

### Import Dashboards

Dashboard JSON files are located in the `dashboards/` directory.

```bash
# Import all dashboards via Grafana API
GRAFANA_URL="http://<GRAFANA_IP>:3000"
AUTH="admin:admin"

# Import each dashboard
for dashboard in cluster-home gpu-cluster-overview gpu-overview \
                 oke-cluster-overview llm-inference training-cluster vllm-inference; do
  curl -X POST "$GRAFANA_URL/api/dashboards/db" \
    -H "Content-Type: application/json" \
    -u "$AUTH" \
    -d @dashboards/${dashboard}.json
done

# Or import individually
curl -X POST http://<GRAFANA_IP>:3000/api/dashboards/db \
  -H "Content-Type: application/json" \
  -u admin:admin \
  -d @dashboards/cluster-home.json
```

---

## 8. Troubleshooting

### Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| Pods pending on GPU nodes | Missing toleration | Add `nvidia.com/gpu` toleration |
| No GPU metrics | DCGM not running | Check DCGM DaemonSet on GPU nodes |
| 404 on inference | Wrong model name | Check `--served-model-name` in deployment |
| No Kubernetes metrics | kube-state-metrics not running | Deploy kube-state-metrics |
| Prometheus not scraping | Missing annotations | Add `prometheus.io/scrape: "true"` |

### Useful Commands

```bash
# Check GPU allocation
kubectl get pods -A -o custom-columns="NS:.metadata.namespace,POD:.metadata.name,GPU:.spec.containers[*].resources.requests.nvidia\.com/gpu"

# Check Prometheus targets
curl http://<PROMETHEUS_IP>:9090/api/v1/targets | jq '.data.activeTargets[] | .labels.job'

# Test vLLM
curl http://<VLLM_IP>:8000/v1/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"llama-3-8b-instruct","prompt":"Hello","max_tokens":10}'

# Check GPU utilization
curl "http://<PROMETHEUS_IP>:9090/api/v1/query?query=DCGM_FI_DEV_GPU_UTIL" | jq '.data.result'
```

---

## 9. Access URLs

| Service | URL | Credentials |
|---------|-----|-------------|
| Grafana | http://<GRAFANA_IP>:3000 | admin/admin |
| Prometheus | http://<GRAFANA_IP>:9090 | - |
| AlertManager | http://<GRAFANA_IP>:9093 | - |

### Dashboard URLs

| Dashboard | UID | URL |
|-----------|-----|-----|
| Cluster Management Home | cluster-home | http://<GRAFANA_IP>:3000/d/cluster-home |
| GPU Cluster Overview | gpu-cluster-overview | http://<GRAFANA_IP>:3000/d/gpu-cluster-overview |
| GPU Overview | gpu-overview | http://<GRAFANA_IP>:3000/d/gpu-overview |
| OKE Cluster Overview | oke-cluster-overview | http://<GRAFANA_IP>:3000/d/oke-cluster-overview |
| LLM Inference | llm-inference | http://<GRAFANA_IP>:3000/d/llm-inference |
| Training Cluster | training-cluster | http://<GRAFANA_IP>:3000/d/training-cluster |
| vLLM Inference | vllm-inference | http://<GRAFANA_IP>:3000/d/vllm-inference |

---

## 10. Best Practices

1. **GPU Node Tolerations**: Always add `nvidia.com/gpu` tolerations for pods on GPU nodes
2. **Shared Memory**: Use `/dev/shm` with `emptyDir` for inference servers
3. **Prometheus Annotations**: Add scrape annotations to all pods exposing metrics
4. **Resource Limits**: Set appropriate memory/CPU limits to prevent OOM
5. **Model Caching**: Use FSS or persistent storage for model weights
6. **Health Checks**: Implement `/health` endpoints for all services
7. **Dashboard Refresh**: Set 15-30s refresh intervals for real-time monitoring

---

*Document Version: 2.0*
*Last Updated: 2026-01-19*
*Author: Deepak Soni*
