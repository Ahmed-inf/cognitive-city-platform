#!/usr/bin/env bash
# Database outage drill on the Helm release: deletes the Postgres pod ROUNDS times and reports how
# long the console was down and whether the worker, agents and API recovered by themselves.
#   tools/evidence/k8s_outage.sh [namespace] [rounds] | tee docs/evidence/kubernetes/outage.txt
# Needs kubectl on the cluster and the console on localhost:8080 (the chart's LoadBalancer).
set -euo pipefail
NS=${1:-cognicity}
ROUNDS=${2:-3}
k() { kubectl -n "$NS" "$@"; }
pods() { k get pods --no-headers | awk '{printf "  %-36s %-10s restarts=%s\n", $1, $3, $4}'; }

echo "Database outage drill, namespace $NS, $(date -u +'%Y-%m-%d %H:%M:%S') UTC"
echo "Cluster: $(kubectl config current-context), $(k get nodes --no-headers 2>/dev/null | wc -l) node(s)"
echo; echo "Before:"; pods

for round in $(seq 1 "$ROUNDS"); do
  echo; echo "Round $round"
  old=$(k get pod cognicity-postgres-0 -o jsonpath='{.metadata.uid}')
  t0=$(date +%s)
  k delete pod cognicity-postgres-0 --wait=false >/dev/null
  echo "  t=0s   Postgres pod deleted"
  db_back=""; api_back=""; last_api=""
  while :; do
    t=$(($(date +%s) - t0))
    # the StatefulSet recreates the pod under the same name: the new one has a new uid
    db=$(k get pod cognicity-postgres-0 -o jsonpath='{.metadata.uid} {.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || true)
    api=$(curl -s -m 2 -o /dev/null -w "%{http_code}" localhost:8080/readyz || true)
    if [ -z "$db_back" ] && [ "${db%% *}" != "$old" ] && [ "${db##* }" = "True" ]; then
      db_back=$t; echo "  t=${t}s   new Postgres pod ready"
    fi
    if [ "$api" != "$last_api" ]; then echo "  t=${t}s   console /readyz: ${api/000/no answer}"; last_api=$api; fi
    [ -n "$db_back" ] && [ "$api" = "200" ] && [ -z "$api_back" ] && api_back=$t
    # watch for 45 s after recovery: the runner's pool waits up to 30 s for a connection
    [ -n "$api_back" ] && [ "$t" -ge $((api_back + 45)) ] && break
    [ "$t" -ge 300 ] && { echo "  gave up after 300 s"; break; }
    sleep 2
  done
  since=$(($(date +%s) - t0 + 5))
  echo "  Errors logged by each pod since the deletion; the last one, in seconds after the deletion:"
  for p in $(k get pods -l 'app.kubernetes.io/component in (agents,worker,api)' -o name); do
    errs=$(k logs "$p" --since="${since}s" 2>/dev/null | grep -E '^[0-9-]+ [0-9:,]+ (ERROR|WARNING) ' || true)
    n=$(printf '%s' "$errs" | grep -c . || true)
    last="-"
    if [ "$n" -gt 0 ]; then
      ts=$(printf '%s\n' "$errs" | tail -1 | cut -c1-19)
      last="t=$(($(date -u -d "$ts" +%s) - t0))s"
    fi
    printf "    %-36s %3s  last %s\n" "${p#pod/}" "$n" "$last"
  done
done

echo; echo "After:"; pods
