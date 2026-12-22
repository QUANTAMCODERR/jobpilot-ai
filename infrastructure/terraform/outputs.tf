output "private_bucket_arn" {
  value = aws_s3_bucket.private_artifacts.arn
}

output "least_privilege_iam_policy_json" {
  value = data.aws_iam_policy_document.backend_s3_least_privilege.json
}