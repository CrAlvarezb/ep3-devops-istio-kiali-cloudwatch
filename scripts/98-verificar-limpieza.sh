#!/usr/bin/env bash
# IE6 - Verifica que no queden recursos que generen costo
source "$(dirname "$0")/env.sh"
echo "== Clústeres EKS ==";            aws eks list-clusters --query clusters --output text
echo "== Instancias EC2 activas ==";   aws ec2 describe-instances --filters Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId' --output text
echo "== Load Balancers (ELB/ALB/NLB) =="; aws elb describe-load-balancers --query 'LoadBalancerDescriptions[].LoadBalancerName' --output text; aws elbv2 describe-load-balancers --query 'LoadBalancers[].LoadBalancerName' --output text
echo "== NAT Gateways ==";             aws ec2 describe-nat-gateways --filter Name=state,Values=available,pending --query 'NatGateways[].NatGatewayId' --output text
echo "== Elastic IPs ==";              aws ec2 describe-addresses --query 'Addresses[].PublicIp' --output text
echo "== Volúmenes EBS ==";            aws ec2 describe-volumes --query 'Volumes[].VolumeId' --output text
echo "== Stacks CloudFormation eksctl =="; aws cloudformation list-stacks --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE DELETE_FAILED ROLLBACK_COMPLETE --query "StackSummaries[?starts_with(StackName,'eksctl-')].StackName" --output text
echo "== Log groups del clúster ==";   aws logs describe-log-groups --query "logGroups[?contains(logGroupName,'$CLUSTER')].logGroupName" --output text
echo "(Si todas las secciones están vacías, la limpieza está completa)"
