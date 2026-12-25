##################################################################################
# VARIABLES
##################################################################################

# The values you can change without editing main.tf.

variable "region" {
  type        = string
  description = "AWS region to create the bucket in."
  default     = "us-east-2"

  validation {
    condition     = contains(["us-east-1", "us-east-2", "us-west-1", "us-west-2"], var.region)
    error_message = "Use us-east-1, us-east-2, us-west-1 or us-west-2."
  }
}

variable "name_prefix" {
  type        = string
  description = "First part of the bucket name."
  default     = "hometaxpilot"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,29}$", var.name_prefix))
    error_message = "Use 3 to 30 lowercase letters, numbers or hyphens. Start with a letter or number."
  }
}
