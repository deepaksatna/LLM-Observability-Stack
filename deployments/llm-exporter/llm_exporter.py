#!/usr/bin/env python3
"""
LLM Inference Metrics Exporter
Author: Deepak Soni

Custom Prometheus exporter for LLM inference servers.
Collects metrics from vLLM, NVIDIA NIM, SGLang, and TGI inference servers.
"""

import os
import time
import logging
import requests
from prometheus_client import start_http_server, Gauge, Counter, Histogram, Info
from typing import Dict, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('llm_exporter')

# Configuration from environment
EXPORTER_PORT = int(os.getenv('EXPORTER_PORT', '9101'))
SCRAPE_INTERVAL = int(os.getenv('SCRAPE_INTERVAL', '15'))
INFERENCE_SERVERS = os.getenv('INFERENCE_SERVERS', '').split(',')

# Prometheus Metrics
# Server Info
server_info = Info('llm_server', 'LLM Inference Server Information')

# Request Metrics
requests_total = Counter(
    'llm_inference_requests_total',
    'Total number of inference requests',
    ['server', 'model', 'status']
)

requests_in_progress = Gauge(
    'llm_inference_requests_in_progress',
    'Number of inference requests currently in progress',
    ['server', 'model']
)

# Latency Metrics
latency_seconds = Histogram(
    'llm_inference_latency_seconds',
    'Inference request latency in seconds',
    ['server', 'model', 'phase'],
    buckets=[0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0, 15.0, 30.0, 60.0]
)

time_to_first_token = Histogram(
    'llm_inference_ttft_seconds',
    'Time to first token in seconds',
    ['server', 'model'],
    buckets=[0.05, 0.1, 0.25, 0.5, 0.75, 1.0, 2.0, 5.0, 10.0]
)

# Throughput Metrics
tokens_total = Counter(
    'llm_inference_tokens_total',
    'Total number of tokens processed',
    ['server', 'model', 'type']
)

tokens_per_second = Gauge(
    'llm_inference_tokens_per_second',
    'Current token generation rate',
    ['server', 'model']
)

# Queue Metrics
queue_depth = Gauge(
    'llm_inference_queue_depth',
    'Number of requests waiting in queue',
    ['server', 'model']
)

