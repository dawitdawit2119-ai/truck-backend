terraform {
    backend "s3" {
        bucket = "wetruck-${var.env}-docs"
        key    = "backend/terraform.tfstate"
        region = var.aws_region
        dynamodb_table = "${var.env}-tf-state-lock"
    }
}