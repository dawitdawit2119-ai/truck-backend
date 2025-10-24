locals {
  api_domain = "api.wetruck.ai"
}

data "aws_cloudfront_cache_policy" "caching_disabled" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_origin_request_policy" "all_viewer" {
  name = "Managed-AllViewer"
}

resource "aws_cloudfront_function" "strip_server" {
  count   = var.enable_cloudfront ? 1 : 0
  name    = "strip-server-header-${var.env}"
  runtime = "cloudfront-js-1.0"
  publish = true
  code    = file("${path.module}/cloudfront_strip_server.js")

  comment = "Remove origin Server header"
}

resource "aws_cloudfront_distribution" "api" {
  count = var.enable_cloudfront ? 1 : 0

  enabled             = true
  is_ipv6_enabled     = true
  comment             = "API distribution for ${var.env}"
  default_root_object = ""
  price_class         = "PriceClass_100"
  aliases             = [local.api_domain]

  origin {
    domain_name = aws_lb.api_lb.dns_name
    origin_id   = "api-alb-origin"

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id       = "api-alb-origin"
    allowed_methods        = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods         = ["GET", "HEAD", "OPTIONS"]
    viewer_protocol_policy = "https-only"
    compress               = true

    cache_policy_id          = data.aws_cloudfront_cache_policy.caching_disabled.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id

    function_association {
      event_type   = "viewer-response"
      function_arn = aws_cloudfront_function.strip_server[count.index].arn
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    acm_certificate_arn      = aws_acm_certificate_validation.wetruck_ai_cloudfront[0].certificate_arn
    ssl_support_method       = "sni-only"
    minimum_protocol_version = "TLSv1.2_2021"
  }

  wait_for_deployment = false

  depends_on = [
    aws_cloudfront_function.strip_server,
    aws_acm_certificate_validation.wetruck_ai_cloudfront
  ]
}

output "cloudfront_distribution_domain" {
  value       = var.enable_cloudfront ? aws_cloudfront_distribution.api[0].domain_name : null
  description = "CloudFront distribution domain name"
}
