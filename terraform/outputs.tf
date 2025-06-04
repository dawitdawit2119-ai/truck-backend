output "backend_lambda_name" {
  value = aws_lambda_function.backend.function_name
}

output "job_handler_lambda_name" {
  value = aws_lambda_function.job_handler.function_name
}