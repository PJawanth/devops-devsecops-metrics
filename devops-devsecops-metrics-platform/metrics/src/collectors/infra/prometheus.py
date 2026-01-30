"""
Prometheus Collector
Collects metrics from Prometheus using PromQL queries.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import os

import httpx

from ..base import BaseCollector


class PrometheusCollector(BaseCollector):
    """Collector for Prometheus metrics using PromQL."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.enabled = config.get("enabled", False)
        self.url = config.get("url", "http://prometheus:9090")
        self.username = config.get("username")
        self.password = os.environ.get("PROMETHEUS_PASSWORD")
        
        self._client = None
    
    def _get_auth(self) -> Optional[tuple]:
        """Get basic auth credentials if configured."""
        if self.username and self.password:
            return (self.username, self.password)
        return None
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect Prometheus metrics.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            Dictionary containing Prometheus metrics
        """
        if not self.enabled:
            return {
                "enabled": False,
                "message": "Prometheus collection is disabled",
            }
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "period_hours": hours,
            "prometheus_url": self.url,
            "enabled": True,
        }
        
        try:
            async with httpx.AsyncClient(auth=self._get_auth(), timeout=30) as client:
                # Collect CPU metrics
                results["cpu"] = await self._collect_cpu_metrics(client, hours)
                
                # Collect memory metrics
                results["memory"] = await self._collect_memory_metrics(client, hours)
                
                # Collect disk metrics
                results["disk"] = await self._collect_disk_metrics(client, hours)
                
                # Collect network metrics
                results["network"] = await self._collect_network_metrics(client, hours)
                
                # Collect Kubernetes metrics if available
                results["kubernetes"] = await self._collect_kubernetes_metrics(client, hours)
                
                # Collect custom application metrics
                results["application"] = await self._collect_application_metrics(client, hours)
                
            # Calculate summary
            results["summary"] = self._calculate_summary(results)
            
        except Exception as e:
            self.logger.error(f"Error collecting Prometheus metrics: {e}")
            results["error"] = str(e)
        
        return results
    
    async def query(self, query: str, time: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Execute a PromQL instant query.
        
        Args:
            query: PromQL query string
            time: Optional time for the query
            
        Returns:
            Query result
        """
        params = {"query": query}
        if time:
            params["time"] = time.timestamp()
        
        try:
            async with httpx.AsyncClient(auth=self._get_auth(), timeout=30) as client:
                response = await client.get(f"{self.url}/api/v1/query", params=params)
                response.raise_for_status()
                data = response.json()
                
                if data.get("status") == "success":
                    return {
                        "success": True,
                        "data": data.get("data", {}),
                    }
                else:
                    return {
                        "success": False,
                        "error": data.get("error", "Unknown error"),
                    }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def query_range(self, query: str, hours: int = 24, 
                          step: str = "5m") -> Dict[str, Any]:
        """
        Execute a PromQL range query.
        
        Args:
            query: PromQL query string
            hours: Number of hours to look back
            step: Query resolution step
            
        Returns:
            Query result with time series data
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        params = {
            "query": query,
            "start": start_time.timestamp(),
            "end": end_time.timestamp(),
            "step": step,
        }
        
        try:
            async with httpx.AsyncClient(auth=self._get_auth(), timeout=30) as client:
                response = await client.get(f"{self.url}/api/v1/query_range", params=params)
                response.raise_for_status()
                data = response.json()
                
                if data.get("status") == "success":
                    return {
                        "success": True,
                        "data": data.get("data", {}),
                    }
                else:
                    return {
                        "success": False,
                        "error": data.get("error", "Unknown error"),
                    }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _collect_cpu_metrics(self, client: httpx.AsyncClient, hours: int) -> Dict[str, Any]:
        """Collect CPU utilization metrics."""
        queries = {
            "usage_avg": 'avg(rate(node_cpu_seconds_total{mode!="idle"}[5m])) * 100',
            "usage_max": 'max(rate(node_cpu_seconds_total{mode!="idle"}[5m])) * 100',
            "cores_total": 'count(node_cpu_seconds_total{mode="idle"})',
        }
        
        results = {}
        for name, query in queries.items():
            try:
                response = await client.get(
                    f"{self.url}/api/v1/query",
                    params={"query": query}
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success" and data.get("data", {}).get("result"):
                        value = float(data["data"]["result"][0]["value"][1])
                        results[name] = round(value, 2)
            except Exception as e:
                self.logger.warning(f"Error collecting CPU metric {name}: {e}")
        
        return results
    
    async def _collect_memory_metrics(self, client: httpx.AsyncClient, hours: int) -> Dict[str, Any]:
        """Collect memory utilization metrics."""
        queries = {
            "total_bytes": "node_memory_MemTotal_bytes",
            "available_bytes": "node_memory_MemAvailable_bytes",
            "used_bytes": "node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes",
            "usage_pct": "(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100",
        }
        
        results = {}
        for name, query in queries.items():
            try:
                response = await client.get(
                    f"{self.url}/api/v1/query",
                    params={"query": query}
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success" and data.get("data", {}).get("result"):
                        value = float(data["data"]["result"][0]["value"][1])
                        if "bytes" in name:
                            results[name.replace("_bytes", "_gb")] = round(value / (1024**3), 2)
                        else:
                            results[name] = round(value, 2)
            except Exception as e:
                self.logger.warning(f"Error collecting memory metric {name}: {e}")
        
        return results
    
    async def _collect_disk_metrics(self, client: httpx.AsyncClient, hours: int) -> Dict[str, Any]:
        """Collect disk utilization metrics."""
        queries = {
            "total_bytes": 'sum(node_filesystem_size_bytes{fstype!~"tmpfs|overlay"})',
            "available_bytes": 'sum(node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"})',
            "usage_pct": '(1 - sum(node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"}) / sum(node_filesystem_size_bytes{fstype!~"tmpfs|overlay"})) * 100',
        }
        
        results = {}
        for name, query in queries.items():
            try:
                response = await client.get(
                    f"{self.url}/api/v1/query",
                    params={"query": query}
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success" and data.get("data", {}).get("result"):
                        value = float(data["data"]["result"][0]["value"][1])
                        if "bytes" in name:
                            results[name.replace("_bytes", "_gb")] = round(value / (1024**3), 2)
                        else:
                            results[name] = round(value, 2)
            except Exception as e:
                self.logger.warning(f"Error collecting disk metric {name}: {e}")
        
        return results
    
    async def _collect_network_metrics(self, client: httpx.AsyncClient, hours: int) -> Dict[str, Any]:
        """Collect network metrics."""
        queries = {
            "receive_bytes_rate": 'sum(rate(node_network_receive_bytes_total[5m]))',
            "transmit_bytes_rate": 'sum(rate(node_network_transmit_bytes_total[5m]))',
            "receive_errors_rate": 'sum(rate(node_network_receive_errs_total[5m]))',
            "transmit_errors_rate": 'sum(rate(node_network_transmit_errs_total[5m]))',
        }
        
        results = {}
        for name, query in queries.items():
            try:
                response = await client.get(
                    f"{self.url}/api/v1/query",
                    params={"query": query}
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success" and data.get("data", {}).get("result"):
                        value = float(data["data"]["result"][0]["value"][1])
                        if "bytes" in name:
                            results[name.replace("_bytes_rate", "_mbps")] = round(value / (1024**2), 2)
                        else:
                            results[name] = round(value, 4)
            except Exception as e:
                self.logger.warning(f"Error collecting network metric {name}: {e}")
        
        return results
    
    async def _collect_kubernetes_metrics(self, client: httpx.AsyncClient, hours: int) -> Dict[str, Any]:
        """Collect Kubernetes-specific metrics."""
        queries = {
            "pod_count": 'count(kube_pod_info)',
            "running_pods": 'count(kube_pod_status_phase{phase="Running"})',
            "pending_pods": 'count(kube_pod_status_phase{phase="Pending"})',
            "failed_pods": 'count(kube_pod_status_phase{phase="Failed"})',
            "container_restarts": 'sum(increase(kube_pod_container_status_restarts_total[1h]))',
            "deployment_count": 'count(kube_deployment_created)',
            "service_count": 'count(kube_service_info)',
        }
        
        results = {}
        for name, query in queries.items():
            try:
                response = await client.get(
                    f"{self.url}/api/v1/query",
                    params={"query": query}
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success" and data.get("data", {}).get("result"):
                        value = float(data["data"]["result"][0]["value"][1])
                        results[name] = int(value)
            except Exception as e:
                self.logger.debug(f"Kubernetes metric {name} not available: {e}")
        
        return results if results else {"note": "Kubernetes metrics not available"}
    
    async def _collect_application_metrics(self, client: httpx.AsyncClient, hours: int) -> Dict[str, Any]:
        """Collect custom application metrics (http, grpc, etc.)."""
        queries = {
            "http_requests_total": 'sum(rate(http_requests_total[5m]))',
            "http_request_duration_p50": 'histogram_quantile(0.5, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))',
            "http_request_duration_p95": 'histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))',
            "http_request_duration_p99": 'histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))',
        }
        
        results = {}
        for name, query in queries.items():
            try:
                response = await client.get(
                    f"{self.url}/api/v1/query",
                    params={"query": query}
                )
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success" and data.get("data", {}).get("result"):
                        value = float(data["data"]["result"][0]["value"][1])
                        if "duration" in name:
                            results[name + "_ms"] = round(value * 1000, 2)
                        else:
                            results[name] = round(value, 2)
            except Exception as e:
                self.logger.debug(f"Application metric {name} not available: {e}")
        
        return results if results else {"note": "Application metrics not available"}
    
    def _calculate_summary(self, results: Dict) -> Dict[str, Any]:
        """Calculate summary of Prometheus metrics."""
        cpu = results.get("cpu", {})
        memory = results.get("memory", {})
        disk = results.get("disk", {})
        
        # Determine health based on resource utilization
        issues = []
        
        cpu_usage = cpu.get("usage_avg", 0)
        if cpu_usage > 80:
            issues.append(f"High CPU: {cpu_usage}%")
        
        mem_usage = memory.get("usage_pct", 0)
        if mem_usage > 80:
            issues.append(f"High memory: {mem_usage}%")
        
        disk_usage = disk.get("usage_pct", 0)
        if disk_usage > 80:
            issues.append(f"High disk: {disk_usage}%")
        
        if len(issues) == 0:
            health_status = "healthy"
        elif len(issues) == 1:
            health_status = "warning"
        else:
            health_status = "critical"
        
        return {
            "cpu_usage_pct": cpu_usage,
            "memory_usage_pct": mem_usage,
            "disk_usage_pct": disk_usage,
            "health_status": health_status,
            "issues": issues,
        }
