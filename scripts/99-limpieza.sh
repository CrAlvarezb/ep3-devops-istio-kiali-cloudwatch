#!/usr/bin/env bash
# IE6 - Limpieza completa de recursos del Learner Lab
# Orden: 1) Services LoadBalancer (para que se borren los ELB)  2) add-on  3) clúster y nodos
#        4) log groups de CloudWatch   5) verificación final
set -uo pipefail
cd "$(dirname "$0")/.." && source scripts/env.sh
kubectl delete -f k8s/trafico/traffic-generator.yaml --ignore-not-found
kubectl delete svc kiali-lb -n istio-system --ignore-not-found
istioctl uninstall --purge -y
kubectl delete ns istio-system bookinfo --ignore-not-found
aws eks delete-addon --cluster-name "$CLUSTER" --addon-name amazon-cloudwatch-observability || true
sleep 60   # tiempo para que AWS elimine los balanceadores
eksctl delete cluster -f cluster/cluster.yaml --wait --disable-nodegroup-eviction
for lg in $(aws logs describe-log-groups --query "logGroups[?contains(logGroupName,'$CLUSTER')].logGroupName" --output text); do
  echo "Eliminando log group $lg"; aws logs delete-log-group --log-group-name "$lg"
done
bash scripts/98-verificar-limpieza.sh
