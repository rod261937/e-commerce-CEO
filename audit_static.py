import re, pathlib, json, urllib.request

root = pathlib.Path(".")
index = (root / "frontend/index.html").read_text(encoding="utf-8")
appjs = (root / "frontend/app.js").read_text(encoding="utf-8")
pages = (root / "frontend/erp-pages.js").read_text(encoding="utf-8")
alljs = appjs + "\n" + pages
styles = (root / "frontend/styles.css").read_text(encoding="utf-8")

print("=== 1. getElementById targets present? ===")
html_ids = set(re.findall(r'id="([^"]+)"', index))
# ids created dynamically in erp-pages templates / innerHTML strings
dyn_ids = set(re.findall(r'id=\\?"([^"\\]+)\\?"', pages)) | set(re.findall(r'id="([^"]+)"', pages))
# ids set via tbl("...") helper
dyn_ids |= set(re.findall(r'tbl\("([^"]+)"\)', pages))
all_ids = html_ids | dyn_ids
missing = []
for m in sorted(set(re.findall(r'getElementById\("([^"]+)"\)', alljs))):
    if m not in all_ids:
        missing.append(m)
print("getElementById ids:", len(set(re.findall(r'getElementById\("([^"]+)"\)', alljs))), "missing:", missing or "NONE")

print("\n=== 2. Nav sections vs pages vs loaders ===")
nav_sections = re.findall(r'data-section="([^"]+)"', index)
page_sections = re.findall(r'id="page-([^"]+)"', index)
loader_keys = set(re.findall(r'(\w+):\s*(?:async|load)', pages)) | set(re.findall(r'^\s+(\w+):', pages, re.M))
print("nav:", nav_sections)
print("pages without nav:", [s for s in page_sections if s not in nav_sections])
print("nav without page:", [s for s in nav_sections if s not in page_sections])
for sec in nav_sections:
    iname = f'nav-{sec}'
    print(f"  {sec}: page={'Y' if sec in page_sections else 'MISSING'} navbtn={'Y' if iname in html_ids else 'MISSING'}")

print("\n=== 3. Frontend API paths vs backend OpenAPI ===")
paths = sorted(set(re.findall(r'`(/api/[^`$]+)', alljs) + re.findall(r'"(/api/[^"]+)"', alljs)))
for p in paths:
    print("  ", p.split("?")[0])

print("\n=== 4. Inline handlers / dead buttons scan ===")
for pat in [r'onclick="[^"]*alert', r'TODO', r'FIXME', r'console\.log']:
    hits = re.findall(pat, alljs + index)
    print(f"  {pat}: {len(hits)}")

print("\n=== 5. External resource refs (should be local only) ===")
for m in sorted(set(re.findall(r'https?://[^"\') ]+', index + appjs + pages))):
    print("  ", m[:110])

print("\n=== 6. Chart canvases referenced vs defined ===")
canvases_html = set(re.findall(r'<canvas id="([^"]+)"', index))
canvases_js = set(re.findall(r'<canvas id=\\?"([^"\\]+)', pages)) | set(re.findall(r'<canvas id="([^"]+)"', pages))
chart_calls = set(re.findall(r'Chart\(.*?\"(ch\w+|aChart\w+|salesChart\w+|finChart)\"', alljs, re.S))
# simpler: lineChart/barChart/doughnutChart id args
chart_ids = set(re.findall(r'(?:lineChart|barChart|doughnutChart)\("[^"]+","([^"]+)"', alljs))
print("  chart ids used:", sorted(chart_ids))
print("  defined in index:", sorted(canvases_html))
print("  defined dynamically:", sorted(canvases_js))
print("  used but not defined anywhere:", sorted(chart_ids - canvases_html - canvases_js) or "NONE")
