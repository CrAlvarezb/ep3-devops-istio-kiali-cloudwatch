#!/usr/bin/env bash
# IE2 - Instala Istio (perfil demo) y despliega Bookinfo con inyección automática de sidecars
set -euo pipefail
cd "$(dirname "$0")/.." && source scripts/env.sh
istioctl x precheck
istioctl install --set profile=demo -y
istioctl version
kubectl get pods,svc -n istio-system
kubectl apply -f k8s/bookinfo/namespace.yaml
kubectl apply -n bookinfo -f k8s/bookinfo/bookinfo.yaml
kubectl apply -n bookinfo -f k8s/bookinfo/bookinfo-gateway.yaml
kubectl apply -n bookinfo -f k8s/bookinfo/destination-rule-all.yaml
kubectl wait -n bookinfo --for=condition=Ready pod --all --timeout=300s
kubectl get pods -n bookinfo      # todos deben quedar 2/2 Running
istioctl analyze -n bookinfo
