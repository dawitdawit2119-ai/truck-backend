resource "aws_wafv2_web_acl" "api" {
  name        = "api-waf-${var.env}"
  description = "WAF for API load balancer"
  scope       = "REGIONAL"

  default_action {
    allow {}
  }

  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = "apiWAF"
    sampled_requests_enabled   = true
  }

  rule {
    name     = "RateLimit-Login"
    priority = 0

    action {
      block {}
    }

    statement {
      rate_based_statement {
        aggregate_key_type = "IP"
        limit              = 25
        scope_down_statement {
          byte_match_statement {
            search_string         = "/api/v1/auth/login"
            positional_constraint = "STARTS_WITH"
            field_to_match {
              uri_path {}
            }
            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "RateLimitLogin"
      sampled_requests_enabled   = true
    }
  }

  # Refresh
  rule {
    name     = "RateLimit-Refresh"
    priority = 1

    action {
      block {}
    }

    statement {
      rate_based_statement {
        aggregate_key_type = "IP"
        limit              = 25
        scope_down_statement {
          byte_match_statement {
            search_string         = "/api/v1/auth/refresh"
            positional_constraint = "STARTS_WITH"
            field_to_match {
              uri_path {}
            }
            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "RateLimitRefresh"
      sampled_requests_enabled   = true
    }
  }

  # sendVerificationCode
  rule {
    name     = "RateLimit-sendVerificationCode"
    priority = 2

    action {
      captcha {}
    }

    statement {
      rate_based_statement {
        aggregate_key_type = "IP"
        limit              = 25
        scope_down_statement {
          byte_match_statement {
            search_string         = "/api/v1/auth/sendVerificationCode"
            positional_constraint = "STARTS_WITH"
            field_to_match {
              uri_path {}
            }
            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "RateLimit-sendVerificationCode"
      sampled_requests_enabled   = true
    }
  }

  # Forget Password
  rule {
    name     = "RateLimit-ForgetPassword"
    priority = 3

    action {
      captcha {}
    }

    statement {
      rate_based_statement {
        aggregate_key_type = "IP"
        limit              = 25
        scope_down_statement {
          byte_match_statement {
            search_string         = "/api/v1/auth/forgetPassword"
            positional_constraint = "STARTS_WITH"
            field_to_match {
              uri_path {}
            }
            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "RateLimit-ForgetPassword"
      sampled_requests_enabled   = true
    }
  }

  # Change Password
  rule {
    name     = "RateLimit-ChangePassword"
    priority = 4

    action {
      block {}
    }

    statement {
      rate_based_statement {
        aggregate_key_type = "IP"
        limit              = 25
        scope_down_statement {
          byte_match_statement {
            search_string         = "/api/v1/auth/changePassword"
            positional_constraint = "STARTS_WITH"
            field_to_match {
              uri_path {}
            }
            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "RateLimit-ChangePassword"
      sampled_requests_enabled   = true
    }
  }


  # loginWithCode
  rule {
    name     = "RateLimit-loginWithCode"
    priority = 5

    action {
      block {}
    }

    statement {
      rate_based_statement {
        aggregate_key_type = "IP"
        limit              = 25
        scope_down_statement {
          byte_match_statement {
            search_string         = "/api/v1/auth/loginWithCode"
            positional_constraint = "STARTS_WITH"
            field_to_match {
              uri_path {}
            }
            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "RateLimit-loginWithCode"
      sampled_requests_enabled   = true
    }
  }

  #############################################################
  # Fraud Control – Account Takeover Prevention (ATP)
  #############################################################
  rule {
    name     = "AWS-FraudControl-ATPRuleSet"
    priority = 6

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesATPRuleSet"
        vendor_name = "AWS"

        managed_rule_group_configs {
          aws_managed_rules_atp_rule_set {
            login_path = "/api/v1/auth/login"

            # Optional but keeps the config non-empty across provider versions
            request_inspection {
              payload_type = "JSON" # or FORM_ENCODED / XML
              username_field { identifier = "$.email" }
              password_field { identifier = "$.password" }
            }

            # response_inspection {
            #   status_code {
            #     success_codes = [200, 204]
            #     failure_codes = [400, 401, 403]
            #   }
            # }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "FraudControlATP"
      sampled_requests_enabled   = true
    }
  }

  ############################################
  # Bot Control
  ############################################
  rule {
    name     = "AWS-BotControl"
    priority = 7

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesBotControlRuleSet"
        vendor_name = "AWS"

        managed_rule_group_configs {
          aws_managed_rules_bot_control_rule_set {
            inspection_level = "COMMON"
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "BotControl"
      sampled_requests_enabled   = true
    }
  }
  ############################################
  # IP reputation + Anonymous IPs
  ############################################
  rule {
    name     = "AWS-AmazonIpReputationList"
    priority = 8

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesAmazonIpReputationList"
        vendor_name = "AWS"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "IpReputation"
      sampled_requests_enabled   = true
    }
  }
  rule {
    name     = "AWS-AnonymousIpList"
    priority = 9

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesAnonymousIpList"
        vendor_name = "AWS"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "AnonymousIp"
      sampled_requests_enabled   = true
    }
  }



  rule {
    name     = "AWS-AWSManagedRulesCommonRuleSet"
    priority = 10

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesCommonRuleSet"
        vendor_name = "AWS"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "AWSManagedRulesCommonRuleSet"
      sampled_requests_enabled   = true
    }
  }

  rule {
    name     = "AWS-AWSManagedRulesKnownBadInputsRuleSet"
    priority = 11

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesKnownBadInputsRuleSet"
        vendor_name = "AWS"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "KnownBadInputs"
      sampled_requests_enabled   = true
    }
  }


  rule {
    name     = "AWS-AWSManagedRulesSQLiRuleSet"
    priority = 12

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesSQLiRuleSet"
        vendor_name = "AWS"
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "AWSManagedRulesSQLiRuleSet"
      sampled_requests_enabled   = true
    }
  }
}

resource "aws_wafv2_web_acl_association" "api_lb" {
  resource_arn = aws_lb.api_lb.arn
  web_acl_arn  = aws_wafv2_web_acl.api.arn
}