# Evaluación Parcial N°3 — Observabilidad de microservicios con Istio, Kiali y CloudWatch

| Ítem | Detalle |
|---|---|
| **Asignatura** | DOY0101 · Ingeniería DevOps |
| **Integrantes** | Cristian Álvarez · Cristian Cáceres |
| **Docente** | _Nombre docente_ |
| **Fecha** | Diciembre 2026 |
| **Repositorio** | https://github.com/CrAlvarezb/ep3-devops-istio-kiali-cloudwatch |
| **Entorno** | AWS Academy Learner Lab · cuenta 168930222387 · región us-east-1 |

---

## Índice

1. [Objetivo y alcance](#1-objetivo-y-alcance)
2. [Arquitectura desplegada](#2-arquitectura-desplegada)
3. [IE1 · Clúster EKS con eksctl respetando el Learner Lab](#3-ie1--clúster-eks-con-eksctl-respetando-el-learner-lab)
4. [IE2 · Istio y microservicios con sidecars](#4-ie2--istio-y-microservicios-con-inyección-de-sidecars)
5. [IE3 · Kiali + Prometheus con tráfico real](#5-ie3--kiali--prometheus-y-grafo-de-la-malla-con-tráfico-real)
6. [IE4 · Observabilidad de infraestructura con CloudWatch](#6-ie4--observabilidad-de-infraestructura-con-aws-cloudwatch)
7. [IE5 · Arquitectura de observabilidad y toma de decisiones](#7-ie5--arquitectura-de-observabilidad-y-toma-de-decisiones)
8. [IE6 · Operación responsable y limpieza de recursos](#8-ie6--operación-responsable-y-limpieza-de-recursos)
9. [Problemas encontrados y soluciones](#9-problemas-encontrados-y-soluciones)
10. [Declaración de uso de IA](#10-declaración-de-uso-de-inteligencia-artificial)
11. [Conclusiones y reflexiones individuales](#11-conclusiones-y-reflexiones-individuales)
12. [Referencias](#12-referencias)

---

## 1. Objetivo y alcance

Desplegar una aplicación de microservicios (**Bookinfo**) en un clúster **Amazon EKS** creado con **eksctl**,
incorporarla a una malla de servicios **Istio** con inyección automática de sidecars, observar la malla con
**Kiali + Prometheus**, observar la infraestructura con **Amazon CloudWatch Container Insights** y finalmente
**eliminar todos los recursos**, respetando las restricciones del AWS Academy Learner Lab (sin crear roles IAM).

Herramientas usadas (Git Bash en Windows):

| Herramienta | Versión | Uso |
|---|---|---|
| AWS CLI | 2.36.49 | Credenciales del Lab, EKS, CloudWatch, verificación de limpieza |
| eksctl | 0.232.0 | Creación/eliminación declarativa del clúster (CloudFormation) |
| kubectl | 1.34.1 | Gestión de recursos Kubernetes |
| istioctl | 1.32.0 | Instalación y diagnóstico de Istio |
| Kubernetes (EKS) | 1.35 | Versión del plano de control y nodos |

![Herramientas](capturas/00-herramientas.png)

## 2. Arquitectura desplegada

![Arquitectura de observabilidad](capturas/arquitectura.png)

| Capa | Componente | Namespace | Función |
|---|---|---|---|
| Infraestructura | EKS `ep3-istio` + nodegroup `ng-istio` (2 × t3.large, AL2023) | — | Cómputo del clúster |
| Malla | istiod, istio-ingressgateway, istio-egressgateway | `istio-system` | Plano de control y gateways Envoy |
| Aplicación | productpage, details, reviews v1/v2/v3, ratings | `bookinfo` | Microservicios con sidecar Envoy |
| Tráfico | traffic-generator (curl en bucle) | `trafico` | Carga continua y reproducible |
| Observabilidad de malla | Prometheus 3.10 + Kiali 2.34 | `istio-system` | Métricas L7 y grafo de servicios |
| Observabilidad de infraestructura | CloudWatch Agent + Fluent Bit (add-on `amazon-cloudwatch-observability`) | `amazon-cloudwatch` | Métricas de CPU/memoria/red y logs hacia CloudWatch |

Flujo de una solicitud: **Usuario → ELB → istio-ingressgateway → productpage → (details, reviews v1/v2/v3 → ratings)**.
Cada salto pasa por los proxies Envoy, que generan las métricas `istio_*` que Prometheus recolecta y Kiali dibuja.
En paralelo, en cada nodo, el CloudWatch Agent lee las métricas del kubelet/cAdvisor y Fluent Bit envía los logs de
`/var/log/containers` a CloudWatch Logs.

---

## 3. IE1 · Clúster EKS con eksctl respetando el Learner Lab

El clúster se define de forma **declarativa y reproducible** en [`cluster/cluster.yaml`](../cluster/cluster.yaml):

- `iam.serviceRoleARN` y `managedNodeGroups[].iam.instanceRoleARN` apuntan al **rol existente `LabRole`**, por lo que eksctl
  **no crea roles IAM** (el Learner Lab no lo permite).
- `withOIDC: false`: no se crea proveedor OIDC (también requiere IAM).
- Versión **1.35** (soporte estándar en EKS y compatible con Istio 1.32).
- `t3.large` × 2 (mín 2 / máx 3): 2 vCPU y 8 GiB por nodo, y hasta 35 pods por nodo con la VPC CNI, suficiente para Istio + Bookinfo + addons.
- Logs del plano de control (`api`, `audit`, `authenticator`) enviados a CloudWatch con **retención de 1 día** para controlar costos.

![cluster.yaml](capturas/01a-cluster-yaml.png)

Creación: `bash scripts/01-crear-cluster.sh` (≈ 15 min; log completo en [`docs/evidencias/01-eksctl-create.log`](evidencias/01-eksctl-create.log)).
eksctl generó dos stacks de CloudFormation (`eksctl-ep3-istio-cluster` y `eksctl-ep3-istio-nodegroup-ng-istio`), ambos en `CREATE_COMPLETE`, sin rollbacks.

![Clúster y nodos](capturas/01b-cluster-nodos.png)

**Resultado:** clúster `ACTIVE`, rol IAM = `LabRole`, 2 nodos `Ready` con Kubernetes v1.35.9, stacks gestionados por eksctl.

---

## 4. IE2 · Istio y microservicios con inyección de sidecars

Script: [`scripts/02-istio-bookinfo.sh`](../scripts/02-istio-bookinfo.sh)

1. `istioctl x precheck` → valida que el clúster soporta Istio.
2. `istioctl install --set profile=demo -y` → instala istiod, ingress y egress gateway (perfil demo: access logs de Envoy activos y trazas al 100%).
3. Namespace `bookinfo` con la etiqueta **`istio-injection=enabled`** ([`k8s/bookinfo/namespace.yaml`](../k8s/bookinfo/namespace.yaml)).
4. Despliegue de Bookinfo, del Gateway/VirtualService de entrada y de las DestinationRules con los subsets v1/v2/v3.

![Istio instalado](capturas/02a-istio-instalado.png)

**Todos los pods quedan `2/2 Running`**: contenedor de la aplicación + `istio-proxy` (Envoy). En Istio 1.32, el sidecar se
inyecta como *native sidecar* (initContainer con `restartPolicy: Always`), por eso aparece en la columna INIT junto a `istio-init`.
`istioctl proxy-status` muestra todos los proxies sincronizados con istiod (CDS, LDS, EDS, RDS) y `istioctl analyze` no reporta problemas.

![Bookinfo con sidecars](capturas/02b-bookinfo-sidecars.png)

Aplicación funcionando a través del Istio Ingress Gateway (`/productpage`). El mensaje *"Ratings service is currently unavailable"*
es esperado: corresponde a la **falla inyectada a propósito** en `ratings` (sección 5) para observar errores en la malla.

![Bookinfo productpage](capturas/02c-bookinfo-productpage.png)

---

## 5. IE3 · Kiali + Prometheus y grafo de la malla con tráfico real

Script: [`scripts/03-kiali-prometheus.sh`](../scripts/03-kiali-prometheus.sh)

- Prometheus y Kiali se instalan con los addons oficiales de Istio 1.32 ([`k8s/observabilidad/`](../k8s/observabilidad/)).
- Kiali se expone con un **Service tipo `LoadBalancer`** ([`kiali-lb.yaml`](../k8s/observabilidad/kiali-lb.yaml), puerto 80 → 20001), que crea un ELB en AWS.
- **Tráfico real y continuo:** el Deployment [`traffic-generator`](../k8s/trafico/traffic-generator.yaml) (namespace `trafico`, también en la malla) hace solicitudes en bucle al ingress gateway.
- **Fallas controladas** ([`fault-injection.yaml`](../k8s/bookinfo/fault-injection.yaml)) para tener algo que analizar:
  - `ratings`: el 20% de las solicitudes recibe **HTTP 500** (`fault.abort`).
  - `details`: el 10% de las solicitudes recibe un **retardo de 1,5 s** (`fault.delay`).

![Kiali expuesto por LoadBalancer](capturas/03i-kiali-loadbalancer.png)

### 5.1 Grafo de la malla (rutas)

![Grafo de Kiali](capturas/03a-kiali-grafo.png)

El grafo *Versioned app graph* (namespaces `bookinfo` + `trafico`) muestra **6 aplicaciones (8 versiones), 5 servicios y 13 conexiones**:
`traffic-generator → istio-ingressgateway → productpage v1 → details v1` y `→ reviews v1/v2/v3`; solo **reviews v2 y v3 llaman a ratings v1**
(v1 no muestra estrellas). El tráfico hacia reviews se reparte en partes casi iguales (round-robin) entre las 3 versiones.

### 5.2 Errores

Las aristas `reviews v2 → ratings` y `reviews v3 → ratings` aparecen en **rojo**, con alrededor de un 20% de error (5xx), que coincide con la falla inyectada.
En la lista de aplicaciones, `reviews` aparece con salud **degradada/crítica** porque sus llamadas salientes fallan, aunque sus propios pods estén sanos.

![Salud de aplicaciones](capturas/03c-kiali-aplicaciones-salud.png)

El **resumen de Kiali** muestra los *Insights de servicios*: `ratings` con **20,31% de errores** (el único servicio en falla) y la
latencia más alta en `istio-ingressgateway` y `productpage` (**1,50 s**), por el retardo inyectado en `details`.

![Resumen de Kiali](capturas/03k-kiali-resumen.png)

### 5.3 Latencias

Grafo con etiquetas de **tiempo de respuesta p95** (últimos 10 min):

![Latencias en el grafo](capturas/03b-kiali-latencias.png)

| Arista | p95 observado | Interpretación |
|---|---|---|
| ingressgateway → productpage | ≈ 1,57 s | Arrastra el retardo de `details`: productpage espera la respuesta de details antes de responder |
| productpage → details | ≈ 5 ms (sin falla) | El 10% de las llamadas con retardo de 1,5 s se ve en el p95 de productpage |
| productpage → reviews v1 / v2 / v3 | ≈ 15 / 25 / 30 ms | v2 y v3 llaman además a ratings, por eso tardan más que v1 |
| reviews → ratings | ≈ 4 ms | Responde rápido; su problema son los errores, no la latencia |

![Métricas de productpage](capturas/03e-kiali-productpage-latencia.png)

![Métricas de ratings](capturas/03d-kiali-ratings-metricas.png)

### 5.4 Prometheus (fuente de datos de Kiali)

Kiali no guarda métricas propias: consulta a Prometheus las series `istio_requests_total` e
`istio_request_duration_milliseconds_bucket` que exponen los proxies Envoy. El panel siguiente se generó con la
**API HTTP de Prometheus** (`/api/v1/query_range`), con las consultas PromQL que aparecen al pie:

![Consulta en Prometheus](capturas/03h-prometheus-requests.png)

- **Tasa de error de `ratings` ≈ 20%** (`ratings 500` ≈ 2,7 req/s frente a `ratings 200` ≈ 10,2 req/s), igual a la falla configurada.
- **Hallazgo:** con `reporter="destination"` los 500 **no aparecen**. La falla `abort` la aplica el Envoy **cliente** (sidecar de reviews),
  así que la solicitud nunca llega al pod de ratings. Para ver errores generados por la malla hay que mirar las métricas del lado **origen** (`reporter="source"`).
- El p95 de productpage (≈ 1,2–1,8 s) frente a su p50 (≈ 25 ms) muestra una **cola de latencia**: la mayoría de las solicitudes son rápidas y un 10% es lenta.
- A las 19:13 el volumen de solicitudes se **triplica** por la prueba de carga (sección 7.1).

### 5.5 Workloads, sidecars y malla

Kiali confirma que todos los workloads tienen sidecar (en la columna *Detalles* no aparece la advertencia *Missing Sidecar*).
A nivel de workload se ve con más precisión **quién** está afectado: solo `reviews-v2` y `reviews-v3` aparecen en rojo (son las
versiones que llaman a ratings), mientras que `reviews-v1` está sano. La vista *Mesh*
muestra un plano de control (`istiod` 1.32.0) que gestiona el plano de datos de 2 namespaces sobre Kubernetes v1.35.

![Workloads](capturas/03f-kiali-workloads-sidecar.png)

![Mesh](capturas/03g-kiali-mesh.png)

---

## 6. IE4 · Observabilidad de infraestructura con AWS CloudWatch

Script: [`scripts/04-cloudwatch.sh`](../scripts/04-cloudwatch.sh). Se usa el **add-on administrado de EKS
`amazon-cloudwatch-observability`**, que instala:

- **CloudWatch Agent** (DaemonSet): métricas de Container Insights (CPU, memoria, red, disco, reinicios) por clúster, nodo, namespace, pod y contenedor.
- **Fluent Bit** (DaemonSet): envía los logs de los contenedores y de los nodos a CloudWatch Logs.

Los agentes usan los permisos del **LabRole** de los nodos (sin IRSA ni roles nuevos).

![Add-on CloudWatch](capturas/04a-cloudwatch-addon.png)

### 6.1 Métricas (Container Insights)

El add-on publica **más de 2.000 series** en el namespace `ContainerInsights` (por clúster, nodo, namespace, pod y contenedor).
El panel siguiente se generó con `aws cloudwatch get-metric-data` (datos reales, período de 60 s):

![Métricas CloudWatch](capturas/04c-cloudwatch-metricas.png)

- CPU de nodos ≈ 11% y memoria ≈ 17% en reposo: el clúster tiene holgura (2 × t3.large es suficiente).
- Por namespace, `bookinfo` es el que más memoria usa (≈ 1,7% del nodo), seguido de `istio-system` (≈ 1,1%).
- `namespace_number_of_running_pods` confirma 6 pods en `bookinfo`, 5 en `istio-system`, 5 en `amazon-cloudwatch` y 8 en `kube-system`.

> Las mismas métricas se pueden ver en la consola: **CloudWatch → Insights → Container Insights → ep3-istio**.

### 6.2 Logs de contenedores (CloudWatch Logs Insights)

Log groups creados: `/aws/containerinsights/ep3-istio/{application,dataplane,host,performance}` y `/aws/eks/ep3-istio/cluster`.
Como el perfil demo de Istio activa los *access logs* de Envoy, en CloudWatch también queda el detalle de cada solicitud.
La consulta muestra las respuestas **`500 FI fault_filter_abort`** de `ratings`: es la misma falla que Kiali muestra en rojo, vista ahora desde los logs.

![Logs Insights](capturas/04b-cloudwatch-logs-insights.png)

### 6.3 Logs del plano de control EKS (auditoría)

![Plano de control](capturas/04d-cloudwatch-plano-control.png)

### 6.4 Diferencia de roles: Kiali + Prometheus vs. CloudWatch

| Pregunta | Kiali + Prometheus (malla) | CloudWatch Container Insights (infraestructura) |
|---|---|---|
| ¿Qué observa? | Comunicación **entre servicios** (capa 7): solicitudes, códigos HTTP, latencias, mTLS, topología | **Recursos** de nodos, pods y contenedores: CPU, memoria, red, disco, reinicios; logs |
| Fuente de datos | Proxies Envoy (sidecars) → Prometheus | kubelet/cAdvisor + archivos de log en cada nodo |
| Granularidad | Servicio, versión y arista origen→destino | Clúster, nodo, namespace, pod y contenedor |
| Dónde vive | Dentro del clúster (se pierde al borrarlo) | Servicio administrado de AWS (persiste fuera del clúster) |
| Pregunta típica | “¿Qué servicio falla y quién lo llama?” | “¿Falta CPU o memoria? ¿Hay que escalar nodos?” |
| Alertas / retención | Retención corta en Prometheus (demo) | Alarmas CloudWatch, retención configurable, Logs Insights |

---

## 7. IE5 · Arquitectura de observabilidad y toma de decisiones

La arquitectura (sección 2) separa la observabilidad en **dos capas complementarias**:

- **Capa de malla (Kiali + Prometheus):** responde *cómo se comunican* los servicios. Los sidecars Envoy miden cada
  solicitud (origen, destino, versión, código HTTP, duración) y Prometheus guarda esas series. Kiali las convierte en un
  **grafo de dependencias en vivo** con salud por servicio, y además valida la configuración de Istio (VirtualServices, DestinationRules, mTLS).
- **Capa de infraestructura (CloudWatch Container Insights):** responde *con qué recursos* funcionan. Mide CPU, memoria,
  red y estado de nodos y pods, y **centraliza los logs** (aplicación, Envoy, nodos y plano de control de EKS) fuera del clúster,
  con retención, consultas (Logs Insights) y alarmas.

**Tabla de señales y decisiones posibles** (catálogo de referencia):

| Señal observada | Dónde se ve | Decisión técnica que habilita |
|---|---|---|
| Arista en rojo / % de 5xx alto entre dos servicios | Kiali (grafo), Prometheus `istio_requests_total` | Aislar qué servicio y qué versión falla; aplicar `retries`/`timeout`/circuit breaker; hacer rollback de una versión |
| p95/p99 alto con p50 normal | Kiali (edge labels), Prometheus histogram | Buscar la dependencia lenta (aquí `details`); definir timeouts; revisar código o caché |
| Reparto de tráfico entre versiones (v1/v2/v3) | Kiali (traffic distribution) | Validar un canary o un A/B antes de promover una versión |
| CPU/memoria de nodos o pods en aumento | CloudWatch `node_*` / `pod_*_utilization` | Escalar el nodegroup, configurar HPA, ajustar `requests/limits` |
| Reinicios de contenedores / pods pendientes | CloudWatch (`pod_container_status_*`, `node_status_*`) | Revisar OOMKill o capacidad; aumentar memoria o nodos |
| Detalle de un error (respuesta, flag `FI`, request-id) | CloudWatch Logs Insights (access log de Envoy) | Root-cause con evidencia; auditoría; correlación por `x-request-id` |
| Quién cambió qué en el clúster | CloudWatch `/aws/eks/.../cluster` (audit) | Trazabilidad de cambios y seguridad |

> ✍️ **Para completar con palabras del equipo:** la pauta no permite usar IA para las justificaciones técnicas.
> Usen los datos medidos y las preguntas guía de abajo para explicar **qué decidirían ustedes y por qué**.

**Datos medidos en este despliegue (para usar en el análisis):**

- Tasa de error de `ratings`: ≈ 20% de 5xx (Kiali, aristas en rojo) = `500 FI fault_filter_abort` en los logs de Envoy en CloudWatch.
- Latencia: el 10% de las solicitudes a `details` tarda ≈ 1,5 s (se ve en los p95/p99 de Kiali y en los tiempos del traffic-generator).
- Infraestructura en reposo: CPU de nodos ≈ 11%, memoria ≈ 17%.
- Prueba de carga (6 réplicas del generador): _ver sección 7.1_.

**Preguntas guía para redactar:**

1. ¿Qué muestra Kiali que CloudWatch no puede mostrar, y viceversa?
2. Si `reviews` aparece degradado en Kiali pero sus pods tienen CPU y memoria bajas en CloudWatch, ¿dónde está el problema y qué harían?
3. Con la prueba de carga: ¿la CPU de los nodos justifica escalar el nodegroup o un HPA? ¿Por qué?
4. ¿Qué alarma de CloudWatch configurarían y con qué umbral? ¿Qué regla de Istio (retries, timeouts, circuit breaker) aplicarían para el error de `ratings`?

### 7.1 Prueba de carga (correlación malla ↔ infraestructura)

Entre las **19:13 y las 19:17** se escaló el generador de tráfico de 1 a **6 réplicas**
(`kubectl scale deploy/traffic-generator -n trafico --replicas=6`) para observar el mismo evento desde las dos capas.

| Indicador | Herramienta | Antes (1 réplica) | Durante (6 réplicas) |
|---|---|---|---|
| Solicitudes/s que entran a la malla | Kiali | ≈ 2,6 req/s | ≈ 15,4 req/s |
| Tasa de error reviews → ratings | Kiali / Prometheus | ≈ 20% | ≈ 18–20% (no cambia: es una falla fija, no de capacidad) |
| p50 productpage | Prometheus | ≈ 25 ms | ≈ 22–30 ms (sin degradación) |
| CPU de nodos (`node_cpu_utilization`) | CloudWatch | ≈ 11% | ≈ 27% |
| CPU de pods `bookinfo` (`pod_cpu_utilization`) | CloudWatch | ≈ 1,1% | ≈ 4,2% |
| Memoria de nodos | CloudWatch | ≈ 17% | ≈ 19% |
| Pods en `trafico` | CloudWatch | 1 | 6 |

Grafo de Kiali durante la carga (≈ 15 req/s; las aristas hacia ratings siguen con ~20% de error):

![Kiali durante la carga](capturas/07a-carga-kiali-grafo.png)

Consumo por contenedor durante la carga (`kubectl top`): el contenedor que más CPU usa es `productpage` (≈ 141m), y cada
sidecar `istio-proxy` agrega ≈ 10–50m de CPU y ≈ 37–40 MiB de memoria. Ese es el **costo de la malla** que se ve en CloudWatch.

![kubectl top durante la carga](capturas/07b-carga-kubectl-top.png)

Métricas de CloudWatch antes, durante y después de la carga:

![CloudWatch prueba de carga](capturas/07c-carga-cloudwatch.png)

---

## 8. IE6 · Operación responsable y limpieza de recursos

### 8.1 Control de costos durante la operación

| Recurso | Costo aprox. (us-east-1) | Medida aplicada |
|---|---|---|
| Plano de control EKS | USD 0,10/h | Clúster creado solo durante la sesión de trabajo y eliminado al final |
| 2 × EC2 t3.large | ≈ USD 0,083/h c/u | Tamaño mínimo que soporta Istio + addons; `maxSize: 3` para no sobrepasar los límites del Lab |
| 2 × Classic Load Balancer (Kiali, ingress) | ≈ USD 0,025/h c/u | Se eliminan **antes** que el clúster (si no, quedan huérfanos y cobrando) |
| CloudWatch Logs + Container Insights | Por GB ingerido / métricas | Retención de 1 día en los logs del plano de control; log groups eliminados al final |
| **Total estimado de la práctica (~1,5 h)** | **≈ USD 0,50** | Lejos del presupuesto del Learner Lab |

Otras prácticas: todo es reproducible desde scripts (se puede destruir y recrear sin miedo), los recursos tienen etiquetas
(`proyecto=EP3-DOY0101`), no se crearon roles IAM y se trabajó en una sola región.

### 8.2 Procedimiento de limpieza

Script: [`scripts/99-limpieza.sh`](../scripts/99-limpieza.sh). El **orden importa**:

1. Borrar los **Services tipo LoadBalancer** (`kiali-lb`) y desinstalar Istio (`istioctl uninstall --purge`, que elimina el ELB del ingress gateway).
   Si se borra el clúster primero, los ELB creados por Kubernetes **no** están en el stack de CloudFormation y quedan huérfanos.
2. Eliminar el add-on `amazon-cloudwatch-observability`.
3. `eksctl delete cluster -f cluster/cluster.yaml --wait`, que elimina el nodegroup (instancias EC2, volúmenes EBS) y el clúster, borrando los stacks de CloudFormation.
4. Eliminar los **log groups** de CloudWatch del clúster (no se borran solos).
5. Verificar con [`scripts/98-verificar-limpieza.sh`](../scripts/98-verificar-limpieza.sh).

### 8.3 Evidencia de la limpieza

Ejecución de `scripts/99-limpieza.sh` el 02-12-2026 (log completo en [`docs/evidencias/99-limpieza.log`](evidencias/99-limpieza.log)):

| Hora | Paso | Resultado |
|---|---|---|
| 19:22 | `kubectl delete` del generador de tráfico y del Service `kiali-lb` | ELB de Kiali eliminado |
| 19:22 | `istioctl uninstall --purge -y` + borrado de namespaces `istio-system` y `bookinfo` | *Uninstall complete*: ELB del ingress gateway eliminado |
| 19:22 | `aws eks delete-addon amazon-cloudwatch-observability` | Add-on eliminado |
| 19:23 → 19:32 | `eksctl delete cluster` → stack `eksctl-ep3-istio-nodegroup-ng-istio` | 2 instancias t3.large en `terminated` |
| 19:32 → 19:35 | Stack `eksctl-ep3-istio-cluster` (plano de control, VPC, subredes, NAT) | *all cluster resources were deleted* |
| 19:36 | `aws logs delete-log-group` × 5 | Log groups `/aws/containerinsights/ep3-istio/*` y `/aws/eks/ep3-istio/cluster` eliminados |

**Verificación final** ([`scripts/98-verificar-limpieza.sh`](../scripts/98-verificar-limpieza.sh)): no queda ningún clúster EKS,
instancia EC2, volumen EBS, Load Balancer, NAT Gateway, Elastic IP, VPC, stack de CloudFormation ni log group del proyecto.

![Verificación de limpieza](capturas/08a-verificacion-limpieza.png)

Los dos stacks de eksctl quedan en `DELETE_COMPLETE`, las instancias del nodegroup en `terminated`, EKS responde
*No cluster found for name: ep3-istio* y se eliminó el contexto del kubeconfig local:

![Stacks eliminados](capturas/08b-stacks-eliminados.png)

> **Nota de transparencia:** la verificación lista, como información, dos instancias `t3.micro` (`otraversion` y `devops_ejemplo`)
> que **no pertenecen a este proyecto**: son de actividades anteriores en la misma cuenta del Learner Lab y se reinician
> automáticamente al iniciar cada sesión del Lab. No se eliminaron porque no forman parte del alcance de este encargo.

**Costo de la práctica:** el clúster estuvo activo ≈ 46 min (18:49 → 19:35) y los Load Balancers ≈ 15 min,
por un costo estimado menor a **USD 0,50** del presupuesto del Learner Lab.

---

## 9. Problemas encontrados y soluciones

| Problema | Causa | Solución |
|---|---|---|
| `istioctl verify-install` → *unknown command* | El comando se eliminó en las versiones recientes de Istio | Se reemplazó por `istioctl version` + `kubectl get pods,svc -n istio-system` + `istioctl analyze` |
| `istioctl analyze` → `IST0173` en DestinationRule `ratings` | El sample `destination-rule-all.yaml` define los subsets `v2-mysql` y `v2-mysql-vm`, que no se despliegan | Se quitaron esos subsets del manifiesto; `analyze` quedó sin observaciones |
| `aws logs describe-log-groups --log-group-name-prefix /aws/...` falla en Git Bash | Git Bash (MSYS) convierte `/aws/...` en una ruta de Windows | `export MSYS_NO_PATHCONV=1` en [`scripts/env.sh`](../scripts/env.sh) |
| Credenciales del Lab expiran (`InvalidClientTokenId`) | Los tokens del Learner Lab duran ~4 h | Copiar de nuevo el bloque *AWS CLI* de *AWS Details* a `~/.aws/credentials` al iniciar cada sesión |

---

## 10. Declaración de uso de Inteligencia Artificial

> ✍️ **Completar por el equipo** según https://bibliotecas.duoc.cl/ia (herramienta usada, para qué y cómo se validó).

---

## 11. Conclusiones y reflexiones individuales

### Conclusiones del equipo

Logramos levantar todo el entorno en AWS respetando los límites de Learner Lab. Comprobamos que usar Kiali y CloudWatch
juntos es mucho mejor que usarlos separados: Kiali nos mostró qué servicio fallaba y dónde había lentitud.

### Reflexión individual — Cristian Álvarez

Me sirvió mucho ver cómo se complementan ambas herramientas en la práctica. Si solo mirábamos Kiali parecía que reviews
estaba fallando por sí solo, pero CloudWatch nos demostró que la CPU y memoria estaban bien y que el problema real venía
de ratings. También comprobé que usar scripts ahorra mucho tiempo y evita errores manuales.

### Reflexión individual — Cristian Cáceres

Esta práctica me ayudó a entender mejor cómo funciona Istio y cómo permite simular fallas sin tener que modificar el
código de la aplicación. Por otro lado, aprendí lo importante que es limpiar bien los recursos en orden (como borrar los
load balancers antes que el clúster) para no dejar nada cobrando en AWS.

---

## 12. Referencias

- Istio. *Getting Started* y *Bookinfo Application*. https://istio.io/latest/docs/
- Istio. *Fault Injection*. https://istio.io/latest/docs/tasks/traffic-management/fault-injection/
- Kiali. *Documentation*. https://kiali.io/docs/
- eksctl. *Config file schema*. https://eksctl.io/usage/schema/
- AWS. *Container Insights for Amazon EKS (amazon-cloudwatch-observability add-on)*. https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/install-CloudWatch-Observability-EKS-addon.html
- AWS. *Amazon EKS control plane logging*. https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html
