resource "aws_acm_certificate" "wetruck_ai" {
  domain_name               = "wetruck.ai"
  subject_alternative_names = ["*.wetruck.ai"]
  validation_method         = "DNS"

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Environment = var.env
    Project     = "api-backend"
  }
}

resource "aws_route53_record" "cert_validation" {
  provider = aws.main

  for_each = {
    for dvo in aws_acm_certificate.wetruck_ai.domain_validation_options :
    dvo.domain_name => {
      name   = dvo.resource_record_name
      type   = dvo.resource_record_type
      record = dvo.resource_record_value
    }
  }

  zone_id         = data.aws_route53_zone.wetruck.zone_id
  name            = each.value.name
  type            = each.value.type
  ttl             = 300
  records         = [each.value.record]
  allow_overwrite = true
}

resource "aws_acm_certificate_validation" "wetruck_ai" {
  certificate_arn         = aws_acm_certificate.wetruck_ai.arn
  validation_record_fqdns = [for r in aws_route53_record.cert_validation : r.fqdn]
}

resource "aws_acm_certificate" "wetruck_ai_cloudfront" {
  provider                  = aws.cloudfront
  count                     = var.enable_cloudfront ? 1 : 0
  domain_name               = "wetruck.ai"
  subject_alternative_names = ["*.wetruck.ai"]
  validation_method         = "DNS"

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Environment = var.env
    Project     = "api-backend"
  }
}

resource "aws_route53_record" "cert_validation_cloudfront" {
  provider = aws.main

  for_each = var.enable_cloudfront ? {
    for dvo in aws_acm_certificate.wetruck_ai_cloudfront[0].domain_validation_options :
    dvo.domain_name => {
      name   = dvo.resource_record_name
      type   = dvo.resource_record_type
      record = dvo.resource_record_value
    }
  } : {}

  zone_id         = data.aws_route53_zone.wetruck.zone_id
  name            = each.value.name
  type            = each.value.type
  ttl             = 300
  records         = [each.value.record]
  allow_overwrite = true
}

resource "aws_acm_certificate_validation" "wetruck_ai_cloudfront" {
  provider = aws.cloudfront
  count    = var.enable_cloudfront ? 1 : 0

  certificate_arn         = aws_acm_certificate.wetruck_ai_cloudfront[0].arn
  validation_record_fqdns = [for r in aws_route53_record.cert_validation_cloudfront : r.fqdn]
}
