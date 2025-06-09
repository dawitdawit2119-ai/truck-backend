locals {
  grouped_validation = {
    for dvo in aws_acm_certificate.wetruck_ai.domain_validation_options :
    dvo.resource_record_name => {
      name   = dvo.resource_record_name
      type   = dvo.resource_record_type
      record = dvo.resource_record_value
    }...
  }


  wetruck_ai_validation_records = {
    for name, objs in local.grouped_validation :
    name => objs[0]
  }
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

  for_each = { for vr in local.wetruck_ai_validation_records : vr.name => vr }

  zone_id = data.aws_route53_zone.wetruck.zone_id
  name    = each.value.name
  type    = each.value.type
  ttl     = 300
  records = [each.value.record]
}

resource "aws_acm_certificate_validation" "wetruck_ai" {
  certificate_arn         = aws_acm_certificate.wetruck_ai.arn
  validation_record_fqdns = [for r in aws_route53_record.cert_validation : r.fqdn]
}
