# LLM Observability Stack - Alerting Guide
Author: Deepak Soni

## Alert Categories

### GPU Alerts

| Alert Name | Severity | Condition | Duration |
|------------|----------|-----------|----------|
| GPUHighUtilization | Warning | GPU_UTIL > 90% | 5m |
| GPUCriticalUtilization | Critical | GPU_UTIL > 98% | 10m |
| GPUMemoryHigh | Warning | Memory > 85% | 5m |
| GPUMemoryExhausted | Critical | Memory > 95% | 2m |
| GPUHighTemperature | Warning | Temp > 80C | 5m |
| GPUCriticalTemperature | Critical | Temp > 85C | 2m |
| GPUXIDError | Critical | XID Errors > 0 | instant |
| GPUThermalThrottling | Warning | Thermal Violations > 0 | 5m |
| GPUPowerThrottling | Warning | Power Violations > 0 | 5m |
| GPURowRemapFailure | Critical | Row Remap Failures > 0 | instant |

### vLLM Inference Alerts

| Alert Name | Severity | Condition | Duration |
|------------|----------|-----------|----------|
| vLLMHighLatencyP95 | Warning | P95 > 5s | 5m |
| vLLMHighLatencyP99 | Critical | P99 > 10s | 5m |
| vLLMLowThroughput | Warning | < 10 tok/s | 10m |
| vLLMQueueBacklog | Warning | Waiting > 20 | 5m |
| vLLMQueueCritical | Critical | Waiting > 50 | 2m |
| vLLMKVCacheHigh | Warning | KV Cache > 90% | 5m |
| vLLMKVCacheExhausted | Critical | KV Cache > 95% | 2m |
| vLLMPreemptions | Warning | Preemptions increasing | 5m |

### Training Alerts

| Alert Name | Severity | Condition | Duration |
|------------|----------|-----------|----------|
| TrainingLossSpike | Warning | Loss increased > 50% | 5m |
| TrainingStalled | Critical | No progress for 10m | 10m |
| GradientExploding | Critical | Gradient norm > 100 | instant |
| TrainingGPUMemoryHigh | Warning | GPU Memory > 90% | 5m |
| CheckpointFailed | Critical | Checkpoint time > 300s | instant |

### Kubernetes Alerts

| Alert Name | Severity | Condition | Duration |
|------------|----------|-----------|----------|
| NodeNotReady | Critical | Node Ready=false | 5m |
| NodeDiskPressure | Warning | DiskPressure=true | 5m |
| NodeMemoryPressure | Warning | MemoryPressure=true | 5m |
| PodFailed | Warning | Pod phase=Failed | instant |
| PodPending | Warning | Pod phase=Pending | 10m |
| DeploymentReplicasMismatch | Warning | Desired != Available | 10m |

---

## AlertManager Configuration

### Notification Receivers

AlertManager supports multiple notification channels:

#### Webhook (Default)
```yaml
receivers:
- name: 'default-receiver'
  webhook_configs:
  - url: 'http://your-webhook-endpoint/alerts'
    send_resolved: true
```

#### Slack
```yaml
receivers:
- name: 'slack-receiver'
  slack_configs:
  - api_url: 'https://hooks.slack.com/services/YOUR/WEBHOOK/URL'
    channel: '#llm-alerts'
    title: '{{ .GroupLabels.alertname }}'
    text: '{{ .CommonAnnotations.description }}'
```

#### Email
```yaml
global:
  smtp_smarthost: 'smtp.example.com:587'
  smtp_from: 'alerts@example.com'
  smtp_auth_username: 'alerts@example.com'
  smtp_auth_password: 'password'

receivers:
- name: 'email-receiver'
  email_configs:
  - to: 'team@example.com'
    send_resolved: true
```

#### PagerDuty
```yaml
receivers:
- name: 'pagerduty-receiver'
  pagerduty_configs:
  - service_key: 'YOUR_PAGERDUTY_SERVICE_KEY'
    severity: '{{ .Labels.severity }}'
```

---

## Prometheus Alert Rules

Edit `deployments/prometheus/02-prometheus-rules.yaml`:

### GPU Alerts
```yaml
groups:
- name: gpu-alerts
  rules:
  - alert: GPUHighTemperature
    expr: max by (UUID)(DCGM_FI_DEV_GPU_TEMP) > 80
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "GPU temperature high on {{ $labels.Hostname }}"
      description: "GPU {{ $labels.gpu }} temperature is {{ $value }}C"

  - alert: GPUXIDError
    expr: max by (UUID)(DCGM_FI_DEV_XID_ERRORS) > 0
    labels:
      severity: critical
    annotations:
      summary: "GPU XID error detected"
      description: "XID error {{ $value }} on GPU {{ $labels.gpu }}"

  - alert: GPUMemoryExhausted
    expr: (DCGM_FI_DEV_FB_USED / (DCGM_FI_DEV_FB_USED + DCGM_FI_DEV_FB_FREE)) * 100 > 95
    for: 2m
    labels:
      severity: critical
    annotations:
      summary: "GPU memory exhausted"
      description: "GPU {{ $labels.gpu }} memory at {{ $value | printf \"%.1f\" }}%"
```

