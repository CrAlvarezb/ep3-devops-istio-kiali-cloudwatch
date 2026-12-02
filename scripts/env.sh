#!/usr/bin/env bash
# Agrega al PATH las herramientas instaladas con winget (Git Bash en Windows)
W="$LOCALAPPDATA/Microsoft/WinGet/Packages"
export PATH="$PATH:$W/eksctl.eksctl_Microsoft.Winget.Source_8wekyb3d8bbwe:$W/Helm.Helm_Microsoft.Winget.Source_8wekyb3d8bbwe/windows-amd64:$W/Istio.Istio_Microsoft.Winget.Source_8wekyb3d8bbwe/istio-1.32.0/bin"
export CLUSTER=ep3-istio AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1
export MSYS_NO_PATHCONV=1   # evita que Git Bash convierta rutas como /aws/... en rutas de Windows
