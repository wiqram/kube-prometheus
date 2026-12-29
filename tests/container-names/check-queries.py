#!/usr/bin/env python3
"""Fails when a query reads one of the re-named container metrics without saying which level it wants.

A pod has a pod-level series AND one per container (manifests/containerNames-prometheusRule.yaml), so an
unfiltered sum counts double. Every selector needs a matcher on container, image or id.
max/min by pod is safe, so selectors directly inside max(...)/min(...) aggregations are accepted.

  check-queries.py           manifests/ in this repo
  check-queries.py --live    every ConfigMap and PrometheusRule on the cluster (other repos' dashboards too)
"""
import json, pathlib, re, subprocess, sys
root = pathlib.Path(__file__).resolve().parents[2] / "manifests"
names = re.findall(r"- record: (\S+)", (root / "containerNames-prometheusRule.yaml").read_text())
# not part of a longer name, a recording-rule name (a:b) or prose without a selector/range/bracket after it
METRIC = re.compile(r"(?<![\w:])(" + "|".join(names) + r")(?![\w:])\s*(\{[^{}]*(?:\{\{[^{}]*\}\}[^{}]*)*\}|(?=\s*[\[)]))")
LEVEL = re.compile(r"[{,\s](container|image|id)\s*(=~|!=|!~|=)")
SAFE = re.compile(r"\b(max|min)\s*(by|without)?\s*(\([^()]*\))?\s*\(\s*(\w+_over_time\s*\(\s*)?$")

# Upstream's CPUThrottlingHigh denominator: grouped by container and matched on it, so levels never mix.
ALLOW = 'container_cpu_cfs_periods_total{job="kubelet", metrics_path="/metrics/cadvisor", }'

def bad(text):
    text = "\n".join(l for l in text.split("\n") if not l.lstrip().startswith("#"))
    for m in METRIC.finditer(text):
        if m[0] == ALLOW: continue
        if not LEVEL.search(m[2] or "") and not SAFE.search(text[max(0, m.start() - 120):m.start()]):
            yield text[max(0, m.start() - 40):m.end()].replace("\n", " ").strip()

def sources():
    if "--live" in sys.argv:
        items = json.loads(subprocess.check_output(["kubectl", "get", "configmaps,prometheusrules", "-A", "-o", "json"]))["items"]
        for i in items:
            where = f"{i['metadata']['namespace']}/{i['kind']}/{i['metadata']['name']}"
            for v in (i.get("data") or {}).values(): yield where, v
            for g in (i.get("spec") or {}).get("groups", []):
                for r in g["rules"]: yield where, str(r["expr"])
    elif sys.argv[1:]:
        yield "argument", sys.argv[1]
    else:
        for f in sorted(root.glob("*.yaml")): yield f.name, f.read_text()

found = sorted({(w, b) for w, t in sources() for b in bad(t)})
for w, b in found: print(f"UNFILTERED {w}: {b}")
print(f"{len(found)} unfiltered container queries, {len(names)} metrics checked")
sys.exit(1 if found else 0)
