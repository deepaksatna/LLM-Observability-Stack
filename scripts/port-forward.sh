#!/bin/bash
# LLM Observability Stack - Port Forward Script
# Author: Deepak Soni
# Use this to access services from your local machine

echo "=========================================="
echo "  LLM Observability Stack Port Forward"
echo "  Author: Deepak Soni"
echo "=========================================="

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${GREEN}[+]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

# Function to cleanup background processes
cleanup() {
    echo ""
    print_status "Stopping port forwards..."
    kill $(jobs -p) 2>/dev/null
    exit 0
}

trap cleanup SIGINT SIGTERM

echo ""
print_status "Starting port forwards..."
echo ""

# Prometheus
print_status "Prometheus: http://localhost:9090"
kubectl port-forward svc/prometheus 9090:9090 -n llm-observability &

# Grafana
print_status "Grafana:    http://localhost:3000 (admin/admin)"
kubectl port-forward svc/grafana 3000:3000 -n llm-observability &

# AlertManager
print_status "AlertManager: http://localhost:9093"
kubectl port-forward svc/alertmanager 9093:9093 -n llm-observability &

echo ""
print_warning "Press Ctrl+C to stop all port forwards"
echo ""

# Wait for all background processes
wait
