variable "project_name" {
  description = "Name of the project, used as prefix for resources"
  type        = string
  default     = "devops-metrics"
}

variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
  default     = "devops-metrics-rg"
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "eastus2"
}

variable "log_retention_days" {
  description = "Log Analytics workspace retention in days"
  type        = number
  default     = 90
}

variable "kubernetes_version" {
  description = "Kubernetes version for AKS"
  type        = string
  default     = "1.28"
}

variable "aks_node_count" {
  description = "Initial node count for AKS default node pool"
  type        = number
  default     = 2
}

variable "aks_min_nodes" {
  description = "Minimum nodes for AKS autoscaling"
  type        = number
  default     = 1
}

variable "aks_max_nodes" {
  description = "Maximum nodes for AKS autoscaling"
  type        = number
  default     = 5
}

variable "aks_vm_size" {
  description = "VM size for AKS nodes"
  type        = string
  default     = "Standard_D2s_v3"
}

variable "github_owner" {
  description = "GitHub organization or user"
  type        = string
  default     = ""
}

variable "github_repo" {
  description = "GitHub repository name"
  type        = string
  default     = ""
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    Project     = "DevOps Metrics Platform"
    Environment = "Production"
    ManagedBy   = "Terraform"
  }
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "enable_prometheus" {
  description = "Enable Prometheus monitoring"
  type        = bool
  default     = true
}

variable "metrics_collection_interval" {
  description = "Metrics collection interval in seconds"
  type        = number
  default     = 300
}
