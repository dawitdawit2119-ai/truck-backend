resource "aws_lb" "api_lb" {
  name               = "api-lb-${var.env}"
  internal           = false
  load_balancer_type = "application"
  subnets            = slice(data.aws_subnets.public.ids, 0, 2)
  security_groups    = [aws_security_group.lb_sg.id]
}


resource "aws_security_group" "lb_sg" {
  # Allows inbound HTTP traffic from anywhere and all outbound traffic
  name        = "lb-sg-${var.env}"
  description = "ALB security group"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_lb_target_group" "lambda_tg" {
  name                               = "tg-lambda-${var.env}"
  target_type                        = "lambda"
  lambda_multi_value_headers_enabled = true
}


resource "aws_ecr_repository" "backend" {
  name = "backend-${var.env}"

  # (Optional) Prevent image tags from being overwritten
  image_tag_mutability = "IMMUTABLE"

  # (Optional) Enable automatic vulnerability scanning on push
  image_scanning_configuration {
    scan_on_push = true
  }

  # (Optional) Enable server-side encryption with AES-256
  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = {
    Environment = var.env
    Project     = "api-backend"
  }
}

resource "aws_iam_openid_connect_provider" "github" {
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1"]
}

resource "aws_iam_role" "github_actions_oidc" {
  name = "github-actions-ecr-role-${var.env}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Federated = aws_iam_openid_connect_provider.github.arn
        }
        Action = "sts:AssumeRoleWithWebIdentity"
        Condition = {
          StringLike = {
            # Only workflows from the specified repo/branch can assume this role:
            "token.actions.githubusercontent.com:sub" = "repo:${var.github_owner}/${var.github_repository}:ref:refs/heads/${var.github_branch}"
          }
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          }
        }
      },

      {
        "Effect" : "Allow",
        "Principal" : {
          "AWS" : "arn:aws:iam::${data.aws_caller_identity.current.account_id}:user/jianghao"
        },
        "Action" : "sts:AssumeRole"
      }
    ]
  })
}

resource "aws_iam_role_policy" "github_actions_policy" {
  name = "GitHubActionsPolicy-${var.env}"
  role = aws_iam_role.github_actions_oidc.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowGetAuthorizationToken"
        Effect = "Allow"
        Action = [
          "ecr:GetAuthorizationToken"
        ]
        Resource = "*"
      },
      {
        Sid    = "AllowECRImagePullandUploads"
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage",
          "ecr:DescribeImages",
          "ecr:BatchGetImage",
          "ecr:GetDownloadUrlForLayer",
          "ecr:DescribeRepositories"
        ]
        Resource = "arn:aws:ecr:${var.aws_region}:${data.aws_caller_identity.current.account_id}:repository/${aws_ecr_repository.backend.name}"
      },
      {
        Sid    = "AllowCloudFrontLookups"
        Effect = "Allow"
        Action = [
          "cloudfront:ListCachePolicies",
          "cloudfront:ListOriginRequestPolicies",
          "cloudfront:GetOriginRequestPolicy",
          "cloudfront:GetCachePolicy"
        ]
        Resource = "*"
      },
      {
        Sid    = "AllowListStateBucket"
        Effect = "Allow"
        Action = [
          "s3:ListBucket"
        ]
        Resource = "arn:aws:s3:::wetruck-dev-terraform" # your state bucket name
      },
      {
        Sid    = "AllowReadWriteStateObjects"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject"
        ]
        Resource = "arn:aws:s3:::wetruck-dev-terraform/backend/*" # your state key prefix
      }
    ]
  })
}

resource "aws_iam_role" "lambda_exec" {
  name = "lambda-exec-role-${var.env}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Principal = { Service = "lambda.amazonaws.com" }
        Action    = "sts:AssumeRole"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_logs" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "lambda_ecr_pull" {
  name = "LambdaECRPull-${var.env}"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowECRPull"
        Effect = "Allow"
        Action = [
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchGetImage",
          "ecr:BatchCheckLayerAvailability"
        ]
        Resource = "arn:aws:ecr:${var.aws_region}:${data.aws_caller_identity.current.account_id}:repository/${aws_ecr_repository.backend.name}"
      }
    ]
  })
}

# Allow Lambda ENI management when attached to a VPC
resource "aws_iam_role_policy_attachment" "lambda_vpc_access" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_sqs_queue" "job_queue" {
  name                        = "job-queue-${var.env}"
  fifo_queue                  = false
  content_based_deduplication = false

  visibility_timeout_seconds = 1000

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.ddl.arn
    maxReceiveCount     = 1
  })

  tags = {
    Environment = var.env
    Project     = "api-backend"
  }
}

resource "aws_sqs_queue" "ddl" {
  name                        = "job-queue-${var.env}-ddl"
  fifo_queue                  = false
  content_based_deduplication = false

  tags = {
    Environment = var.env
    Project     = "api-backend"
  }
}

# IAM role used by EventBridge Scheduler to send messages to the SQS queue
resource "aws_iam_role" "scheduler_role" {
  name = "scheduler-role-${var.env}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Effect    = "Allow",
        Principal = { Service = "scheduler.amazonaws.com" },
        Action    = "sts:AssumeRole"
      }
    ]
  })
}

resource "aws_iam_role_policy" "scheduler_policy" {
  name = "SchedulerSQSSend-${var.env}"
  role = aws_iam_role.scheduler_role.id

  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Effect   = "Allow",
        Action   = ["sqs:SendMessage"],
        Resource = aws_sqs_queue.job_queue.arn
      }
    ]
  })
}

