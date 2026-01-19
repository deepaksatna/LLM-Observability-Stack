# LLM Observability Stack - Metrics Reference
Author: Deepak Soni

## GPU Metrics (DCGM Exporter)

### Utilization Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `DCGM_FI_DEV_GPU_UTIL` | Gauge | GPU utilization (%) |
| `DCGM_FI_DEV_MEM_COPY_UTIL` | Gauge | Memory utilization (%) |
| `DCGM_FI_DEV_ENC_UTIL` | Gauge | Encoder utilization (%) |
| `DCGM_FI_DEV_DEC_UTIL` | Gauge | Decoder utilization (%) |

### Memory Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `DCGM_FI_DEV_FB_FREE` | Gauge | Free framebuffer memory (MiB) |
| `DCGM_FI_DEV_FB_USED` | Gauge | Used framebuffer memory (MiB) |
| `DCGM_FI_DEV_FB_TOTAL` | Gauge | Total framebuffer memory (MiB) |

### Temperature & Power
| Metric | Type | Description |
|--------|------|-------------|
| `DCGM_FI_DEV_GPU_TEMP` | Gauge | GPU temperature (C) |
| `DCGM_FI_DEV_MEMORY_TEMP` | Gauge | Memory temperature (C) |
| `DCGM_FI_DEV_POWER_USAGE` | Gauge | Power draw (W) |
| `DCGM_FI_DEV_TOTAL_ENERGY_CONSUMPTION` | Counter | Total energy consumption (mJ) |

### Clock Frequencies
| Metric | Type | Description |
|--------|------|-------------|
| `DCGM_FI_DEV_SM_CLOCK` | Gauge | SM clock frequency (MHz) |
| `DCGM_FI_DEV_MEM_CLOCK` | Gauge | Memory clock frequency (MHz) |

### Tensor Core Activity
| Metric | Type | Description |
|--------|------|-------------|
| `DCGM_FI_PROF_PIPE_TENSOR_ACTIVE` | Gauge | Tensor core activity ratio |
| `DCGM_FI_PROF_PIPE_FP64_ACTIVE` | Gauge | FP64 activity ratio |
| `DCGM_FI_PROF_PIPE_FP32_ACTIVE` | Gauge | FP32 activity ratio |
| `DCGM_FI_PROF_PIPE_FP16_ACTIVE` | Gauge | FP16 activity ratio |

### Error & Throttling Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `DCGM_FI_DEV_XID_ERRORS` | Gauge | Last XID error value |
| `DCGM_FI_DEV_ECC_SBE_VOL_TOTAL` | Counter | Single-bit ECC errors |
| `DCGM_FI_DEV_ECC_DBE_VOL_TOTAL` | Counter | Double-bit ECC errors |
| `DCGM_FI_DEV_POWER_VIOLATION` | Counter | Power throttling duration (us) |
| `DCGM_FI_DEV_THERMAL_VIOLATION` | Counter | Thermal throttling duration (us) |
| `DCGM_FI_DEV_ROW_REMAP_FAILURE` | Counter | Row remap failures |

---

## vLLM Inference Metrics

### Request Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `vllm:request_success_total` | Counter | Total successful requests |
| `vllm:num_requests_running` | Gauge | Requests currently processing |
| `vllm:num_requests_waiting` | Gauge | Requests waiting in queue |
| `vllm:num_requests_swapped` | Gauge | Requests swapped to CPU |

### Token Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `vllm:prompt_tokens_total` | Counter | Total prompt tokens processed |
| `vllm:generation_tokens_total` | Counter | Total tokens generated |
| `vllm:avg_prompt_throughput_toks_per_s` | Gauge | Avg prompt throughput (tok/s) |
| `vllm:avg_generation_throughput_toks_per_s` | Gauge | Avg generation throughput (tok/s) |

### Latency Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `vllm:e2e_request_latency_seconds` | Histogram | End-to-end request latency |
| `vllm:time_to_first_token_seconds` | Histogram | Time to first token (TTFT) |
| `vllm:time_per_output_token_seconds` | Histogram | Time per output token (TPOT) |
| `vllm:request_queue_time_seconds` | Histogram | Time spent in queue |

### KV Cache Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `vllm:gpu_cache_usage_perc` | Gauge | GPU KV cache usage (0-1) |
| `vllm:cpu_cache_usage_perc` | Gauge | CPU KV cache usage (0-1) |
| `vllm:gpu_prefix_cache_hit_rate` | Gauge | GPU prefix cache hit rate |
| `vllm:cpu_prefix_cache_hit_rate` | Gauge | CPU prefix cache hit rate |

### Other Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `vllm:num_preemptions_total` | Counter | Total preemptions |
| `vllm:iteration_tokens_total` | Histogram | Tokens per iteration |

---

## Training Metrics (Custom Exporter)

### Progress Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `training_status` | Gauge | Status (1=running, 0=stopped, 2=completed) |
| `training_epoch_current` | Gauge | Current epoch number |
| `training_step_current` | Gauge | Current training step |
| `training_total_steps` | Gauge | Total training steps |
| `training_progress_percent` | Gauge | Training progress (%) |

