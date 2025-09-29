# Terraform Infrastructure

This configuration deploys the backend as an AWS Lambda function behind an Application Load Balancer. A second Lambda listens to an SQS queue and acts as a background job handler. Both functions share the same zipped deployment package.

## Environments

The configuration is environment aware. Set the `env` variable to `dev` or `prod`. The API domain will automatically become `dev-api.<root_domain>` for the `dev` environment and `api.<root_domain>` for `prod`.

Run Terraform using AWS credentials for the target account. For example use `AWS_PROFILE=dev` when deploying the development environment and `AWS_PROFILE=prod` for production. Each environment can store its state in a separate S3 bucket defined in `backend.tf`.

The Route53 hosted zone lives in a separate "main" AWS account. Terraform assumes a role in that account to create DNS records. Pass the role ARN via the `main_account_role_arn` variable.

Example usage:

```bash
terraform init
terraform plan -var "lambda_image_uri=577638353021.dkr.ecr.us-east-1.amazonaws.com/backend-dev:xxxxxxx"
```
Remote state is stored in S3. Adjust `backend.tf` with your bucket

### CI/CD
The repository includes a GitHub Actions workflow that pull, build and push images from and to AWS ECR.
With new image uri passing to terraform for deploying to Lambda functions

### Local Deployment with Github OIDC Role
configure ~/.aws/config
```bash
[profile assumed-role]
role_arn = arn:aws:iam::{AWS-ACCOUNT-ID}:role/github-actions-ecr-role-dev
source_profile = wetruck-dev
```
```bash
aws sts get-caller-identity --profile assumed-role
terraform plan -var "lambda_image_uri=xxxx"
terraform apply --auto-approve -var "lambda_image_uri=xxxx"
```

