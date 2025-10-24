# terraform.tfvars

# AWS region where resources will be created
aws_region = "af-south-1"

# Deployment environment (used to namespace resources)
env = "prod"

# GitHub repository details for OIDC trust policy
github_owner      = "wetruck-ai"
github_repository = "truck-backend"
github_branch     = "production"
github_oidc_subjects = [
  "repo:wetruck-ai/truck-backend:ref:refs/heads/development",
  "repo:wetruck-ai/truck-backend:ref:refs/heads/production"
]

enable_cloudfront = true

# Populate once Telebirr integration details are available
# telebirr_ec2_security_group_id = ""
# telebirr_private_ip            = ""

# Database access from Lambda (optional)
database_security_group_id = "sg-0a52329c18e10f8fc"
# database_port              = 5432

route53_assume_role_arn = "arn:aws:iam::047719638913:role/Assume_ManagedRoute53"
route53_external_id     = "route53-cross-123"
