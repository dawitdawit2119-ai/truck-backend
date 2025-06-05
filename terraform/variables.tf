variable "aws_region" {
    description = "AWS region to deploy"
    type        = string
    default     = "us-east-1"
}

variable "env" {
  description = "Deployment environment (dev or prod)"
  type        = string
}

variable "github_owner" {
  description = "GitHub organization or user owning the repository"
  type        = string
}

variable "github_repository" {
  description = "Name of the GitHub repository"
  type        = string
}

variable "github_branch" {
  description = "Branch in GitHub whose workflows may assume the role (e.g. main)"
  type        = string
}