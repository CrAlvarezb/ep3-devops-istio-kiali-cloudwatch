"""Obtiene métricas reales de CloudWatch Container Insights (aws cloudwatch get-metric-data)
y genera un panel HTML con gráficos SVG para la evidencia del informe.

Uso: python cw_chart.py <cluster> <minutos> <salida.html>
"""
import datetime as dt
import html
import json
import subprocess
import sys

CLUSTER, MINUTES, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
NS = ["bookinfo", "istio-system", "amazon-cloudwatch", "trafico", "kube-system"]
COLORS = ["#2563eb", "#16a34a", "#d97706", "#7c3aed", "#dc2626", "#0891b2"]


def q(i, metric, dims, stat="Average"):
    return {"Id": f"m{i}", "Label": dims.get("Namespace", dims.get("NodeName", CLUSTER)),
            "MetricStat": {"Metric": {"Namespace": "ContainerInsights", "MetricName": metric,
                                      "Dimensions": [{"Name": k, "Value": v} for k, v in dims.items()]},
                           "Period": 60, "Stat": stat}}


def fetch(queries):
    end = dt.datetime.now(dt.timezone.utc)
    start = end - dt.timedelta(minutes=MINUTES)
    r = subprocess.run(["aws", "cloudwatch", "get-metric-data", "--metric-data-queries", json.dumps(queries),
                        "--start-time", start.isoformat(), "--end-time", end.isoformat(), "--output", "json"],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["MetricDataResults"]


def chart(title, unit, results, w=640, h=260):
    pad_l, pad_b, pad_t = 50, 30, 50
    series = [(r["Label"], sorted(zip(r["Timestamps"], r["Values"]))) for r in results if r["Values"]]
    allv = [v for _, s in series for _, v in s] or [0]
    alltimes = sorted({t for _, s in series for t, _ in s})
    vmax = max(allv) * 1.15 or 1
    svg = [f'<svg width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg">',
           f'<text x="10" y="22" font-size="15" font-weight="600">{html.escape(title)}</text>']
    pw, ph = w - pad_l - 150, h - pad_b - pad_t
    for k in range(5):
        y = pad_t + ph - ph * k / 4
        svg.append(f'<line x1="{pad_l}" y1="{y}" x2="{pad_l+pw}" y2="{y}" stroke="#e5e7eb"/>'
                   f'<text x="{pad_l-6}" y="{y+4}" font-size="10" text-anchor="end" fill="#6b7280">{vmax*k/4:.1f}</text>')
    if alltimes:
        idx = {t: i for i, t in enumerate(alltimes)}
        n = max(len(alltimes) - 1, 1)
        for lab_i in (0, len(alltimes) // 2, len(alltimes) - 1):
            t = alltimes[lab_i]
            x = pad_l + pw * lab_i / n
            local = dt.datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone().strftime("%H:%M")
            svg.append(f'<text x="{x}" y="{h-10}" font-size="10" text-anchor="middle" fill="#6b7280">{local}</text>')
        for c, (label, s) in enumerate(series):
            pts = " ".join(f"{pad_l + pw*idx[t]/n:.1f},{pad_t + ph - ph*v/vmax:.1f}" for t, v in s)
            col = COLORS[c % len(COLORS)]
            svg.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2"/>')
            last = s[-1][1]
            svg.append(f'<rect x="{pad_l+pw+12}" y="{pad_t+c*20}" width="10" height="10" fill="{col}"/>'
                       f'<text x="{pad_l+pw+26}" y="{pad_t+c*20+9}" font-size="11">{html.escape(label)} ({last:.1f})</text>')
    else:
        svg.append(f'<text x="{w/2}" y="{h/2}" text-anchor="middle" fill="#9ca3af">sin datos aún</text>')
    svg.append(f'<text x="{pad_l}" y="{pad_t-6}" font-size="10" fill="#6b7280">{html.escape(unit)}</text></svg>')
    return "".join(svg)


panels = [
    ("CPU de nodos (%) · node_cpu_utilization", "%", fetch([q(0, "node_cpu_utilization", {"ClusterName": CLUSTER})])),
    ("Memoria de nodos (%) · node_memory_utilization", "%", fetch([q(0, "node_memory_utilization", {"ClusterName": CLUSTER})])),
    ("CPU de pods por namespace (%) · pod_cpu_utilization", "% de CPU del nodo",
     fetch([q(i, "pod_cpu_utilization", {"ClusterName": CLUSTER, "Namespace": n}) for i, n in enumerate(NS)])),
    ("Memoria de pods por namespace (%) · pod_memory_utilization", "% de memoria del nodo",
     fetch([q(i, "pod_memory_utilization", {"ClusterName": CLUSTER, "Namespace": n}) for i, n in enumerate(NS)])),
    ("Pods en ejecución por namespace · namespace_number_of_running_pods", "pods",
     fetch([q(i, "namespace_number_of_running_pods", {"ClusterName": CLUSTER, "Namespace": n}) for i, n in enumerate(NS)])),
    ("Tráfico de red de nodos (bytes/s) · node_network_total_bytes", "bytes/s",
     fetch([q(0, "node_network_total_bytes", {"ClusterName": CLUSTER})])),
]
now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
body = "".join(f'<div class="card">{chart(t, u, r)}</div>' for t, u, r in panels)
page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;padding:18px;background:#f3f4f6;font-family:'Segoe UI',Arial,sans-serif;color:#111827}}
h1{{font-size:20px;margin:0 0 4px}} p{{margin:0 0 14px;color:#4b5563;font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(2,660px);gap:14px}}
.card{{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:8px}}
svg text{{font-family:'Segoe UI',Arial,sans-serif}}</style></head><body>
<h1>Amazon CloudWatch · Container Insights · clúster {html.escape(CLUSTER)}</h1>
<p>Datos reales obtenidos con <code>aws cloudwatch get-metric-data</code> (namespace ContainerInsights, período 60 s,
últimos {MINUTES} min) · generado {now}</p><div class="grid">{body}</div></body></html>"""
open(OUT, "w", encoding="utf-8").write(page)
print("panel:", OUT)
