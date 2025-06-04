variable "aws_region" {
    description = "AWS region to deploy"
    type        = string
    default     = "us-east-1"
}

variable "env" {
  description = "Deployment environment (dev or prod)"
  type        = string
}

variable "root_domain" {
  description = "Root domain for API"
  type        = string
}

variable "package_file" {
  description = "Path to the zipped Lambda deployment package"
  type        = string
}

variable "hosted_zone_id" {
  description = "Route53 hosted zone ID for the API domain"
  type        = string
}

variable "main_account_role_arn" {
  description = "Role ARN in the main account for managing DNS"
  type        = string
}