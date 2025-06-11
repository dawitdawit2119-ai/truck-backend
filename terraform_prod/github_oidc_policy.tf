resource "aws_iam_role_policy" "github_actions_infra_policy" {
  name = "GitHubActionsInfraPolicy-${var.env}"
  role = aws_iam_role.github_actions_oidc.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "ELBDescribe"
        Effect = "Allow"
        Action = [
          "elasticloadbalancing:DescribeLoadBalancers",
          "elasticloadbalancing:DescribeListeners",
          "elasticloadbalancing:DescribeRules",
          "elasticloadbalancing:DescribeTargetGroups",
          "ec2:DescribeSecurityGroups",
          "ec2:DescribeSubnets",
          "ec2:DescribeVpcs"
        ]
        Resource = "*"
      },
      {
        Sid    = "AllowReadLambdaExecRole"
        Effect = "Allow"
        Action = [
          "iam:GetRole",
          "iam:ListRolePolicies",
          "iam:GetRolePolicy"
        ]
        Resource = "*"
      },
      {
        Sid      = "AllowDescribeSMSecret"
        Effect   = "Allow"
        Action   = ["secretsmanager:DescribeSecret"]
        Resource = data.aws_secretsmanager_secret.backend.arn
      },
      {
        Sid      = "AllowECRListTags"
        Effect   = "Allow"
        Action   = ["ecr:ListTagsForResource"]
        Resource = aws_ecr_repository.backend.arn
      },
      {
        Sid      = "AllowReadOIDCProvider"
        Effect   = "Allow"
        Action   = ["iam:GetOpenIDConnectProvider"]
        Resource = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/token.actions.githubusercontent.com"
      },
      # Allow Terraform to read the OIDC role itself
      {
        Sid      = "AllowIAMGetOIDCRole"
        Effect   = "Allow"
        Action   = ["iam:GetRole"]
        Resource = aws_iam_role.github_actions_oidc.arn
      },

      # Allow Terraform to read your Lambda exec role
      {
        Sid      = "AllowIAMGetLambdaExecRole"
        Effect   = "Allow"
        Action   = ["iam:GetRole"]
        Resource = aws_iam_role.lambda_exec.arn
      },
      {
        Sid      = "AllowReadSQSQueue"
        Effect   = "Allow"
        Action   = ["sqs:GetQueueAttributes"]
        Resource = "*"
      },
      {
        Sid    = "BucketManagement"
        Effect = "Allow"
        Action = [
          "s3:*"
        ]
        Resource = aws_s3_bucket.docs_bucket.arn
      }
    ]
  })
}