"""
AKS Metrics Collector
Collects Kubernetes/AKS metrics including node and pod health.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..base import BaseCollector


class AKSMetricsCollector(BaseCollector):
    """Collector for Azure Kubernetes Service metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.aks_config = config.get("aks", {})
        self.subscription_id = config.get("subscription_id")
        self.resource_group = self.aks_config.get("resource_group") or config.get("resource_group")
        self.cluster_name = self.aks_config.get("cluster_name")
        self.workspace_id = config.get("monitor", {}).get("workspace_id")
        
        self._client = None
        self._container_service_client = None
    
    async def _get_clients(self):
        """Initialize Azure clients lazily."""
        if self._client is None:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.monitor.query import LogsQueryClient
                from azure.mgmt.containerservice import ContainerServiceClient
                
                credential = DefaultAzureCredential()
                self._client = LogsQueryClient(credential)
                
                if self.subscription_id:
                    self._container_service_client = ContainerServiceClient(
                        credential, self.subscription_id
                    )
            except Exception as e:
                self.logger.error(f"Failed to initialize AKS clients: {e}")
                raise
        
        return self._client, self._container_service_client
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect AKS cluster metrics.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            Dictionary containing AKS metrics
        """
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "period_hours": hours,
            "cluster_name": self.cluster_name,
        }
        
        try:
            await self._get_clients()
        except Exception as e:
            return {"error": str(e)}
        
        try:
            # Collect cluster info
            if self._container_service_client and self.resource_group and self.cluster_name:
                results["cluster_info"] = await self._collect_cluster_info()
            
            # Collect node metrics
            if self.workspace_id:
                results["nodes"] = await self._collect_node_metrics(hours)
                
                # Collect pod metrics
                results["pods"] = await self._collect_pod_metrics(hours)
                
                # Collect container metrics
                results["containers"] = await self._collect_container_metrics(hours)
                
                # Collect resource utilization
                results["utilization"] = await self._collect_utilization_metrics(hours)
            
            # Calculate summary
            results["summary"] = self._calculate_summary(results)
            
        except Exception as e:
            self.logger.error(f"Error collecting AKS metrics: {e}")
            results["error"] = str(e)
        
        return results
    
    async def _collect_cluster_info(self) -> Dict[str, Any]:
        """Collect AKS cluster information."""
        try:
            cluster = self._container_service_client.managed_clusters.get(
                self.resource_group, self.cluster_name
            )
            
            node_pools = []
            for pool in cluster.agent_pool_profiles or []:
                node_pools.append({
                    "name": pool.name,
                    "count": pool.count,
                    "vm_size": pool.vm_size,
                    "os_type": pool.os_type,
                    "mode": pool.mode,
                    "availability_zones": list(pool.availability_zones or []),
                })
            
            return {
                "name": cluster.name,
                "location": cluster.location,
                "kubernetes_version": cluster.kubernetes_version,
                "provisioning_state": cluster.provisioning_state,
                "power_state": cluster.power_state.code if cluster.power_state else None,
                "node_pools": node_pools,
                "total_nodes": sum(p.count for p in cluster.agent_pool_profiles or []),
                "network_plugin": cluster.network_profile.network_plugin if cluster.network_profile else None,
            }
        except Exception as e:
            self.logger.error(f"Error collecting cluster info: {e}")
            return {"error": str(e)}
    
    async def _collect_node_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect node health and metrics."""
        query = """
        KubeNodeInventory
        | where TimeGenerated > ago({hours}h)
        | summarize arg_max(TimeGenerated, *) by Computer
        | project 
            Computer,
            Status,
            Labels,
            KubeletVersion,
            KubeProxyVersion,
            CreationTimeStamp,
            LastTransitionTimeReady
        """.format(hours=hours)
        
        try:
            response = self._client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            nodes = []
            ready_count = 0
            
            if response.tables and response.tables[0].rows:
                for row in response.tables[0].rows:
                    status = row[1]
                    if status == "Ready":
                        ready_count += 1
                    
                    nodes.append({
                        "name": row[0],
                        "status": status,
                        "kubelet_version": row[3],
                        "kube_proxy_version": row[4],
                    })
            
            return {
                "total_nodes": len(nodes),
                "ready_nodes": ready_count,
                "not_ready_nodes": len(nodes) - ready_count,
                "ready_percentage": round((ready_count / max(len(nodes), 1)) * 100, 2),
                "nodes": nodes,
            }
        except Exception as e:
            self.logger.error(f"Error collecting node metrics: {e}")
            return {"error": str(e)}
    
    async def _collect_pod_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect pod health and restart metrics."""
        query = """
        KubePodInventory
        | where TimeGenerated > ago({hours}h)
        | summarize arg_max(TimeGenerated, *) by Name, Namespace
        | project 
            Name,
            Namespace,
            PodStatus,
            ContainerRestartCount = toint(PodRestartCount),
            PodCreationTimeStamp
        """.format(hours=hours)
        
        try:
            response = self._client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            pods = []
            status_counts = {}
            high_restart_pods = []
            
            if response.tables and response.tables[0].rows:
                for row in response.tables[0].rows:
                    status = row[2]
                    restarts = row[3] or 0
                    
                    status_counts[status] = status_counts.get(status, 0) + 1
                    
                    pod_info = {
                        "name": row[0],
                        "namespace": row[1],
                        "status": status,
                        "restart_count": restarts,
                    }
                    pods.append(pod_info)
                    
                    if restarts >= 3:
                        high_restart_pods.append(pod_info)
            
            return {
                "total_pods": len(pods),
                "running_pods": status_counts.get("Running", 0),
                "pending_pods": status_counts.get("Pending", 0),
                "failed_pods": status_counts.get("Failed", 0),
                "status_distribution": status_counts,
                "high_restart_pods": high_restart_pods,
                "pods_with_restarts": len([p for p in pods if p["restart_count"] > 0]),
            }
        except Exception as e:
            self.logger.error(f"Error collecting pod metrics: {e}")
            return {"error": str(e)}
    
    async def _collect_container_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect container resource metrics."""
        query = """
        Perf
        | where TimeGenerated > ago({hours}h)
        | where ObjectName == "K8SContainer"
        | where CounterName in ("cpuUsageNanoCores", "memoryWorkingSetBytes")
        | summarize 
            avg_value = avg(CounterValue),
            max_value = max(CounterValue),
            min_value = min(CounterValue)
            by InstanceName, CounterName
        """.format(hours=hours)
        
        try:
            response = self._client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            container_metrics = {}
            
            if response.tables and response.tables[0].rows:
                for row in response.tables[0].rows:
                    container = row[0]
                    counter = row[1]
                    
                    if container not in container_metrics:
                        container_metrics[container] = {}
                    
                    container_metrics[container][counter] = {
                        "avg": row[2],
                        "max": row[3],
                        "min": row[4],
                    }
            
            return {
                "container_count": len(container_metrics),
                "metrics": container_metrics,
            }
        except Exception as e:
            self.logger.error(f"Error collecting container metrics: {e}")
            return {"error": str(e)}
    
    async def _collect_utilization_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect cluster-wide resource utilization."""
        cpu_query = """
        Perf
        | where TimeGenerated > ago({hours}h)
        | where ObjectName == "K8SNode"
        | where CounterName == "cpuCapacityNanoCores" or CounterName == "cpuUsageNanoCores"
        | summarize 
            capacity = maxif(CounterValue, CounterName == "cpuCapacityNanoCores"),
            usage = avgif(CounterValue, CounterName == "cpuUsageNanoCores")
        """.format(hours=hours)
        
        memory_query = """
        Perf
        | where TimeGenerated > ago({hours}h)
        | where ObjectName == "K8SNode"
        | where CounterName == "memoryCapacityBytes" or CounterName == "memoryWorkingSetBytes"
        | summarize 
            capacity = maxif(CounterValue, CounterName == "memoryCapacityBytes"),
            usage = avgif(CounterValue, CounterName == "memoryWorkingSetBytes")
        """.format(hours=hours)
        
        utilization = {
            "cpu": {"usage_pct": 0, "capacity": 0, "used": 0},
            "memory": {"usage_pct": 0, "capacity_gb": 0, "used_gb": 0},
        }
        
        try:
            # CPU utilization
            response = self._client.query_workspace(
                workspace_id=self.workspace_id,
                query=cpu_query,
                timespan=timedelta(hours=hours)
            )
            
            if response.tables and response.tables[0].rows:
                row = response.tables[0].rows[0]
                capacity = row[0] or 1
                usage = row[1] or 0
                utilization["cpu"] = {
                    "usage_pct": round((usage / capacity) * 100, 2),
                    "capacity": capacity,
                    "used": usage,
                }
            
            # Memory utilization
            response = self._client.query_workspace(
                workspace_id=self.workspace_id,
                query=memory_query,
                timespan=timedelta(hours=hours)
            )
            
            if response.tables and response.tables[0].rows:
                row = response.tables[0].rows[0]
                capacity = row[0] or 1
                usage = row[1] or 0
                utilization["memory"] = {
                    "usage_pct": round((usage / capacity) * 100, 2),
                    "capacity_gb": round(capacity / (1024**3), 2),
                    "used_gb": round(usage / (1024**3), 2),
                }
            
        except Exception as e:
            self.logger.error(f"Error collecting utilization metrics: {e}")
        
        return utilization
    
    def _calculate_summary(self, results: Dict) -> Dict[str, Any]:
        """Calculate summary of AKS metrics."""
        nodes = results.get("nodes", {})
        pods = results.get("pods", {})
        utilization = results.get("utilization", {})
        
        # Determine health status
        node_health = nodes.get("ready_percentage", 0) >= 100
        pod_health = pods.get("failed_pods", 0) == 0
        cpu_health = utilization.get("cpu", {}).get("usage_pct", 0) < 80
        memory_health = utilization.get("memory", {}).get("usage_pct", 0) < 80
        
        issues = []
        if not node_health:
            issues.append("Nodes not ready")
        if not pod_health:
            issues.append(f"{pods.get('failed_pods', 0)} failed pods")
        if not cpu_health:
            issues.append("High CPU utilization")
        if not memory_health:
            issues.append("High memory utilization")
        
        if len(issues) == 0:
            health_status = "healthy"
        elif len(issues) <= 2:
            health_status = "warning"
        else:
            health_status = "critical"
        
        return {
            "total_nodes": nodes.get("total_nodes", 0),
            "ready_nodes": nodes.get("ready_nodes", 0),
            "total_pods": pods.get("total_pods", 0),
            "running_pods": pods.get("running_pods", 0),
            "cpu_utilization_pct": utilization.get("cpu", {}).get("usage_pct", 0),
            "memory_utilization_pct": utilization.get("memory", {}).get("usage_pct", 0),
            "health_status": health_status,
            "issues": issues,
        }
