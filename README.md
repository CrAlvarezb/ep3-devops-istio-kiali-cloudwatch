# EP3 DOY0101 · Observabilidad de microservicios con Istio, Kiali y CloudWatch

Despliegue de la aplicación de microservicios **Bookinfo** en **Amazon EKS** (AWS Academy Learner Lab),
incorporada a una malla de servicios **Istio**, observada con **Kiali + Prometheus** (capa de malla) y
**Amazon CloudWatch Container Insights** (capa de infraestructura), con limpieza completa de recursos.

📄 **Informe completo con evidencias:** [docs/INFORME.md](docs/INFORME.md)

![Arquitectura](docs/capturas/arquitectura.png)

## Estructura del repositorio

```
cluster/cluster.yaml              # Configuración eksctl (LabRole, sin roles IAM nuevos)  -> IE1
k8s/bookinfo/namespace.yaml       # Namespace con istio-injection=enabled                 -> IE2
k8s/bookinfo/bookinfo.yaml        # Microservicios Bookinfo (productpage, details, reviews v1-v3, ratings)
k8s/bookinfo/bookinfo-gateway.yaml# Gateway + VirtualService de entrada
k8s/bookinfo/destination-rule-all.yaml
k8s/bookinfo/fault-injection.yaml # Fallas controladas (HTTP 500 y retardos) para observar errores/latencia
k8s/observabilidad/prometheus.yaml# Prometheus (addon Istio 1.32)                          -> IE3
k8s/observabilidad/kiali.yaml     # Kiali (addon Istio 1.32)
k8s/observabilidad/kiali-lb.yaml  # Service tipo LoadBalancer para exponer Kiali
k8s/trafico/traffic-generator.yaml# Generador de tráfico continuo
scripts/01-crear-cluster.sh       # IE1
scripts/02-istio-bookinfo.sh      # IE2
scripts/03-kiali-prometheus.sh    # IE3
scripts/04-cloudwatch.sh          # IE4 (add-on amazon-cloudwatch-observability)
scripts/99-limpieza.sh            # IE6 limpieza completa
scripts/98-verificar-limpieza.sh  # IE6 verificación de que no quedan recursos con costo
scripts/evidencias/               # utilidades para generar capturas de evidencia
docs/INFORME.md                   # Informe (IE5) con capturas
docs/capturas/                    # Capturas de pantalla
docs/evidencias/                  # Salidas reales de los comandos (texto)
```

## Requisitos

AWS CLI v2, kubectl, eksctl, istioctl (Istio 1.32) y helm, en Git Bash. Credenciales del Learner Lab en `~/.aws/credentials`.

## Ejecución (reproducible)

```bash
source scripts/env.sh
bash scripts/01-crear-cluster.sh      # ~20 min
bash scripts/02-istio-bookinfo.sh
bash scripts/03-kiali-prometheus.sh   # imprime la URL de Kiali y de Bookinfo
bash scripts/04-cloudwatch.sh
# ... observar en Kiali y CloudWatch ...
bash scripts/99-limpieza.sh           # elimina TODO y verifica
```
