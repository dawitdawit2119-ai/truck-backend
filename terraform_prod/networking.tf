##############################
# Optional VPC + NAT for Lambda
##############################

locals {
  enable_lambda_vpc = var.enable_lambda_vpc
  enable_vpc_nat    = var.enable_lambda_vpc && var.enable_vpc_nat
}

data "aws_availability_zones" "available" {
  state = "available"
}

resource "aws_eip" "nat" {
  count  = local.enable_vpc_nat ? 1 : 0
  domain = "vpc"
  tags   = { Name = "nat-eip-${var.env}" }
}

resource "aws_nat_gateway" "nat" {
  count         = local.enable_vpc_nat ? 1 : 0
  subnet_id     = local.enable_vpc_nat ? element(data.aws_subnets.public.ids, 0) : null
  allocation_id = local.enable_vpc_nat ? aws_eip.nat[0].id : null

  tags = { Name = "nat-gw-${var.env}" }

  depends_on = [aws_eip.nat]
}

# Create private subnets for Lambda
resource "aws_subnet" "private" {
  for_each = local.enable_lambda_vpc ? { for idx, cidr in var.private_subnet_cidrs : idx => cidr } : {}

  vpc_id            = data.aws_vpc.default.id
  cidr_block        = each.value
  availability_zone = element(data.aws_availability_zones.available.names, each.key)

  tags = {
    Name = "private-${var.env}-${each.key}"
  }
}

resource "aws_route_table" "private" {
  count  = local.enable_lambda_vpc ? 1 : 0
  vpc_id = data.aws_vpc.default.id

  dynamic "route" {
    for_each = local.enable_vpc_nat ? [1] : []
    content {
      cidr_block     = "0.0.0.0/0"
      nat_gateway_id = aws_nat_gateway.nat[0].id
    }
  }

  tags = { Name = "private-rt-${var.env}" }
}

resource "aws_route_table_association" "private_assoc" {
  for_each       = local.enable_lambda_vpc ? aws_subnet.private : {}
  subnet_id      = each.value.id
  route_table_id = aws_route_table.private[0].id
}

resource "aws_security_group" "lambda_vpc_sg" {
  count       = local.enable_lambda_vpc ? 1 : 0
  name        = "lambda-vpc-sg-${var.env}"
  description = "Security group for Lambda in VPC"
  vpc_id      = data.aws_vpc.default.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group_rule" "telebirr_ec2_allow_lambda" {
  count = local.enable_lambda_vpc && var.telebirr_ec2_security_group_id != "" ? 1 : 0

  type                     = "ingress"
  security_group_id        = var.telebirr_ec2_security_group_id
  from_port                = var.telebirr_ec2_port
  to_port                  = var.telebirr_ec2_port
  protocol                 = "tcp"
  source_security_group_id = aws_security_group.lambda_vpc_sg[0].id
  description              = "Allow Lambda traffic to Telebirr integration EC2"
}

resource "aws_security_group_rule" "database_allow_lambda" {
  count = local.enable_lambda_vpc && var.database_security_group_id != "" ? 1 : 0

  type                     = "ingress"
  security_group_id        = var.database_security_group_id
  from_port                = var.database_port
  to_port                  = var.database_port
  protocol                 = "tcp"
  source_security_group_id = aws_security_group.lambda_vpc_sg[0].id
  description              = "Allow Lambda traffic to the database"
}

output "nat_eip_ip" {
  description = "Elastic IP used for NAT (static egress IP)"
  value       = local.enable_vpc_nat ? aws_eip.nat[0].public_ip : null
}
