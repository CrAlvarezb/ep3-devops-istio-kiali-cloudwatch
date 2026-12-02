#!/usr/bin/env bash
# IE4 - Activa CloudWatch Container Insights (métricas CPU/memoria + logs con Fluent Bit)
# mediante el add-on administrado de EKS. Usa los permisos del LabRole de los nodos.
set -euo pipefail
cd "$(dirname "$0")/.." && source scripts/env.sh
aws eks create-addon --cluster-name "$CLUSTER" --addon-name amazon-cloudwatch-observability
aws eks wait addon-active --cluster-name "$CLUSTER" --addon-name amazon-cloudwatch-observability
kubectl get pods -n amazon-cloudwatch
aws logs describe-log-groups --log-group-name-prefix "/aws/containerinsights/$CLUSTER" --query 'logGroups[].logGroupName'
# Buena práctica de costos: retención de 1 día en los log groups de Container Insights
for lg in application dataplane host performance; do
  aws logs put-retention-policy --log-group-name "/aws/containerinsights/$CLUSTER/$lg" --retention-in-days 1
done
