terraform {
  backend "s3" {
    bucket       = "wetruck-prod-terraform"
    key          = "backend/terraform.tfstate"
    region       = "us-east-1"
    use_lockfile = true
  }
}
