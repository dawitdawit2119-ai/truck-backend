# terraform.tfvars

# AWS region where resources will be created
aws_region = "us-east-1"

# Deployment environment (used to namespace resources)
env = "dev"

# GitHub repository details for OIDC trust policy
github_owner                   = "wetruck-ai"
github_repository              = "truck-backend"
github_branch                  = "development"
telebirr_ec2_security_group_id = "sg-042601913e10ee428"
telebirr_private_ip            = "172.31.25.56"
enable_cloudfront              = true

enable_shipment_gps_tracker_schedule = false

route53_assume_role_arn = "arn:aws:iam::047719638913:role/Assume_ManagedRoute53"
route53_external_id     = "route53-cross-123"
