terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

resource "aws_lb" "api_lb" {
  name               = "api-lb-${var.env}"
  internal           = false
  load_balancer_type = "application"
  subnets            = data.aws_subnets.public.ids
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

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_lb_target_group" "lambda_tg" {
  name        = "tg-lambda-${var.env}"
  target_type = "lambda"
  lambda_multi_value_headers_enabled = true
}


resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.api_lb.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.lambda_tg.arn
  }
}

data "aws_vpc" "default" {
  default = true
}

data "aws_caller_identity" "current" {}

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
      }
    ]
  })
}

resource "aws_iam_role_policy" "github_actions_ecr_policy" {
  name = "GitHubActionsECRPolicy-${var.env}"
  role = aws_iam_role.github_actions_oidc.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "AllowGetAuthorizationToken"
        Effect   = "Allow"
        Action   = [
          "ecr:GetAuthorizationToken"
        ]
        Resource = "*"
      },
      {
        Sid      = "AllowECRImagePullandUploads"
        Effect   = "Allow"
        Action   = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage",
          "ecr:DescribeImages",
          "ecr:BatchGetImage",
          "ecr:GetDownloadUrlForLayer"
        ]
        Resource = "arn:aws:ecr:${var.aws_region}:${data.aws_caller_identity.current.account_id}:repository/${aws_ecr_repository.backend.name}"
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