# terraform.tfvars

# AWS region where resources will be created
aws_region = "af-south-1"

# Deployment environment (used to namespace resources)
env = "prod"

# GitHub repository details for OIDC trust policy
github_owner      = "wetruck-ai"
github_repository = "truck-backend"
github_branch     = "production"

route53_assume_role_arn = "arn:aws:iam::047719638913:role/Assume_ManagedRoute53"
route53_external_id     = "route53-cross-123"
