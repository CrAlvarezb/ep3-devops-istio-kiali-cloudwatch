#!/usr/bin/env bash
# IE1 - Crea el clúster EKS con eksctl usando el LabRole (sin roles IAM nuevos)
set -euo pipefail
cd "$(dirname "$0")/.." && source scripts/env.sh
aws sts get-caller-identity
eksctl create cluster -f cluster/cluster.yaml
aws eks update-kubeconfig --name "$CLUSTER" --region "$AWS_REGION"
kubectl get nodes -o wide
eksctl get nodegroup --cluster "$CLUSTER"
