/*
This Terraform configuration creates one private S3 bucket on AWS for HomeTaxPilot.
The region and the first part of the bucket name are variables, set in variables.tf.
The values to print after it runs are in outputs.tf.
AWS credentials are required to apply this configuration and can be set using environment variables or the AWS CLI.
*/

terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

##################################################################################
# PROVIDERS
##################################################################################

provider "aws" {
  region = var.region

  # Labels put on everything we create, so we can ask AWS which step is deployed.
  default_tags {
    tags = {
      Project = "HomeTaxPilot"
      Step    = "003"
    }
  }
}

##################################################################################
# DATA
##################################################################################

# The AWS account we are signed in to. This creates nothing.
data "aws_caller_identity" "current" {}

##################################################################################
# RESOURCES
##################################################################################

# STORAGE #
# Bucket names are shared across AWS accounts, so ours includes the account and step number.
resource "aws_s3_bucket" "site" {
  bucket = "${var.name_prefix}-${data.aws_caller_identity.current.account_id}-003"

  # Lets destroy delete the bucket even if it has files in it. Only for lessons.
  force_destroy = true
}

# SECURITY #
# Keep the bucket private. AWS does this by default; writing it down makes it visible in the plan.
resource "aws_s3_bucket_public_access_block" "site" {
  bucket = aws_s3_bucket.site.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
