# terraform.tfvars

# AWS region where resources will be created
aws_region       = "us-east-1"

# Deployment environment (used to namespace resources)
env              = "dev"

# GitHub repository details for OIDC trust policy
github_owner     = "jz2575"
github_repository = "truck-backend"
github_branch    = "main"