### Loss Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `training_loss_current` | Gauge | Current batch loss |
| `training_loss_average` | Gauge | Running average loss |
| `training_learning_rate` | Gauge | Current learning rate |

### Throughput Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `training_tokens_per_second` | Gauge | Training throughput (tok/s) |
| `training_samples_per_second` | Gauge | Samples per second |
| `training_samples_total` | Counter | Total samples processed |
| `training_tokens_total` | Counter | Total tokens processed |

### Timing Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `training_batch_time_seconds` | Histogram | Time per batch |
| `training_forward_time_seconds` | Gauge | Forward pass time |
| `training_backward_time_seconds` | Gauge | Backward pass time |
| `training_optimizer_time_seconds` | Gauge | Optimizer step time |
| `training_data_load_time_seconds` | Gauge | Data loading time |

### Gradient Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `training_gradient_norm` | Gauge | Gradient L2 norm |
| `training_gradient_norm_clipped_total` | Counter | Gradient clipping events |

### GPU Memory Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `training_gpu_memory_used_bytes` | Gauge | GPU memory used (per GPU) |
| `training_gpu_memory_reserved_bytes` | Gauge | GPU memory reserved |
| `training_gpu_memory_percent` | Gauge | GPU memory usage (%) |

### Checkpoint Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `training_checkpoint_time_seconds` | Gauge | Checkpoint save time |
| `training_checkpoint_total` | Counter | Total checkpoints saved |
| `training_checkpoint_size_bytes` | Gauge | Checkpoint size |

### Model Configuration
| Metric | Type | Description |
|--------|------|-------------|
| `training_model_parameters_total` | Gauge | Total model parameters |
| `training_trainable_parameters_total` | Gauge | Trainable parameters |
| `training_batch_size` | Gauge | Batch size |
| `training_sequence_length` | Gauge | Sequence length |
| `training_world_size` | Gauge | Distributed world size |

---

## Kubernetes Metrics (kube-state-metrics)

| Metric | Description |
|--------|-------------|
| `kube_node_info` | Node information |
| `kube_node_status_condition` | Node conditions (Ready, DiskPressure, MemoryPressure) |
| `kube_pod_info` | Pod information |
| `kube_pod_status_phase` | Pod phase (Running, Pending, Failed) |
| `kube_pod_container_resource_requests` | Container resource requests |
| `kube_pod_container_resource_limits` | Container resource limits |
| `kube_deployment_status_replicas` | Deployment replicas |
| `kube_deployment_status_replicas_available` | Available replicas |
| `kube_namespace_created` | Namespace creation time |
| `kube_service_info` | Service information |

---

## Useful PromQL Queries

### GPU Utilization
```promql
# Average GPU utilization across all GPUs
avg(max by (UUID)(DCGM_FI_DEV_GPU_UTIL))

# GPU utilization by node
max by (Hostname, gpu)(DCGM_FI_DEV_GPU_UTIL)

# GPUs with high utilization (>90%)
max by (UUID)(DCGM_FI_DEV_GPU_UTIL) > 90

# Count busy GPUs (>5% util)
count(max by (UUID)(DCGM_FI_DEV_GPU_UTIL) > 5)
```

### GPU Memory
```promql
# Memory usage percentage
(DCGM_FI_DEV_FB_USED / (DCGM_FI_DEV_FB_USED + DCGM_FI_DEV_FB_FREE)) * 100

# Free memory in GB
DCGM_FI_DEV_FB_FREE / 1024
```

### vLLM Latency
```promql
# P50 latency
histogram_quantile(0.50, sum(rate(vllm:e2e_request_latency_seconds_bucket[5m])) by (le))

# P95 latency
histogram_quantile(0.95, sum(rate(vllm:e2e_request_latency_seconds_bucket[5m])) by (le))

# P99 latency
histogram_quantile(0.99, sum(rate(vllm:e2e_request_latency_seconds_bucket[5m])) by (le))

# Average latency
sum(rate(vllm:e2e_request_latency_seconds_sum[5m])) / sum(rate(vllm:e2e_request_latency_seconds_count[5m]))
```

### vLLM Throughput
```promql
# Generation tokens per second
sum(vllm:avg_generation_throughput_toks_per_s)

# Prompt tokens per second
sum(vllm:avg_prompt_throughput_toks_per_s)

# Requests per second
sum(rate(vllm:e2e_request_latency_seconds_count[1m]))
```

### Training Metrics
```promql
# Current training loss
training_loss_current

# Training throughput
sum(training_tokens_per_second)

# Training progress
avg(training_progress_percent)
```

### Kubernetes Health
```promql
# Pods not running
count(kube_pod_status_phase{phase!="Running"} == 1)

# Nodes not ready
count(kube_node_status_condition{condition="Ready",status="false"} == 1)
```

---

*Last Updated: 2026-01-19*
