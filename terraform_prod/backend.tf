terraform {
  backend "s3" {
    bucket       = "wetruck-prod-terraform"
    key          = "backend/terraform.tfstate"
    region       = "af-south-1"
    use_lockfile = true
  }
}
