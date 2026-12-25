##################################################################################
# OUTPUTS
##################################################################################

# Values Terraform prints after apply, and saves in the state file.

output "bucket_name" {
  description = "Full name of the bucket."
  value       = aws_s3_bucket.site.bucket
}

output "bucket_region" {
  description = "AWS region the bucket is in."
  value       = aws_s3_bucket.site.region
}

output "console_url" {
  description = "Page for this bucket on the AWS website. You must be signed in."
  value       = "https://console.aws.amazon.com/s3/buckets/${aws_s3_bucket.site.bucket}?region=${aws_s3_bucket.site.region}"
}
