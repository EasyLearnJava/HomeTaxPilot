/*
This Terraform configuration creates one monthly AWS budget that sends email alerts for HomeTaxPilot.
It is shared by every step. Create it once and leave it running.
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
  region = "us-east-2"

  # No Step label here, because this doesn't belong to one step.
  default_tags {
    tags = {
      Project = "HomeTaxPilot"
      Part    = "foundation"
    }
  }
}

##################################################################################
# RESOURCES
##################################################################################

# BUDGET #
# Watches the cost of the whole AWS account. It sends emails, but it doesn't stop anything.
resource "aws_budgets_budget" "monthly" {
  name         = "hometaxpilot-monthly"
  budget_type  = "COST"
  time_unit    = "MONTHLY"
  limit_amount = var.monthly_limit
  limit_unit   = "USD"

  # Count the real cost, even while free AWS credits are paying for it.
  cost_types {
    include_credit = false
  }

  # Early warning: half of the limit is spent.
  notification {
    notification_type          = "ACTUAL"
    comparison_operator        = "GREATER_THAN"
    threshold                  = 50
    threshold_type             = "PERCENTAGE"
    subscriber_email_addresses = [var.alert_email]
  }

  # The whole limit is spent.
  notification {
    notification_type          = "ACTUAL"
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    subscriber_email_addresses = [var.alert_email]
  }

  # Stops terraform destroy from deleting the alert by mistake.
  lifecycle {
    prevent_destroy = true
  }
}
