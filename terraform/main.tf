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


locals {
  queue_name = "job-queue-${var.env}"
}

resource "aws_iam_role" "backend_lambda_role" {
  name               = "backend-lambda-role-${var.env}"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "backend_basic" {
  role       = aws_iam_role.backend_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "backend_queue_policy" {
  name   = "backend-send-queue-${var.env}"
  role   = aws_iam_role.backend_lambda_role.id
  policy = data.aws_iam_policy_document.backend_queue_access.json
}

resource "aws_iam_role" "job_lambda_role" {
  name               = "job-lambda-role-${var.env}"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "job_basic" {
  role       = aws_iam_role.job_lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "job_queue_policy" {
  name   = "job-queue-policy-${var.env}"
  role   = aws_iam_role.job_lambda_role.id
  policy = data.aws_iam_policy_document.job_queue_access.json
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "job_queue_access" {
  statement {
    actions = [
      "sqs:ReceiveMessage",
      "sqs:DeleteMessage",
      "sqs:GetQueueAttributes",
      "sqs:SendMessage",
    ]
    resources = [aws_sqs_queue.job_queue.arn]
  }
}

data "aws_iam_policy_document" "backend_queue_access" {
  statement {
    actions = ["sqs:GetQueueAttributes", "sqs:SendMessage"]
    resources = [aws_sqs_queue.job_queue.arn]
  }
}

resource "aws_lambda_function" "backend" {
  function_name = "backend-${var.env}"
  role          = aws_iam_role.backend_lambda_role.arn
  filename      = var.package_file
  handler       = "src.main.handler"
  runtime       = "python3.11"
  memory_size   = 512
  timeout       = 30  # seconds
  environment {
    variables = {
      ENV = var.env
      JOB_QUEUE_URL = aws_sqs_queue.job_queue.url
    }
  }
}

resource "aws_sqs_queue" "job_queue" {
  name = local.queue_name
}

resource "aws_lambda_function" "job_handler" {
  function_name = "job-handler-${var.env}"
  role          = aws_iam_role.job_lambda_role.arn
  filename      = var.package_file
  handler       = "src.job_handler.main"
  runtime       = "python3.11"
  memory_size   = 256
  timeout       = 30  # seconds
  environment {
    variables = {
      ENV = var.env
    }
  }
}

resource "aws_lambda_event_source_mapping" "queue_to_job" {
  event_source_arn  = aws_sqs_queue.job_queue.arn
  function_name     = aws_lambda_function.job_handler.arn
  batch_size        = 10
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

resource "aws_lb_target_group_attachment" "lambda_attachment" {
  target_group_arn = aws_lb_target_group.lambda_tg.arn
  target_id        = aws_lambda_function.backend.arn
}

resource "aws_lambda_permission" "alb_invoke_backend" {
  statement_id  = "AllowALBInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.backend.function_name
  principal     = "elasticloadbalancing.amazonaws.com"
  source_arn    = aws_lb_target_group.lambda_tg.arn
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

output "alb_dns" {
  value = aws_lb.api_lb.dns_name
}