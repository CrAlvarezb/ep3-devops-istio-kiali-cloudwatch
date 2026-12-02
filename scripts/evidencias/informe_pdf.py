"""Convierte docs/INFORME.md a HTML (renderizador Markdown de GitHub vía `gh api`) y a PDF (Chrome headless).
Uso: python informe_pdf.py <salida.pdf>"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
md = open(os.path.join(ROOT, "docs", "INFORME.md"), encoding="utf-8").read()
r = subprocess.run(["gh", "api", "-X", "POST", "/markdown", "--input", "-"], input=json.dumps({"text": md, "mode": "markdown"}),
                   capture_output=True, text=True, encoding="utf-8", check=True)
css = """body{font-family:'Segoe UI',Arial,sans-serif;max-width:980px;margin:0 auto;padding:30px;color:#1f2328;font-size:13.5px;line-height:1.55}
h1{font-size:26px;border-bottom:2px solid #d0d7de;padding-bottom:8px} h2{font-size:20px;border-bottom:1px solid #d0d7de;padding-bottom:5px;margin-top:34px;page-break-before:auto}
h3{font-size:16px;margin-top:22px} table{border-collapse:collapse;margin:10px 0;width:100%} th,td{border:1px solid #d0d7de;padding:5px 8px;text-align:left;vertical-align:top}
th{background:#f6f8fa} code{background:#eff1f3;padding:1px 4px;border-radius:4px;font-size:12px} pre{background:#f6f8fa;padding:10px;border-radius:6px;overflow:auto}
img{max-width:100%;border:1px solid #d0d7de;border-radius:6px;margin:8px 0;page-break-inside:avoid} blockquote{border-left:4px solid #d0d7de;margin:10px 0;padding:4px 14px;color:#57606a;background:#f6f8fa}
a{color:#0969da;text-decoration:none} .anchor{display:none} @page{size:A4;margin:14mm}"""
html_path = os.path.join(ROOT, "docs", "INFORME.html")
open(html_path, "w", encoding="utf-8").write(f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Informe EP3</title><style>{css}</style></head><body>{r.stdout}</body></html>')
out = os.path.abspath(sys.argv[1])
with tempfile.TemporaryDirectory() as prof:
    subprocess.run([r"C:\Program Files\Google\Chrome\Application\chrome.exe", "--headless=new", "--disable-gpu", f"--user-data-dir={prof}",
                    "--no-pdf-header-footer", f"--print-to-pdf={out}", "file:///" + html_path.replace("\\", "/")], check=True, capture_output=True, timeout=180)
print("html:", html_path); print("pdf:", out)
