# terraform.tfvars

# AWS region where resources will be created
aws_region = "us-east-1"

# Deployment environment (used to namespace resources)
env = "dev"

# GitHub repository details for OIDC trust policy
github_owner      = "wetruck-ai"
github_repository = "truck-backend"
github_branch     = "development"

route53_assume_role_arn = "arn:aws:iam::047719638913:role/Assume_ManagedRoute53"
route53_external_id     = "route53-cross-123"
