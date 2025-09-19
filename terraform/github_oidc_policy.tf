resource "aws_iam_role_policy" "github_actions_infra_policy" {
  name = "GitHubActionsInfraPolicy-${var.env}"
  role = aws_iam_role.github_actions_oidc.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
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
        Sid    = "AllowManageLambdaExecRole"
        Effect = "Allow"
        Action = [
          "iam:CreateRole",
          "iam:DeleteRole",
          "iam:PassRole",
          "iam:UpdateAssumeRolePolicy",
          "iam:AttachRolePolicy",
          "iam:DetachRolePolicy",
          "iam:PutRolePolicy",
          "iam:DeleteRolePolicy"
        ]
        Resource = "*"
      },
      {
        Sid    = "ACMManagement"
        Effect = "Allow"
        Action = [
          "acm:RequestCertificate",
          "acm:DescribeCertificate",
          "acm:ListCertificates",
          "acm:DeleteCertificate",
          "acm:AddTagsToCertificate",
          "acm:RemoveTagsFromCertificate"
        ]
        Resource = aws_acm_certificate.wetruck_ai.arn
      },
      {
        Sid    = "Route53Changes"
        Effect = "Allow"
        Action = [
          "route53:ListHostedZones",
          "route53:ListHostedZonesByName",
          "route53:GetHostedZone",
          "route53:CreateHostedZone",
          "route53:DeleteHostedZone",
          "route53:AssociateVPCWithHostedZone",
          "route53:DisassociateVPCFromHostedZone",
          "route53:ChangeResourceRecordSets",
          "route53:ListResourceRecordSets",
          "route53:ListTagsForResource",
          "route53:ChangeTagsForResource"
        ]
        Resource = "*"
      },
      {
        Sid    = "ELBManagementLB",
        Effect = "Allow",
        Action = [
          "elasticloadbalancing:CreateLoadBalancer",
          "elasticloadbalancing:ModifyLoadBalancerAttributes",
          "elasticloadbalancing:DeleteLoadBalancer",
          "elasticloadbalancing:SetSubnets"
        ],
        Resource = aws_lb.api_lb.arn
      },
      {
        Sid    = "ELBManagementRulesAndListeners",
        Effect = "Allow",
        Action = [
          "elasticloadbalancing:CreateListener",
          "elasticloadbalancing:ModifyListener",
          "elasticloadbalancing:DeleteListener",
          "elasticloadbalancing:CreateRule",
          "elasticloadbalancing:DeleteRule",
          "elasticloadbalancing:SetRulePriorities",
          "elasticloadbalancing:ModifyRule"
        ],
        Resource = "*"
      },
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
        Sid      = "AllowReadOIDCProvider"
        Effect   = "Allow"
        Action   = ["iam:GetOpenIDConnectProvider"]
        Resource = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/token.actions.githubusercontent.com"
      },
      {
        Sid      = "AllowDescribeSMSecret"
        Effect   = "Allow"
        Action   = ["secretsmanager:DescribeSecret"]
        Resource = data.aws_secretsmanager_secret.backend.arn
      },
      {
        Sid      = "AllowAssumeRoute53Role"
        Effect   = "Allow"
        Action   = ["sts:AssumeRole"]
        Resource = var.route53_assume_role_arn
      },
      # Allow reading tags on the ACM cert
      {
        Sid      = "AllowACMListTags"
        Effect   = "Allow"
        Action   = ["acm:ListTagsForCertificate"]
        Resource = aws_acm_certificate.wetruck_ai.arn
      },

      # Allow Terraform to describe VPCs
      {
        Sid      = "AllowEC2DescribeVPCs"
        Effect   = "Allow"
        Action   = ["ec2:DescribeVpcs"]
        Resource = "*"
      },

      {
        Sid    = "AllowEC2DescribeSecurityGroups"
        Effect = "Allow"
        Action = [
          "ec2:DescribeSecurityGroups",
          "ec2:DescribeSecurityGroupRules"
        ]
        Resource = "*"
      },

      {
        Sid    = "AllowCloudFrontManagement"
        Effect = "Allow"
        Action = [
          "cloudfront:CreateDistribution",
          "cloudfront:UpdateDistribution",
          "cloudfront:GetDistribution",
          "cloudfront:GetDistributionConfig",
          "cloudfront:DeleteDistribution",
          "cloudfront:TagResource",
          "cloudfront:UntagResource",
          "cloudfront:ListTagsForResource",
          "cloudfront:ListDistributions",
          "cloudfront:CreateFunction",
          "cloudfront:UpdateFunction",
          "cloudfront:GetFunction",
          "cloudfront:GetFunctionConfig",
          "cloudfront:PublishFunction",
          "cloudfront:DeleteFunction",
          "cloudfront:DescribeFunction",
          "cloudfront:ListFunctions",
          "cloudfront:TestFunction",
          "cloudfront:CreateInvalidation"
        ]
        Resource = "*"
      },

      # Allow reading tags on your ECR repo
      {
        Sid      = "AllowECRListTags"
        Effect   = "Allow"
        Action   = ["ecr:ListTagsForResource"]
        Resource = aws_ecr_repository.backend.arn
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

      # Allow listing tags on the SQS queue
      # Allow all on the SQS queue
      {
        Sid      = "AllowSQS"
        Effect   = "Allow"
        Action   = ["sqs:*"]
        Resource = "*"
      },

      # Allow reading the resource policy on your secret
      {
        Sid      = "AllowSecretsGetResourcePolicy"
        Effect   = "Allow"
        Action   = ["secretsmanager:GetResourcePolicy"]
        Resource = data.aws_secretsmanager_secret.backend.arn
      },
      # EC2: allow reading VPC attributes
      {
        Sid      = "AllowEC2DescribeVpcAttribute"
        Effect   = "Allow"
        Action   = ["ec2:DescribeVpcAttribute"]
        Resource = "*"
      },

      # IAM: allow listing inline policies on your OIDC role
      {
        Sid      = "AllowIAMListRolePoliciesOnOIDC"
        Effect   = "Allow"
        Action   = ["iam:ListRolePolicies"]
        Resource = aws_iam_role.github_actions_oidc.arn
      },

      # Lambda: allow reading function definitions
      {
        Sid    = "AllowLambdaGetFunction"
        Effect = "Allow"
        Action = ["lambda:GetFunction", "lambda:GetFunctionConfiguration", "lambda:ListVersionsByFunction"]
        Resource = [
          aws_lambda_function.rest_backend.arn,
          aws_lambda_function.job_handler.arn
        ]
      },
      # Allow describing ALB attributes
      {
        Sid      = "AllowELBDescribeLoadBalancerAttributes"
        Effect   = "Allow"
        Action   = ["elasticloadbalancing:DescribeLoadBalancerAttributes"]
        Resource = "*"
      },

      # Allow describing TG attributes
      {
        Sid      = "AllowELBDescribeTargetGroupAttributes"
        Effect   = "Allow"
        Action   = ["elasticloadbalancing:DescribeTargetGroupAttributes", "elasticloadbalancing:DescribeTags", "elasticloadbalancing:DescribeListenerAttributes", "elasticloadbalancing:DescribeTargetHealth"]
        Resource = "*"
      },

      # Allow listing inline policies
      {
        Sid      = "AllowIAMListAttachedRolePoliciesOnOIDC"
        Effect   = "Allow"
        Action   = ["iam:ListAttachedRolePolicies"]
        Resource = "*"
      },

      {
        Sid      = "AllowLambdaGetEventSourceMapping"
        Effect   = "Allow"
        Action   = ["lambda:GetEventSourceMapping", "lambda:ListTags", "lambda:GetPolicy", "lambda:UpdateFunctionCode"]
        Resource = "*"
      },
      {
        Sid    = "AllowSchedulerOperations",
        Effect = "Allow",
        Action = [
          "scheduler:CreateSchedule",
          "scheduler:DeleteSchedule",
          "scheduler:GetSchedule"
        ],
        Resource = "*"
      },

      {
        Sid      = "AllowUpdateLambda"
        Effect   = "Allow"
        Action   = ["lambda:*"]
        Resource = [aws_lambda_function.rest_backend.arn, aws_lambda_function.job_handler.arn, aws_lambda_event_source_mapping.job_queue_to_lambda.arn]
      },

      {
        Sid      = "AllowIAMPutRolePolicy"
        Effect   = "Allow"
        Action   = ["iam:PutRolePolicy"]
        Resource = aws_iam_role.github_actions_oidc.arn
      },

      {
        Sid    = "AllowUpdateWafv2"
        Effect = "Allow"
        Action = [
          "wafv2:GetWebACL",
          "wafv2:UpdateWebACL",
          "wafv2:DeleteWebACL",
          "wafv2:AssociateWebACL",
          "wafv2:DisassociateWebACL",
          "wafv2:ListTagsForResource"
        ]
        Resource = aws_wafv2_web_acl.api.arn
      },

      {
        Sid    = "AllowCreateDynamoDBTable"
        Effect = "Allow"
        Action = [
          "dynamodb:CreateTable",
          "dynamodb:ListTables",
          "dynamodb:DescribeContinuousBackups",
          "dynamodb:DescribeTimeToLive",
          "dynamodb:*"
        ]
        Resource = "*"
      },
      {
        Sid    = "AllowManageRefreshTokenTable"
        Effect = "Allow"
        Action = [
          "dynamodb:DescribeTable",
          "dynamodb:UpdateTable",
          "dynamodb:DeleteTable",
          "dynamodb:PutItem",
          "dynamodb:GetItem",
          "dynamodb:DeleteItem",
          "dynamodb:UpdateItem",
          "dynamodb:Query"
        ]
        Resource = [
          aws_dynamodb_table.refresh_tokens.arn,
          "${aws_dynamodb_table.refresh_tokens.arn}/*",
          aws_dynamodb_table.account_blocks.arn,
          "${aws_dynamodb_table.account_blocks.arn}/*"
        ]
      },

      {
        Sid      = "AllowCreateWafv2"
        Effect   = "Allow"
        Action   = ["wafv2:CreateWebACL", "wafv2:GetWebACLForResource"]
        Resource = "*"
      },

      {
        Sid    = "AllowEC2AndWAFDescribe",
        Effect = "Allow",
        Action = [
          # EC2 networking & inventory describes
          "ec2:DescribeAvailabilityZones",
          "ec2:DescribeRouteTables",
          "ec2:DescribeInternetGateways",
          "ec2:DescribeNatGateways",
          "ec2:DescribeNetworkInterfaces",
          "ec2:DescribeAddresses",
          "ec2:DescribeAddressesAttribute",
          "ec2:DescribeVpcEndpoints",
          "ec2:DescribeVpcEndpointServices",

          # WAFv2 read/list helpers
          "wafv2:GetIPSet",
          "wafv2:ListIPSets",
          "wafv2:ListWebACLs",
          "wafv2:ListTagsForResource"
        ],
        Resource = "*"
      }
    ]
  })
}
