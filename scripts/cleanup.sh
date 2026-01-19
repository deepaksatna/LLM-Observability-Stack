#!/bin/bash
# LLM Observability Stack - Cleanup Script
# Author: Deepak Soni

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "  LLM Observability Stack Cleanup"
echo "  Author: Deepak Soni"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${GREEN}[+]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

# Confirm deletion
echo ""
print_warning "This will delete the entire LLM Observability Stack!"
print_warning "Data in FSS will be preserved."
echo ""
read -p "Are you sure you want to continue? (y/N): " confirm

if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
    echo "Cleanup cancelled."
    exit 0
fi

echo ""

# Delete deployments in reverse order
print_status "Deleting LLM Exporter..."
kubectl delete -f "$BASE_DIR/deployments/llm-exporter/" --ignore-not-found=true 2>/dev/null || true

print_status "Deleting Grafana..."
kubectl delete -f "$BASE_DIR/deployments/grafana/" --ignore-not-found=true 2>/dev/null || true

print_status "Deleting AlertManager..."
kubectl delete -f "$BASE_DIR/deployments/alertmanager/" --ignore-not-found=true 2>/dev/null || true

print_status "Deleting Prometheus..."
kubectl delete -f "$BASE_DIR/deployments/prometheus/" --ignore-not-found=true 2>/dev/null || true

print_status "Deleting DCGM Exporter..."
kubectl delete -f "$BASE_DIR/deployments/dcgm-exporter/" --ignore-not-found=true 2>/dev/null || true

print_status "Deleting namespace and RBAC..."
kubectl delete -f "$BASE_DIR/deployments/common/" --ignore-not-found=true 2>/dev/null || true

echo ""
print_status "Cleanup complete!"
echo ""

# Check if namespace is deleted
print_status "Verifying cleanup..."
if kubectl get namespace llm-observability &>/dev/null; then
    print_warning "Namespace llm-observability still exists, waiting for deletion..."
    kubectl wait --for=delete namespace/llm-observability --timeout=60s 2>/dev/null || true
fi

print_status "All resources cleaned up!"
echo ""

# Note about FSS data
print_warning "Note: Data in FSS is preserved at:"
print_warning "  /mnt/coecommonfss/llmcore/2026-LLM-Observability-Stack/"
print_warning "Delete manually if you want to remove historical data."
