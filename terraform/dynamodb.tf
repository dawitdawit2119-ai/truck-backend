resource "aws_dynamodb_table" "refresh_tokens" {
  name         = "refresh-tokens-${var.env}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_type_user_id"
  range_key    = "user_device"

  attribute {
    name = "user_type_user_id"
    type = "S"
  }

  attribute {
    name = "user_device"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  tags = {
    Environment = var.env
    Project     = "api-backend"
  }
}

# Account blocks and rate window tracking (per-account)
resource "aws_dynamodb_table" "account_blocks" {
  name         = "account-blocks-${var.env}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "account"

  attribute {
    name = "account"
    type = "S"
  }

  # Auto-expire block entries after the block period ends; items remain for window tracking if not blocked
  ttl {
    attribute_name = "blocked_until"
    enabled        = true
  }

  tags = {
    Environment = var.env
    Project     = "api-backend"
  }
}

resource "aws_iam_role_policy" "lambda_dynamodb_access" {
  name = "LambdaDynamoDBAccess-${var.env}"
  role = aws_iam_role.lambda_exec.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "AllowRefreshTokenTable"
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:GetItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query"
        ]
        Resource = aws_dynamodb_table.refresh_tokens.arn
      },
      {
        Sid    = "AllowAccountBlocksTable"
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:GetItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query"
        ]
        Resource = aws_dynamodb_table.account_blocks.arn
      }
    ]
  })
}
