# 011. Containers from the first day; Docker Compose for one site, Helm for Kubernetes

**Status:** accepted (day 1); Helm chart on day 5 (`deploy/helm/cognicity/`), deployed and tested on Docker Desktop Kubernetes (`docs/evidence/kubernetes/`)

## Context
The same software must run on a laptop for the demo, on an on-premises server in a city data centre, and in a cloud region, without a rewrite each time.

## Decision
- The centre is four images built from one repository: API (with the built console), MQTT worker, agent runner, database migrations. Mosquitto and Postgres are standard images.
- `docker compose up -d --build` runs a whole site. A Helm chart runs the same images on Kubernetes, with one values file per environment (local, on-premises, GKE).
- The edge node is one Python package installed on the edge box (native, for NPU access). In production it can be packaged the way Intel's Open Edge Platform ships edge apps (containers with device access, managed by Helm).
- Graceful shutdown: 90 s stop grace; the runner drains, releases its job leases and exits; an interrupted decision resumes from its checkpoint.

## Deployment targets
| Target | Centre | Edge |
|---|---|---|
| Demo laptop | Docker Desktop (WSL2) | Windows host, NPU |
| City data centre (sovereign) | Kubernetes on Xeon servers; local model server (010) | Core Ultra boxes per intersection |
| Cloud (pilot) | GKE + Cloud SQL for Postgres, Pub/Sub or a managed MQTT broker | Same edge boxes |

## Evidence
`deploy/helm/cognicity/`, `deploy/docker/`, `docker-compose.yml`; liveness in `centre/cognicity/health.py`; `docs/evidence/kubernetes/`.
