locals {
  # Map domain_name → the validation options object
  wetruck_ai_dvos = {
    for dvo in aws_acm_certificate.wetruck_ai.domain_validation_options :
    dvo.domain_name => dvo
  }

  # The set of domains we need to validate
  wetruck_ai_domains = [
    "*.wetruck.ai"
  ]
}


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

  # use the two fixed keys so Terraform can plan this map
  for_each = toset(local.wetruck_ai_domains)

  zone_id = data.aws_route53_zone.wetruck.zone_id

  name    = local.wetruck_ai_dvos[each.key].resource_record_name
  type    = local.wetruck_ai_dvos[each.key].resource_record_type
  ttl     = 300
  records = [ local.wetruck_ai_dvos[each.key].resource_record_value ]
}

resource "aws_acm_certificate_validation" "wetruck_ai" {
  certificate_arn         = aws_acm_certificate.wetruck_ai.arn
  validation_record_fqdns = [for r in aws_route53_record.cert_validation : r.fqdn]
}
