# AWS Fundamentals & Cost-Safety Notes

JobPilot AI aims for a **₹0 development and deployment budget** using Supabase, Render Free Tier, Vercel Hobby, and local Kind/Minikube Kubernetes.

## Why Paid AWS Services Are Deliberately Avoided
- **Amazon EKS:** Charges per hour for the control plane plus worker EC2 nodes (not covered by free tier).
- **NAT Gateways & Application Load Balancers:** Hourly + data processing charges apply immediately.
- **Managed RDS / ElastiCache:** Billed once free-tier hours or instance limits are exceeded.

## Safe AWS Exploration Checklist
1. Always verify current AWS Free Tier terms and quotas at `aws.amazon.com/free` before running `terraform apply`.
2. Set AWS Billing Alarms (`$1` threshold) before creating any cloud resources.
3. Follow least-privilege IAM policies (see `infrastructure/terraform/main.tf` — scoped S3 object access only, public access fully blocked, AES-256 encryption enabled).
4. Run `terraform destroy` immediately after testing any free-tier sandbox resource.