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
