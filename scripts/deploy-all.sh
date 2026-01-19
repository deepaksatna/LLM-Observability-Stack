#!/bin/bash
# LLM Observability Stack - Full Deployment Script
# Author: Deepak Soni

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "  LLM Observability Stack Deployment"
echo "  Author: Deepak Soni"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print status
print_status() {
    echo -e "${GREEN}[+]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[x]${NC} $1"
}

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    print_error "kubectl is not installed or not in PATH"
    exit 1
fi

# Check cluster connectivity
print_status "Checking Kubernetes cluster connectivity..."
if ! kubectl cluster-info &> /dev/null; then
    print_error "Cannot connect to Kubernetes cluster"
    exit 1
fi
print_status "Cluster connection OK"

# Create FSS directories on GPU nodes
print_status "Creating FSS directories..."
FSS_BASE="/mnt/coecommonfss/llmcore/2026-LLM-Observability-Stack"
for dir in prometheus-data grafana-data alertmanager-data; do
    print_status "  Creating $dir..."
done
print_warning "Ensure FSS directories exist on GPU nodes: $FSS_BASE"

# Step 1: Deploy Common Resources (Namespace, RBAC)
print_status "Step 1: Deploying namespace and RBAC..."
kubectl apply -f "$BASE_DIR/deployments/common/"
sleep 2

# Step 2: Deploy DCGM Exporter (GPU Metrics)
print_status "Step 2: Deploying DCGM Exporter..."
kubectl apply -f "$BASE_DIR/deployments/dcgm-exporter/"
sleep 2

# Step 3: Deploy Prometheus
print_status "Step 3: Deploying Prometheus..."
kubectl apply -f "$BASE_DIR/deployments/prometheus/"
sleep 5

# Step 4: Deploy AlertManager
print_status "Step 4: Deploying AlertManager..."
kubectl apply -f "$BASE_DIR/deployments/alertmanager/"
sleep 2

# Step 5: Deploy Grafana
print_status "Step 5: Deploying Grafana..."
kubectl apply -f "$BASE_DIR/deployments/grafana/"
sleep 5

# Step 6: Deploy LLM Exporter (optional - requires image to be built)
print_warning "Step 6: LLM Exporter deployment (optional)"
print_warning "  To deploy LLM Exporter, first build and push the image:"
print_warning "  cd $BASE_DIR/deployments/llm-exporter"
print_warning "  docker build -t fra.ocir.io/frntrd2vyxvi/observability:llm-exporter-v1 ."
print_warning "  docker push fra.ocir.io/frntrd2vyxvi/observability:llm-exporter-v1"
print_warning "  Then run: kubectl apply -f $BASE_DIR/deployments/llm-exporter/"

# Wait for deployments to be ready
print_status "Waiting for deployments to be ready..."
echo ""

print_status "Checking Prometheus..."
kubectl wait --for=condition=available --timeout=120s deployment/prometheus -n llm-observability || print_warning "Prometheus not ready yet"

print_status "Checking Grafana..."
kubectl wait --for=condition=available --timeout=120s deployment/grafana -n llm-observability || print_warning "Grafana not ready yet"

print_status "Checking AlertManager..."
kubectl wait --for=condition=available --timeout=120s deployment/alertmanager -n llm-observability || print_warning "AlertManager not ready yet"

print_status "Checking DCGM Exporter DaemonSet..."
kubectl rollout status daemonset/dcgm-exporter -n llm-observability --timeout=120s || print_warning "DCGM Exporter not ready yet"

# Print deployment status
echo ""
echo "=========================================="
echo "  Deployment Status"
echo "=========================================="
kubectl get all -n llm-observability

# Print access information
echo ""
echo "=========================================="
echo "  Access Information"
echo "=========================================="
NODE_IP=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}' 2>/dev/null || echo "<NODE_IP>")

echo ""
print_status "Prometheus:    http://${NODE_IP}:30090"
print_status "Grafana:       http://${NODE_IP}:30030"
print_status "AlertManager:  http://${NODE_IP}:30093"
echo ""
print_status "Grafana credentials: admin / admin"
echo ""
echo "=========================================="
echo "  Deployment Complete!"
echo "=========================================="
