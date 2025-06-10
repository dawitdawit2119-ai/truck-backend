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
        Resource = aws_iam_role.lambda_exec.arn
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
          "route53:ListHostedZonesByName",
          "route53:ChangeResourceRecordSets",
          "route53:ListResourceRecordSets"
        ]
        Resource = data.aws_route53_zone.wetruck.arn
      },
      {
        Sid    = "ELBManagement"
        Effect = "Allow"
        Action = [
          "elasticloadbalancing:CreateListener",
          "elasticloadbalancing:ModifyListener",
          "elasticloadbalancing:DeleteListener",
          "elasticloadbalancing:CreateLoadBalancer",
          "elasticloadbalancing:ModifyLoadBalancerAttributes",
          "elasticloadbalancing:DeleteLoadBalancer",
          "elasticloadbalancing:SetRulePriorities",
          "elasticloadbalancing:CreateRule",
          "elasticloadbalancing:DeleteRule"
        ]
        Resource = aws_lb.api_lb.arn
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
        Sid      = "AllowReadSQSQueue"
        Effect   = "Allow"
        Action   = ["sqs:GetQueueAttributes"]
        Resource = "*"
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

      # Allow listing attached policies on the Lambda exec role
      {
        Sid      = "AllowIAMListAttachedRolePolicies"
        Effect   = "Allow"
        Action   = ["iam:ListAttachedRolePolicies"]
        Resource = aws_iam_role.lambda_exec.arn
      },

      # Allow listing tags on the SQS queue
      {
        Sid      = "AllowSQSListQueueTags"
        Effect   = "Allow"
        Action   = ["sqs:ListQueueTags"]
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

      # Allow listing inline policies on the OIDC role
      {
        Sid      = "AllowIAMListAttachedRolePoliciesOnOIDC"
        Effect   = "Allow"
        Action   = ["iam:ListAttachedRolePolicies"]
        Resource = aws_iam_role.github_actions_oidc.arn
      },

      # Allow reading your SQS→Lambda mapping
      {
        Sid      = "AllowLambdaGetEventSourceMapping"
        Effect   = "Allow"
        Action   = ["lambda:GetEventSourceMapping", "lambda:ListTags", "lambda:GetPolicy", "lambda:UpdateFunctionCode"]
        Resource = "*"
      },

      {
        Sid      = "AllowIAMPutRolePolicy"
        Effect   = "Allow"
        Action   = ["iam:PutRolePolicy"]
        Resource = aws_iam_role.github_actions_oidc.arn
      },
      {
        Sid     = "BucketManagement"
        Effect  = "Allow"
        Action  = [
          "s3:CreateBucket",
          "s3:DeleteBucket",
          "s3:ListAllMyBuckets",
          "s3:GetBucketLocation",
          "s3:ListBucket",
          "s3:ListBucketVersions",
          "s3:ListBucketMultipartUploads",
          "s3:GetBucketVersioning",
          "s3:PutBucketVersioning",
          "s3:GetBucketAcl",
          "s3:PutBucketAcl",
          "s3:GetBucketPolicy",
          "s3:PutBucketPolicy",
          "s3:GetBucketTagging",
          "s3:PutBucketTagging",
          "s3:GetBucketCORS",
          "s3:GetBucketWebsite",
          "s3:GetBucketRequestPayment"
        ]
        Resource = aws_s3_bucket.docs_bucket.arn
      }
    ]
  })
}
