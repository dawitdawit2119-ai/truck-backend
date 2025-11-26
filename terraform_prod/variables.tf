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

variable "github_oidc_subjects" {
  description = "List of GitHub OIDC token subjects allowed to assume the infrastructure role"
  type        = list(string)
  default     = []
}

variable "lambda_image_uri" {
  description = "Full ECR image URI (including tag or digest) for both Lambdas"
  type        = string
}

variable "telebirr_cidrs" {
  description = "List of Telebirr source IP CIDRs to allow for callbacks"
  type        = list(string)
  default     = ["196.188.120.3/32", "98.116.237.142/32"]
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
  default     = "telebirr.wetruck.ai"
}

variable "enable_cloudfront" {
  description = "Provision CloudFront distribution in front of the ALB"
  type        = bool
  default     = false
}

variable "enable_lambda_vpc" {
  description = "Attach Lambda functions to private subnets inside the VPC"
  type        = bool
  default     = true
}

variable "enable_vpc_nat" {
  description = "Enable VPC private subnets + NAT Gateway for Lambda static egress IP"
  type        = bool
  default     = true
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for private subnets used by Lambda (must be within the VPC CIDR and not overlap existing subnets)"
  type        = list(string)
  default     = ["172.31.128.0/20", "172.31.144.0/20"]
}

variable "database_security_group_id" {
  description = "Security group ID of the database that should accept Lambda traffic"
  type        = string
  default     = ""
}

variable "database_port" {
  description = "Database listener port Lambda should reach"
  type        = number
  default     = 5432
}

variable "route53_assume_role_arn" {
  description = "ARN of the IAM role in the main account with Route53 permissions"
  type        = string
}

variable "route53_external_id" {
  description = "External ID of the assumed role in main account with Route53 permissions"
  type        = string
}

variable "enable_shipment_gps_tracker_schedule" {
  description = "Toggle the shipment_gps_tracker EventBridge schedule"
  type        = bool
  default     = true
}