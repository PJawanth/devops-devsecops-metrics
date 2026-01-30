"""
Azure Authentication Utility
Handles Azure authentication for various Azure services.
"""

import os
from typing import Any, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class AzureAuthManager:
    """Manages Azure authentication and credentials."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self._credential = None
        self._access_token = None
        
        # Authentication method
        self.auth_method = config.get("auth_method", "default")  # default, service_principal, managed_identity
        
        # Service principal credentials (if applicable)
        self.tenant_id = config.get("tenant_id") or os.getenv("AZURE_TENANT_ID")
        self.client_id = config.get("client_id") or os.getenv("AZURE_CLIENT_ID")
        self.client_secret = config.get("client_secret") or os.getenv("AZURE_CLIENT_SECRET")
        
        # Subscription
        self.subscription_id = config.get("subscription_id") or os.getenv("AZURE_SUBSCRIPTION_ID")
    
    def get_credential(self):
        """
        Get Azure credential object.
        
        Returns:
            Azure credential object for authentication
        """
        if self._credential is not None:
            return self._credential
        
        try:
            from azure.identity import (
                DefaultAzureCredential,
                ClientSecretCredential,
                ManagedIdentityCredential,
                ChainedTokenCredential,
                AzureCliCredential,
            )
            
            if self.auth_method == "service_principal":
                if not all([self.tenant_id, self.client_id, self.client_secret]):
                    raise ValueError("Service principal credentials not fully configured")
                
                self._credential = ClientSecretCredential(
                    tenant_id=self.tenant_id,
                    client_id=self.client_id,
                    client_secret=self.client_secret,
                )
                logger.info("Using service principal authentication")
                
            elif self.auth_method == "managed_identity":
                client_id = self.config.get("managed_identity_client_id")
                self._credential = ManagedIdentityCredential(client_id=client_id)
                logger.info("Using managed identity authentication")
                
            elif self.auth_method == "cli":
                self._credential = AzureCliCredential()
                logger.info("Using Azure CLI authentication")
                
            else:  # default
                # Try multiple authentication methods
                self._credential = DefaultAzureCredential(
                    exclude_environment_credential=False,
                    exclude_managed_identity_credential=False,
                    exclude_shared_token_cache_credential=True,
                    exclude_visual_studio_code_credential=True,
                )
                logger.info("Using default Azure authentication chain")
            
            return self._credential
            
        except ImportError:
            logger.error("azure-identity package not installed")
            raise RuntimeError("Please install azure-identity: pip install azure-identity")
        except Exception as e:
            logger.error(f"Error creating Azure credential: {e}")
            raise
    
    def get_access_token(self, scope: str = "https://management.azure.com/.default") -> str:
        """
        Get an access token for a specific scope.
        
        Args:
            scope: Token scope (default: Azure Management)
            
        Returns:
            Access token string
        """
        credential = self.get_credential()
        token = credential.get_token(scope)
        return token.token
    
    def get_subscription_id(self) -> str:
        """Get the configured subscription ID."""
        if not self.subscription_id:
            raise ValueError("Azure subscription ID not configured")
        return self.subscription_id
    
    def get_monitor_client(self):
        """Get Azure Monitor client."""
        try:
            from azure.mgmt.monitor import MonitorManagementClient
            
            return MonitorManagementClient(
                credential=self.get_credential(),
                subscription_id=self.get_subscription_id(),
            )
        except ImportError:
            raise RuntimeError("Please install azure-mgmt-monitor")
    
    def get_monitor_query_client(self):
        """Get Azure Monitor Query client for Log Analytics."""
        try:
            from azure.monitor.query import LogsQueryClient
            
            return LogsQueryClient(credential=self.get_credential())
        except ImportError:
            raise RuntimeError("Please install azure-monitor-query")
    
    def get_metrics_query_client(self):
        """Get Azure Monitor Metrics Query client."""
        try:
            from azure.monitor.query import MetricsQueryClient
            
            return MetricsQueryClient(credential=self.get_credential())
        except ImportError:
            raise RuntimeError("Please install azure-monitor-query")
    
    def get_compute_client(self):
        """Get Azure Compute client."""
        try:
            from azure.mgmt.compute import ComputeManagementClient
            
            return ComputeManagementClient(
                credential=self.get_credential(),
                subscription_id=self.get_subscription_id(),
            )
        except ImportError:
            raise RuntimeError("Please install azure-mgmt-compute")
    
    def get_container_service_client(self):
        """Get Azure Container Service (AKS) client."""
        try:
            from azure.mgmt.containerservice import ContainerServiceClient
            
            return ContainerServiceClient(
                credential=self.get_credential(),
                subscription_id=self.get_subscription_id(),
            )
        except ImportError:
            raise RuntimeError("Please install azure-mgmt-containerservice")
    
    def get_cost_management_client(self):
        """Get Azure Cost Management client."""
        try:
            from azure.mgmt.costmanagement import CostManagementClient
            
            return CostManagementClient(
                credential=self.get_credential(),
                subscription_id=self.get_subscription_id(),
            )
        except ImportError:
            raise RuntimeError("Please install azure-mgmt-costmanagement")
    
    def get_security_center_client(self):
        """Get Azure Security Center client."""
        try:
            from azure.mgmt.security import SecurityCenter
            
            return SecurityCenter(
                credential=self.get_credential(),
                subscription_id=self.get_subscription_id(),
            )
        except ImportError:
            raise RuntimeError("Please install azure-mgmt-security")
    
    def get_policy_client(self):
        """Get Azure Policy Insights client."""
        try:
            from azure.mgmt.policyinsights import PolicyInsightsClient
            
            return PolicyInsightsClient(
                credential=self.get_credential(),
                subscription_id=self.get_subscription_id(),
            )
        except ImportError:
            raise RuntimeError("Please install azure-mgmt-policyinsights")
    
    def get_resource_graph_client(self):
        """Get Azure Resource Graph client."""
        try:
            from azure.mgmt.resourcegraph import ResourceGraphClient
            
            return ResourceGraphClient(
                credential=self.get_credential(),
                subscription_id=self.get_subscription_id(),
            )
        except ImportError:
            raise RuntimeError("Please install azure-mgmt-resourcegraph")
    
    def test_connection(self) -> Dict[str, Any]:
        """
        Test Azure connection and authentication.
        
        Returns:
            Connection test result
        """
        try:
            credential = self.get_credential()
            
            # Try to get a token
            token = credential.get_token("https://management.azure.com/.default")
            
            return {
                "success": True,
                "auth_method": self.auth_method,
                "subscription_id": self.subscription_id,
                "token_expires": token.expires_on,
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "auth_method": self.auth_method,
            }


def get_azure_auth(config: Optional[Dict[str, Any]] = None) -> AzureAuthManager:
    """
    Factory function to get Azure auth manager.
    
    Args:
        config: Optional configuration dictionary
        
    Returns:
        AzureAuthManager instance
    """
    return AzureAuthManager(config or {})
