output "api_ecr_repository_url" {
  description = "Full URI of the ECR repository"
  value       = aws_ecr_repository.backend.repository_url
}

output "github_actions_role_arn" {
  description = "ARN of the IAM Role which GitHub Actions will assume via OIDC"
  value       = aws_iam_role.github_actions_oidc.arn
}

output "alb_dns" {
  description = "DNS name of the Application Load Balancer"
  value       = aws_lb.api_lb.dns_name
}

output "sqs_queue_url" {
  description = "URL of the SQS job queue"
  value       = aws_sqs_queue.job_queue.id
}

output "cloudfront_enabled" {
  description = "Indicates whether the CloudFront distribution is provisioned"
  value       = var.enable_cloudfront
}
