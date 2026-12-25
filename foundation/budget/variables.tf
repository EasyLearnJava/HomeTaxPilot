##################################################################################
# VARIABLES
##################################################################################

variable "alert_email" {
  type        = string
  description = "Email address that gets the alerts."

  validation {
    condition     = can(regex("^[^@ ]+@[^@ ]+[.][^@ ]+$", var.alert_email))
    error_message = "Use a full email address, such as name@example.com."
  }
}

variable "monthly_limit" {
  type        = number
  description = "Monthly limit in US dollars."
  default     = 5

  validation {
    condition     = var.monthly_limit >= 1 && var.monthly_limit <= 100
    error_message = "Use an amount from 1 to 100."
  }
}
