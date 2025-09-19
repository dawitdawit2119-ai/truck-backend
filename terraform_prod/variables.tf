variable "aws_region" {
  description = "AWS region to deploy"
  type        = string
  default     = "af-south-1"
}

variable "env" {
  description = "Deployment environment (dev or prod)"
  type        = string
}

variable "github_owner" {
  description = "GitHub organization or user owning the repository"
  type        = string
}

variable "github_repository" {
  description = "Name of the GitHub repository"
  type        = string
}

variable "github_branch" {
  description = "Branch in GitHub whose workflows may assume the role (e.g. main)"
  type        = string
}

variable "lambda_image_uri" {
  description = "Full ECR image URI (including tag or digest) for both Lambdas"
  type        = string
}

variable "route53_assume_role_arn" {
  description = "ARN of the IAM role in the main account with Route53 permissions"
  type        = string
}

variable "route53_external_id" {
  description = "External ID of the assumed role in main account with Route53 permissions"
  type        = string
}

variable "telebirr_ec2_security_group_id" {
  description = "Security group ID for the Telebirr integration EC2 instance"
  type        = string
  default     = ""
}

variable "telebirr_ec2_port" {
  description = "Port exposed by the Telebirr integration EC2 instance"
  type        = number
  default     = 443
}

variable "telebirr_private_ip" {
  description = "Private IP for the Telebirr integration EC2 host"
  type        = string
  default     = ""
}

variable "telebirr_private_hostname" {
  description = "Hostname to point at the Telebirr integration private IP"
  type        = string
  default     = "dev-telebirr.wetruck.ai"
}

variable "enable_cloudfront" {
  description = "Provision CloudFront distribution in front of the ALB"
  type        = bool
  default     = false
}
