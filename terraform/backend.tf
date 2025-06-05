terraform {
    backend "s3" {
        bucket = "wetruck-dev-terraform"
        key    = "backend/terraform.tfstate"
        region = "us-east-1"
        use_lockfile = true
    }
}