# JobPilot AI — Local Kubernetes Deployment (Kind / Minikube)

Designed for **₹0 local Kubernetes testing** using Kind or Minikube. Do not deploy paid AWS EKS clusters (`$0.10/hr` control plane) or billable cloud load balancers.

## Quick Start (Kind)

1. Build local images:

```bash
docker build -t jobpilot-backend:local -f infrastructure/docker/backend.Dockerfile backend
docker build -t jobpilot-frontend:local -f infrastructure/docker/frontend.Dockerfile frontend
```

2. Create cluster & load images:

```bash
kind create cluster --name jobpilot
kind load docker-image jobpilot-backend:local --name jobpilot
kind load docker-image jobpilot-frontend:local --name jobpilot
```

3. Create local `secret.yaml` from `secret.example.yaml` (never commit `secret.yaml`), then apply manifests:

```bash
kubectl apply -f infrastructure/kubernetes/namespace.yaml
kubectl apply -f infrastructure/kubernetes/configmap.yaml
kubectl apply -f infrastructure/kubernetes/secret.yaml
kubectl apply -f infrastructure/kubernetes/redis-deployment.yaml
kubectl apply -f infrastructure/kubernetes/backend-deployment.yaml
kubectl apply -f infrastructure/kubernetes/worker-deployment.yaml
kubectl apply -f infrastructure/kubernetes/frontend-deployment.yaml
```

4. Port-forward services locally:

```bash
kubectl -n jobpilot-ai port-forward svc/jobpilot-backend 8000:8000
kubectl -n jobpilot-ai port-forward svc/jobpilot-frontend 3000:3000
```