"""Consulta la API HTTP de Prometheus (query_range) y genera un panel HTML con gráficos SVG.
Uso: python prom_chart.py <minutos> <salida.html>   (requiere port-forward a localhost:9090)"""
import datetime as dt, html, json, sys, time, urllib.parse, urllib.request, importlib.util, os

MIN, OUT = int(sys.argv[1]), sys.argv[2]
end = time.time(); start = end - MIN * 60

QUERIES = [
    ("Solicitudes por segundo por servicio y código HTTP (reporter=source)", "req/s",
     'sum by (destination_service_name, response_code) (rate(istio_requests_total{reporter="source",destination_service_namespace="bookinfo"}[1m]))',
     lambda m: f'{m.get("destination_service_name")} {m.get("response_code")}'),
    ("Tasa de error 5xx por servicio (%) (reporter=source)", "%",
     '100 * sum by (destination_service_name) (rate(istio_requests_total{reporter="source",destination_service_namespace="bookinfo",response_code=~"5.."}[1m])) / sum by (destination_service_name) (rate(istio_requests_total{reporter="source",destination_service_namespace="bookinfo"}[1m]))',
     lambda m: m.get("destination_service_name")),
    ("Latencia p95 por servicio (ms)", "ms",
     'histogram_quantile(0.95, sum by (le, destination_service_name) (rate(istio_request_duration_milliseconds_bucket{reporter="destination",destination_service_namespace="bookinfo"}[1m])))',
     lambda m: m.get("destination_service_name")),
    ("Latencia p50 por servicio (ms)", "ms",
     'histogram_quantile(0.50, sum by (le, destination_service_name) (rate(istio_request_duration_milliseconds_bucket{reporter="destination",destination_service_namespace="bookinfo"}[1m])))',
     lambda m: m.get("destination_service_name")),
]

def fetch(q, label):
    url = "http://localhost:9090/api/v1/query_range?" + urllib.parse.urlencode(
        {"query": q, "start": start, "end": end, "step": 30})
    data = json.load(urllib.request.urlopen(url, timeout=30))["data"]["result"]
    out = []
    for s in data:
        vals = [(dt.datetime.fromtimestamp(float(t), dt.timezone.utc).isoformat().replace("+00:00", "Z"), float(v))
                for t, v in s["values"] if v not in ("NaN", "+Inf", "-Inf")]
        ts = [t for t, _ in vals]; vs = [v for _, v in vals]
        out.append({"Label": label(s["metric"]), "Timestamps": ts, "Values": vs})
    return out

sys.argv = ["x", "ep3-istio", "1", os.devnull]  # reutiliza la función chart() de cw_chart.py sin consultar AWS
src = open(os.path.join(os.path.dirname(__file__), "cw_chart.py"), encoding="utf-8").read()
ns = {}; exec(src.split("panels = [")[0], ns)
chart = ns["chart"]
body = "".join(f'<div class="card">{chart(t, u, fetch(q, lab))}</div>' for t, u, q, lab in QUERIES)
now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
qs = "".join(f"<li><code>{html.escape(q)}</code></li>" for _, _, q, _ in QUERIES)
page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;padding:18px;background:#1f2329;font-family:'Segoe UI',Arial,sans-serif;color:#e5e7eb}}
h1{{font-size:20px;margin:0 0 4px}} p{{margin:0 0 12px;color:#9ca3af;font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(2,660px);gap:14px}}
.card{{background:#fff;border-radius:8px;padding:8px;color:#111}} ul{{font-size:11px;color:#9ca3af;margin:10px 0 0;padding-left:18px}}
svg text{{font-family:'Segoe UI',Arial,sans-serif}}</style></head><body>
<h1>Prometheus · métricas de la malla Istio (namespace bookinfo)</h1>
<p>Datos reales de la API <code>/api/v1/query_range</code> de Prometheus (step 30 s, últimos {MIN} min) · generado {now}</p>
<div class="grid">{body}</div><ul>{qs}</ul></body></html>"""
open(OUT, "w", encoding="utf-8").write(page); print("panel:", OUT)