queue_time_seconds = Histogram(
    'llm_inference_queue_time_seconds',
    'Time spent waiting in queue',
    ['server', 'model'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

# KV Cache Metrics
kv_cache_usage = Gauge(
    'llm_inference_kv_cache_usage',
    'KV cache memory usage in bytes',
    ['server', 'model']
)

kv_cache_total = Gauge(
    'llm_inference_kv_cache_total',
    'Total KV cache memory capacity in bytes',
    ['server', 'model']
)

kv_cache_blocks_used = Gauge(
    'llm_inference_kv_cache_blocks_used',
    'Number of KV cache blocks in use',
    ['server', 'model']
)

kv_cache_blocks_total = Gauge(
    'llm_inference_kv_cache_blocks_total',
    'Total number of KV cache blocks',
    ['server', 'model']
)

# Batch Metrics
batch_size = Gauge(
    'llm_inference_batch_size',
    'Current batch size',
    ['server', 'model']
)

max_batch_size = Gauge(
    'llm_inference_max_batch_size',
    'Maximum batch size',
    ['server', 'model']
)

# Error Metrics
errors_total = Counter(
    'llm_inference_errors_total',
    'Total number of inference errors',
    ['server', 'model', 'error_type']
)

# Server Health
server_up = Gauge(
    'llm_inference_server_up',
    'Whether the inference server is up (1) or down (0)',
    ['server', 'model']
)

# GPU Metrics from Inference Server
gpu_memory_used = Gauge(
    'llm_inference_gpu_memory_used_bytes',
    'GPU memory used by inference server',
    ['server', 'model', 'gpu']
)

gpu_memory_total = Gauge(
    'llm_inference_gpu_memory_total_bytes',
    'Total GPU memory available',
    ['server', 'model', 'gpu']
)


class InferenceServerCollector:
    """Base class for inference server metrics collection."""

    def __init__(self, server_url: str, server_name: str):
        self.server_url = server_url.rstrip('/')
        self.server_name = server_name
        self.model_name = 'unknown'

    def check_health(self) -> bool:
        """Check if server is healthy."""
        try:
            response = requests.get(f"{self.server_url}/health", timeout=5)
            return response.status_code == 200
        except Exception:
            return False

    def collect_metrics(self) -> Dict:
        """Collect metrics from server. Override in subclasses."""
        raise NotImplementedError


class VLLMCollector(InferenceServerCollector):
    """Collector for vLLM inference server metrics."""

    def collect_metrics(self) -> Optional[Dict]:
        try:
            # Get model info
            models_response = requests.get(f"{self.server_url}/v1/models", timeout=5)
            if models_response.status_code == 200:
                models_data = models_response.json()
                if models_data.get('data'):
                    self.model_name = models_data['data'][0].get('id', 'unknown')

            # vLLM exposes Prometheus metrics at /metrics
            metrics_response = requests.get(f"{self.server_url}/metrics", timeout=5)
            if metrics_response.status_code == 200:
                return self._parse_prometheus_metrics(metrics_response.text)

            return None
        except Exception as e:
            logger.error(f"Error collecting vLLM metrics from {self.server_url}: {e}")
            return None

    def _parse_prometheus_metrics(self, text: str) -> Dict:
        """Parse Prometheus text format metrics."""
        metrics = {}
        for line in text.split('\n'):
            if line and not line.startswith('#'):
                parts = line.split()
                if len(parts) >= 2:
                    metric_name = parts[0].split('{')[0]
                    try:
                        metric_value = float(parts[-1])
                        metrics[metric_name] = metric_value
                    except ValueError:
                        continue
        return metrics


class NIMCollector(InferenceServerCollector):
    """Collector for NVIDIA NIM inference server metrics."""

    def check_health(self) -> bool:
        """NIM uses different health endpoint."""
        try:
            response = requests.get(f"{self.server_url}/v1/health/ready", timeout=5)
            return response.status_code == 200
        except Exception:
            return False

    def collect_metrics(self) -> Optional[Dict]:
        try:
            # Get model info
            models_response = requests.get(f"{self.server_url}/v1/models", timeout=5)
            if models_response.status_code == 200:
                models_data = models_response.json()
                if models_data.get('data'):
                    self.model_name = models_data['data'][0].get('id', 'unknown')

            # NIM metrics endpoint
            metrics_response = requests.get(f"{self.server_url}/metrics", timeout=5)
            if metrics_response.status_code == 200:
                return self._parse_nim_metrics(metrics_response.text)

            return None
        except Exception as e:
            logger.error(f"Error collecting NIM metrics from {self.server_url}: {e}")
            return None

    def _parse_nim_metrics(self, text: str) -> Dict:
        """Parse NIM metrics (Prometheus format)."""
        metrics = {}
        for line in text.split('\n'):
            if line and not line.startswith('#'):
                parts = line.split()
                if len(parts) >= 2:
                    metric_name = parts[0].split('{')[0]
                    try:
                        metric_value = float(parts[-1])
                        metrics[metric_name] = metric_value
                    except ValueError:
                        continue
        return metrics


class SGLangCollector(InferenceServerCollector):
    """Collector for SGLang inference server metrics."""

    def collect_metrics(self) -> Optional[Dict]:
        try:
            # Get model info
            models_response = requests.get(f"{self.server_url}/v1/models", timeout=5)
            if models_response.status_code == 200:
                models_data = models_response.json()
                if models_data.get('data'):
                    self.model_name = models_data['data'][0].get('id', 'unknown')

            # SGLang metrics
            metrics_response = requests.get(f"{self.server_url}/metrics", timeout=5)
            if metrics_response.status_code == 200:
                return self._parse_sglang_metrics(metrics_response.text)

            return None
        except Exception as e:
            logger.error(f"Error collecting SGLang metrics from {self.server_url}: {e}")
            return None

    def _parse_sglang_metrics(self, text: str) -> Dict:
        """Parse SGLang metrics."""
        metrics = {}
        for line in text.split('\n'):
            if line and not line.startswith('#'):
                parts = line.split()
                if len(parts) >= 2:
                    metric_name = parts[0].split('{')[0]
                    try:
                        metric_value = float(parts[-1])
                        metrics[metric_name] = metric_value
                    except ValueError:
                        continue
        return metrics


class TGICollector(InferenceServerCollector):
    """Collector for TGI (Text Generation Inference) server metrics."""

    def check_health(self) -> bool:
        """TGI uses /health endpoint."""
        try:
            response = requests.get(f"{self.server_url}/health", timeout=5)
            return response.status_code == 200
        except Exception:
            return False

    def collect_metrics(self) -> Optional[Dict]:
        try:
            # Get model info from TGI info endpoint
            info_response = requests.get(f"{self.server_url}/info", timeout=5)
            if info_response.status_code == 200:
                info_data = info_response.json()
                self.model_name = info_data.get('model_id', 'unknown')

            # TGI metrics endpoint
            metrics_response = requests.get(f"{self.server_url}/metrics", timeout=5)
            if metrics_response.status_code == 200:
                return self._parse_tgi_metrics(metrics_response.text)

            return None
        except Exception as e:
            logger.error(f"Error collecting TGI metrics from {self.server_url}: {e}")
            return None

    def _parse_tgi_metrics(self, text: str) -> Dict:
        """Parse TGI metrics (Prometheus format)."""
        metrics = {}
        for line in text.split('\n'):
            if line and not line.startswith('#'):
                parts = line.split()
                if len(parts) >= 2:
                    metric_name = parts[0].split('{')[0]
                    try:
                        metric_value = float(parts[-1])
                        metrics[metric_name] = metric_value
                    except ValueError:
                        continue
        return metrics


def detect_server_type(url: str) -> str:
    """Detect the type of inference server."""
    try:
        # Check for TGI
        response = requests.get(f"{url}/info", timeout=5)
        if response.status_code == 200:
            return 'tgi'

        # Check for NIM
        response = requests.get(f"{url}/v1/health/ready", timeout=5)
        if response.status_code == 200:
            return 'nim'

        # Check for vLLM/SGLang (both use OpenAI-compatible API)
        response = requests.get(f"{url}/v1/models", timeout=5)
        if response.status_code == 200:
            # Try to differentiate vLLM from SGLang
            metrics_response = requests.get(f"{url}/metrics", timeout=5)
            if metrics_response.status_code == 200:
                text = metrics_response.text
                if 'sglang' in text.lower():
                    return 'sglang'
                return 'vllm'

        return 'unknown'
    except Exception:
        return 'unknown'


def create_collector(url: str, name: str) -> Optional[InferenceServerCollector]:
    """Create appropriate collector based on server type."""
    server_type = detect_server_type(url)

    collectors = {
        'vllm': VLLMCollector,
        'nim': NIMCollector,
        'sglang': SGLangCollector,
        'tgi': TGICollector
    }

    collector_class = collectors.get(server_type)
    if collector_class:
        logger.info(f"Detected {server_type} server at {url}")
        return collector_class(url, name)

    logger.warning(f"Unknown server type at {url}, using generic vLLM collector")
    return VLLMCollector(url, name)


def update_metrics(collector: InferenceServerCollector):
    """Update Prometheus metrics from collector."""
    # Check server health
    is_healthy = collector.check_health()
    server_up.labels(
        server=collector.server_name,
        model=collector.model_name
    ).set(1 if is_healthy else 0)

    if not is_healthy:
        logger.warning(f"Server {collector.server_name} at {collector.server_url} is down")
        return

    # Collect metrics
    metrics = collector.collect_metrics()
    if not metrics:
        return

    # Map collected metrics to Prometheus metrics
    # vLLM metrics mapping
    if 'vllm:num_requests_running' in metrics:
        requests_in_progress.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['vllm:num_requests_running'])

    if 'vllm:num_requests_waiting' in metrics:
        queue_depth.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['vllm:num_requests_waiting'])

    if 'vllm:gpu_cache_usage_perc' in metrics:
        kv_cache_usage.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['vllm:gpu_cache_usage_perc'])

    # TGI metrics mapping
    if 'tgi_queue_size' in metrics:
        queue_depth.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['tgi_queue_size'])

    if 'tgi_batch_current_size' in metrics:
        batch_size.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['tgi_batch_current_size'])


def main():
    """Main function to run the exporter."""
    logger.info(f"Starting LLM Metrics Exporter on port {EXPORTER_PORT}")

    # Start Prometheus HTTP server
    start_http_server(EXPORTER_PORT)

    # Create collectors for configured servers
    collectors = []
    for i, server_url in enumerate(INFERENCE_SERVERS):
        server_url = server_url.strip()
        if server_url:
            collector = create_collector(server_url, f"server-{i}")
            if collector:
                collectors.append(collector)

    if not collectors:
        logger.warning("No inference servers configured. Set INFERENCE_SERVERS env variable.")
        logger.info("Example: INFERENCE_SERVERS=http://localhost:8000,http://localhost:8001")

    # Main collection loop
    while True:
        for collector in collectors:
            try:
                update_metrics(collector)
            except Exception as e:
                logger.error(f"Error updating metrics for {collector.server_name}: {e}")

        time.sleep(SCRAPE_INTERVAL)


if __name__ == '__main__':
    main()
