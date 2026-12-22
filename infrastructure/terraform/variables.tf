---

#### 9. Create Terraform Blueprint under `S:\study\2026\AIML Projects\jobpilot-ai\infrastructure\terraform\`:

##### File: `variables.tf`
```hcl
variable "aws_region" {
  description = "AWS region for free-tier exploration"
  type        = string
  default     = "ap-south-1"
}

variable "bucket_name" {
  description = "Globally unique private S3 bucket name for optional resume backup"
  type        = string
  default     = "jobpilot-ai-private-artifacts-demo"
}