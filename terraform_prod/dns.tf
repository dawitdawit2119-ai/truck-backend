data "aws_route53_zone" "wetruck" {
  provider     = aws.main
  name         = "wetruck.ai."
  private_zone = false
}

resource "aws_route53_record" "dev_api" {
  provider = aws.main
  zone_id  = data.aws_route53_zone.wetruck.zone_id
  name     = "${var.env}-api.wetruck.ai"
  type     = "A"

  alias {
    name                   = aws_lb.api_lb.dns_name
    zone_id                = aws_lb.api_lb.zone_id
    evaluate_target_health = true
  }
}
