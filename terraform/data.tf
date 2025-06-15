data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "public" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

data "aws_caller_identity" "current" {}


data "aws_secretsmanager_secret" "backend" {
  name = "backend"
}

data "aws_iam_policy_document" "allow_pass_scheduler_role" {
  statement {
    sid     = "AllowPassRoleToScheduler"
    effect  = "Allow"
    actions = ["iam:PassRole"]

    resources = [
      aws_iam_role.scheduler_role.arn
    ]

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["scheduler.amazonaws.com"]
    }
  }
}