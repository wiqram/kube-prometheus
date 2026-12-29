#!/bin/bash
# Unit test (promtool, no cluster): names are restored, and CPUThrottlingHigh fires at 50% throttling but not at 10%.
set -euo pipefail
cd "$(dirname "$0")"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; chmod 755 "$T"
python3 - "$T" <<'PY'
import sys,yaml
M='../../manifests/'
for n in ('containerNames','kubernetesControlPlane'):
    yaml.safe_dump(yaml.safe_load(open(f'{M}{n}-prometheusRule.yaml'))['spec'],open(f'{sys.argv[1]}/{n}.yaml','w'))
PY
cp test.yaml "$T/"; chmod 644 "$T"/*
docker run --rm --network none --memory 512m -v "$T:/t:ro" -w /t --entrypoint promtool quay.io/prometheus/prometheus:v3.14.0 test rules test.yaml
# The query check must reject an unfiltered sum and accept filtered ones, max by pod and recording-rule names.
c() { python3 check-queries.py "$1" >/dev/null; }
M=container_memory_working_set_bytes
for q in "sum($M{namespace=\"x\"})" "sum(rate(container_cpu_usage_seconds_total[5m]))" 'sum('$M'{namespace=\"x\"})'; do
  if c "$q"; then echo "FAIL accepted: $q"; exit 1; fi; done
for q in "sum($M{container!=\"\"})" "sum($M{namespace=\"x\",container=\"\"})" "max by (pod) (max_over_time($M{namespace=\"x\"}[5m]))" "sum(node_namespace_pod_container:$M{namespace=\"x\"})"; do
  c "$q" || { echo "FAIL rejected: $q"; exit 1; }; done
python3 check-queries.py
echo "PASS query check"