### vLLM Inference Alerts
```yaml
- name: vllm-alerts
  rules:
  - alert: vLLMHighLatency
    expr: histogram_quantile(0.99, sum(rate(vllm:e2e_request_latency_seconds_bucket[5m])) by (le)) > 10
    for: 5m
    labels:
      severity: critical
    annotations:
      summary: "vLLM P99 latency high"
      description: "P99 latency is {{ $value | printf \"%.2f\" }}s"

  - alert: vLLMQueueBacklog
    expr: sum(vllm:num_requests_waiting) > 20
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "vLLM request queue backing up"
      description: "{{ $value }} requests waiting in queue"

  - alert: vLLMKVCacheExhausted
    expr: avg(vllm:gpu_cache_usage_perc) > 0.95
    for: 2m
    labels:
      severity: critical
    annotations:
      summary: "vLLM KV cache exhausted"
      description: "KV cache at {{ $value | printf \"%.1f\" }}%"
```

### Training Alerts
```yaml
- name: training-alerts
  rules:
  - alert: TrainingStalled
    expr: changes(training_step_current[10m]) == 0 and training_status == 1
    labels:
      severity: critical
    annotations:
      summary: "Training job stalled"
      description: "No progress in training for 10 minutes"

  - alert: GradientExploding
    expr: training_gradient_norm > 100
    labels:
      severity: critical
    annotations:
      summary: "Gradient explosion detected"
      description: "Gradient norm is {{ $value }}"
```

After modifying rules, apply changes:
```bash
kubectl apply -f deployments/prometheus/02-prometheus-rules.yaml
# Reload Prometheus configuration
kubectl exec -n llm-observability deployment/prometheus -- kill -HUP 1
```

---

## Alert Routing

### Route by Severity
```yaml
route:
  group_by: ['alertname', 'severity']
  routes:
  - match:
      severity: critical
    receiver: 'critical-receiver'
    repeat_interval: 1h
  - match:
      severity: warning
    receiver: 'warning-receiver'
    repeat_interval: 4h
```

### Route by Component
```yaml
route:
  routes:
  - match_re:
      alertname: GPU.*
    receiver: 'infra-team'
  - match_re:
      alertname: vLLM.*
    receiver: 'ml-team'
  - match_re:
      alertname: Training.*
    receiver: 'ml-team'
  - match_re:
      alertname: Node.*|Pod.*
    receiver: 'infra-team'
```

---

## Silencing Alerts

### Via AlertManager UI
1. Navigate to AlertManager (http://<ALERTMANAGER_IP>:9093)
2. Click "Silences" tab
3. Click "New Silence"
4. Add matchers and duration

### Via API
```bash
# Create silence for 2 hours
curl -X POST http://<ALERTMANAGER_IP>:9093/api/v2/silences \
  -H "Content-Type: application/json" \
  -d '{
    "matchers": [{"name": "alertname", "value": "GPUHighUtilization", "isRegex": false}],
    "startsAt": "2026-01-19T00:00:00Z",
    "endsAt": "2026-01-19T02:00:00Z",
    "createdBy": "admin",
    "comment": "Planned maintenance"
  }'
```

---

## Inhibition Rules

Prevent alert storms with inhibition rules:

```yaml
inhibit_rules:
# Critical suppresses warning for same alert
- source_match:
    severity: 'critical'
  target_match:
    severity: 'warning'
  equal: ['alertname', 'instance']

# GPU thermal issues suppress utilization alerts
- source_match:
    alertname: 'GPUCriticalTemperature'
  target_match:
    alertname: 'GPUHighUtilization'
  equal: ['gpu', 'instance']

# Node not ready suppresses pod alerts on that node
- source_match:
    alertname: 'NodeNotReady'
  target_match_re:
    alertname: 'Pod.*'
  equal: ['node']
```

---

## Testing Alerts

### Fire Test Alert
```bash
# Send test alert to AlertManager
curl -X POST http://<ALERTMANAGER_IP>:9093/api/v2/alerts \
  -H "Content-Type: application/json" \
  -d '[{
    "labels": {
      "alertname": "TestAlert",
      "severity": "warning"
    },
    "annotations": {
      "summary": "Test alert",
      "description": "This is a test alert"
    }
  }]'
```

### Check Active Alerts
```bash
# Via Prometheus
curl http://<PROMETHEUS_IP>:9090/api/v1/alerts

# Via AlertManager
curl http://<ALERTMANAGER_IP>:9093/api/v2/alerts
```

---

## Dashboard Integration

Alerts are visible in Grafana dashboards:

| Dashboard | Alert Visibility |
|-----------|------------------|
| Cluster Management Home | Health & Alerts section shows GPU errors, thermal/power violations |
| GPU Cluster Overview | GPU Health Alerts section with XID, thermal, power, row remap |
| OKE Cluster Overview | Node Health Alerts with DiskPressure, MemoryPressure, NotReady |
| LLM Inference | Queue status shows waiting requests |
| Training Cluster | Gradient norm and checkpoint status |

---

*Last Updated: 2026-01-19*
