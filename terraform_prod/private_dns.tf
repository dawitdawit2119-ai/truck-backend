locals {
  create_telebirr_private_zone = var.telebirr_private_ip != ""
}

resource "aws_route53_zone" "private_wetruck" {
  count = local.create_telebirr_private_zone ? 1 : 0

  name = "wetruck.ai"

  vpc {
    vpc_id = data.aws_vpc.default.id
  }

  comment       = "Private zone for internal wetruck services"
  force_destroy = false
}

resource "aws_route53_record" "telebirr_private" {
  count = local.create_telebirr_private_zone ? 1 : 0

  zone_id = aws_route53_zone.private_wetruck[0].zone_id
  name    = var.telebirr_private_hostname
  type    = "A"
  ttl     = 60
  records = [var.telebirr_private_ip]
}