resource "aws_lambda_function" "rest_backend" {
  function_name = "rest-backend-${var.env}"
  package_type  = "Image"
  image_uri     = var.lambda_image_uri
  role          = aws_iam_role.lambda_exec.arn
  timeout       = 30
  memory_size   = 512

  dynamic "vpc_config" {
    for_each = var.enable_lambda_vpc ? [1] : []
    content {
      subnet_ids         = values(aws_subnet.private)[*].id
      security_group_ids = [aws_security_group.lambda_vpc_sg[0].id]
    }
  }

  environment {
    variables = {
      ENV                  = var.env
      JOB_QUEUE_URL        = aws_sqs_queue.job_queue.id
      SCHEDULER_ROLE_ARN   = aws_iam_role.scheduler_role.arn
      REFRESH_TOKEN_TABLE  = aws_dynamodb_table.refresh_tokens.name
      AUTH_BLOCKLIST_TABLE = aws_dynamodb_table.account_blocks.name
      # (other env vars required by your container)
    }
  }

  tags = {
    Environment = var.env
    Name        = "rest-backend-${var.env}"
  }
}


# Grant ALB permission to invoke this Lambda
resource "aws_lambda_permission" "allow_alb_invoke" {
  statement_id  = "AllowExecutionFromALB"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.rest_backend.function_name
  principal     = "elasticloadbalancing.amazonaws.com"
  source_arn    = aws_lb_target_group.lambda_tg.arn
}

# Attach the REST backend Lambda to the ALB target group
resource "aws_lb_target_group_attachment" "rest_backend_attach" {
  target_group_arn = aws_lb_target_group.lambda_tg.arn
  target_id        = aws_lambda_function.rest_backend.arn
}


# -------------------------------------------------------
# 8. Job Handler Lambda (Container) & SQS Event Mapping
# -------------------------------------------------------
resource "aws_lambda_function" "job_handler" {
  function_name = "job-handler-${var.env}"
  package_type  = "Image"
  image_uri     = var.lambda_image_uri
  role          = aws_iam_role.lambda_exec.arn
  timeout       = 900
  memory_size   = 512

  image_config {
    command = ["src.job_handler.handler"] # For SQS worker
  }

  dynamic "vpc_config" {
    for_each = var.enable_lambda_vpc ? [1] : []
    content {
      subnet_ids         = values(aws_subnet.private)[*].id
      security_group_ids = [aws_security_group.lambda_vpc_sg[0].id]
    }
  }

  environment {
    variables = {
      ENV                = var.env
      JOB_QUEUE_URL      = aws_sqs_queue.job_queue.id
      SCHEDULER_ROLE_ARN = aws_iam_role.scheduler_role.arn
      # (other env vars required by your container)
    }
  }

  tags = {
    Environment = var.env
    Name        = "job-handler-${var.env}"
  }
}

resource "aws_iam_role_policy" "lambda_sqs_access" {
  name = "LambdaSQSPollPolicy-${var.env}"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowSQSPolling"
        Effect = "Allow"
        Action = [
          "sqs:SendMessage",
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
          "sqs:ChangeMessageVisibility"
        ]
        Resource = aws_sqs_queue.job_queue.arn
      }
    ]
  })
}

resource "aws_iam_role_policy" "lambda_scheduler_access" {
  name = "LambdaSchedulerAccess-${var.env}"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Effect = "Allow",
        Action = [
          "scheduler:CreateSchedule",
          "scheduler:DeleteSchedule",
          "scheduler:GetSchedule"
        ],
        Resource = "*"
      }
    ]
  })
}

# allow lambda pass role to scheduler
resource "aws_iam_role_policy" "lambda_exec_pass_scheduler_role" {
  name   = "AllowPassSchedulerRole"
  role   = aws_iam_role.lambda_exec.name
  policy = data.aws_iam_policy_document.allow_pass_scheduler_role.json
}

# Event source mapping: SQS → job_handler Lambda
resource "aws_lambda_event_source_mapping" "job_queue_to_lambda" {
  event_source_arn = aws_sqs_queue.job_queue.arn
  function_name    = aws_lambda_function.job_handler.function_name
  batch_size       = 10
  enabled          = true

  function_response_types = ["ReportBatchItemFailures"]
}

resource "aws_iam_role_policy" "lambda_secrets_access" {
  name = "LambdaSecretsAccess-${var.env}"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowDescribeBackendSecret"
        Effect = "Allow"
        Action = [
          "secretsmanager:DescribeSecret"
        ]
        Resource = data.aws_secretsmanager_secret.backend.arn
      },

      {
        Sid    = "AllowGetBackendSecretValue"
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = data.aws_secretsmanager_secret.backend.arn
      }
    ]
  })
}

resource "aws_iam_role_policy" "lambda_s3_access" {
  name = "LambdaS3Access-${var.env}"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowListBucket"
        Effect = "Allow"
        Action = [
          "s3:ListBucket"
        ]
        Resource = "arn:aws:s3:::wetruck-dev-docs"
      },
      {
        Sid    = "AllowGetPutObjects"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject"
        ]
        Resource = "arn:aws:s3:::wetruck-dev-docs/*"
      }
    ]
  })
}

output "github_actions_role_arn" {
  description = "ARN of the IAM Role which GitHub Actions will assume via OIDC"
  value       = aws_iam_role.github_actions_oidc.arn
}

output "api_ecr_repository_url" {
  description = "Full URI of the ECR repository"
  value       = aws_ecr_repository.backend.repository_url
}

output "alb_dns" {
  value = aws_lb.api_lb.dns_name
}

output "sqs_queue_url" {
  description = "URL of the SQS job queue"
  value       = aws_sqs_queue.job_queue.id
}

output "cloudfront_enabled" {
  description = "Indicates whether the CloudFront distribution is provisioned"
  value       = var.enable_cloudfront
}
