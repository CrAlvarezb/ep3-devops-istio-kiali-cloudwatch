#!/usr/bin/env bash
# IE3 - Instala Prometheus + Kiali, expone Kiali con LoadBalancer y genera tráfico
set -euo pipefail
cd "$(dirname "$0")/.." && source scripts/env.sh
kubectl apply -f k8s/observabilidad/prometheus.yaml
kubectl apply -f k8s/observabilidad/kiali.yaml
kubectl apply -f k8s/observabilidad/kiali-lb.yaml
kubectl rollout status -n istio-system deploy/prometheus deploy/kiali --timeout=300s
kubectl apply -f k8s/trafico/traffic-generator.yaml
kubectl apply -f k8s/bookinfo/fault-injection.yaml
echo "Kiali:     http://$(kubectl get svc kiali-lb -n istio-system -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')/kiali"
echo "Bookinfo:  http://$(kubectl get svc istio-ingressgateway -n istio-system -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')/productpage"
