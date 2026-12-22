terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# Private S3 bucket blueprint (encrypted, versioning enabled, public access blocked)
resource "aws_s3_bucket" "private_artifacts" {
  bucket = var.bucket_name
}

resource "aws_s3_bucket_versioning" "private_artifacts" {
  bucket = aws_s3_bucket.private_artifacts.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "private_artifacts" {
  bucket = aws_s3_bucket.private_artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "private_artifacts" {
  bucket                  = aws_s3_bucket.private_artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

data "aws_iam_policy_document" "backend_s3_least_privilege" {
  statement {
    sid    = "AllowScopedBucketAccess"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
    ]
    resources = [
      "${aws_s3_bucket.private_artifacts.arn}/*",
    ]
  }
}