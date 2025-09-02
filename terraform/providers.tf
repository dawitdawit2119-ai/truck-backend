terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.60"
    }
  }
}

provider "aws" {
  alias  = "main"
  region = var.aws_region

  assume_role {
    role_arn    = var.route53_assume_role_arn
    external_id = var.route53_external_id # Add external_id for cross-account assume
  }
}
