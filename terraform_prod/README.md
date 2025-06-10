# Terraform Infrastructure

This configuration deploys the backend as an AWS Lambda function behind an Application Load Balancer. A second Lambda listens to an SQS queue and acts as a background job handler. Both functions share the same zipped deployment package.

## Environments

The configuration is environment aware. Set the `env` variable to `dev` or `prod`. The API domain will automatically become `dev-api.<root_domain>` for the `dev` environment and `api.<root_domain>` for `prod`.

Run Terraform using AWS credentials for the target account. For example use `AWS_PROFILE=dev` when deploying the development environment and `AWS_PROFILE=prod` for production. Each environment can store its state in a separate S3 bucket defined in `backend.tf`.

The Route53 hosted zone lives in a separate "main" AWS account. Terraform assumes a role in that account to create DNS records. Pass the role ARN via the `main_account_role_arn` variable.

Example usage:

```bash
terraform init
terraform apply -var env=dev -var root_domain=wetruck.ai \
  -var package_file=lambda.zip \
  -var aws_region=us-east-1 \
  -var hosted_zone_id=Z1234567890 \
  -var main_account_role_arn=arn:aws:iam::111122223333:role/dns-manager
```

Remote state is stored in S3. Adjust `backend.tf` with your bucket and DynamoDB lock table names.

### CI/CD
The repository includes a GitHub Actions workflow that zips the code and runs Terraform whenever changes are pushed to the `main` or `dev` branches. Configure the required AWS credentials and hosted zone ID as repository secrets.

## Resources

- Application Load Balancer forwarding requests to the backend Lambda.
- SQS queue with a Lambda event source mapping.
- IAM roles with least privilege for each Lambda.
- Security group allowing inbound HTTP traffic to the ALB.
- Security group allowing inbound HTTP and HTTPS traffic to the ALB.
- Zipped package used by both Lambda functions.

Environment variables for the Lambdas are defined in Terraform. Sensitive values can be stored in AWS Secrets Manager or Parameter Store and passed in via variables when running Terraform.

Terraform provisions an ACM certificate for the API domain and validates it automatically using Route53. An alias record is also created so the domain points to the Application Load Balancer.

### Outputs

- `api_domain` – the environment derived domain name (`dev-api.<root_domain>` or `api.<root_domain>`).
- `alb_dns` – DNS name of the Application Load Balancer to use when creating your external DNS record.
