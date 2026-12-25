##################################################################################
# OUTPUTS
##################################################################################

output "budget_name" {
  description = "Name of the budget in AWS."
  value       = aws_budgets_budget.monthly.name
}
