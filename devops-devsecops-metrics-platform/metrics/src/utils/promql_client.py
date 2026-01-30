"""
PromQL Client Utility
Client for executing PromQL queries against Prometheus.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union
import logging
import aiohttp
import asyncio

logger = logging.getLogger(__name__)


class PromQLClient:
    """Client for executing PromQL queries against Prometheus."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.base_url = config.get("url", "http://localhost:9090")
        self.timeout = config.get("timeout", 30)
        
        # Authentication
        self.auth = None
        if config.get("username") and config.get("password"):
            self.auth = aiohttp.BasicAuth(
                config["username"],
                config["password"]
            )
        
        # Bearer token auth
        self.headers = {}
        if config.get("bearer_token"):
            self.headers["Authorization"] = f"Bearer {config['bearer_token']}"
        
        # Session
        self._session = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create HTTP session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                auth=self.auth,
                headers=self.headers,
                timeout=aiohttp.ClientTimeout(total=self.timeout),
            )
        return self._session
    
    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def query(
        self,
        query: str,
        time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Execute an instant PromQL query.
        
        Args:
            query: PromQL query string
            time: Evaluation timestamp (default: now)
            
        Returns:
            Query results
        """
        try:
            session = await self._get_session()
            
            params = {"query": query}
            if time:
                params["time"] = time.timestamp()
            
            url = f"{self.base_url}/api/v1/query"
            
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data.get("status") == "success":
                    return {
                        "success": True,
                        "result_type": data["data"]["resultType"],
                        "result": self._parse_result(data["data"]["result"]),
                    }
                else:
                    return {
                        "success": False,
                        "error": data.get("error", "Unknown error"),
                        "error_type": data.get("errorType"),
                    }
                    
        except Exception as e:
            logger.error(f"PromQL query error: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    async def query_range(
        self,
        query: str,
        start: datetime,
        end: Optional[datetime] = None,
        step: str = "1m"
    ) -> Dict[str, Any]:
        """
        Execute a range PromQL query.
        
        Args:
            query: PromQL query string
            start: Start time
            end: End time (default: now)
            step: Query resolution step (e.g., "1m", "5m", "1h")
            
        Returns:
            Query results with time series data
        """
        try:
            session = await self._get_session()
            
            if end is None:
                end = datetime.utcnow()
            
            params = {
                "query": query,
                "start": start.timestamp(),
                "end": end.timestamp(),
                "step": step,
            }
            
            url = f"{self.base_url}/api/v1/query_range"
            
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data.get("status") == "success":
                    return {
                        "success": True,
                        "result_type": data["data"]["resultType"],
                        "result": self._parse_range_result(data["data"]["result"]),
                    }
                else:
                    return {
                        "success": False,
                        "error": data.get("error", "Unknown error"),
                    }
                    
        except Exception as e:
            logger.error(f"PromQL range query error: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _parse_result(self, result: List[Dict]) -> List[Dict[str, Any]]:
        """Parse instant query result."""
        parsed = []
        
        for item in result:
            metric = item.get("metric", {})
            value = item.get("value", [])
            
            parsed.append({
                "labels": metric,
                "timestamp": value[0] if len(value) > 0 else None,
                "value": float(value[1]) if len(value) > 1 else None,
            })
        
        return parsed
    
    def _parse_range_result(self, result: List[Dict]) -> List[Dict[str, Any]]:
        """Parse range query result."""
        parsed = []
        
        for item in result:
            metric = item.get("metric", {})
            values = item.get("values", [])
            
            data_points = [
                {
                    "timestamp": v[0],
                    "datetime": datetime.fromtimestamp(v[0]).isoformat(),
                    "value": float(v[1]),
                }
                for v in values
            ]
            
            parsed.append({
                "labels": metric,
                "values": data_points,
            })
        
        return parsed
    
    async def get_series(
        self,
        match: List[str],
        start: datetime,
        end: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get time series matching label selectors.
        
        Args:
            match: List of label matcher expressions
            start: Start time
            end: End time (default: now)
            
        Returns:
            Matching series
        """
        try:
            session = await self._get_session()
            
            if end is None:
                end = datetime.utcnow()
            
            params = {
                "match[]": match,
                "start": start.timestamp(),
                "end": end.timestamp(),
            }
            
            url = f"{self.base_url}/api/v1/series"
            
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data.get("status") == "success":
                    return {
                        "success": True,
                        "series": data["data"],
                    }
                else:
                    return {
                        "success": False,
                        "error": data.get("error"),
                    }
                    
        except Exception as e:
            logger.error(f"PromQL series query error: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_labels(self, label: Optional[str] = None) -> Dict[str, Any]:
        """
        Get all label names or values for a specific label.
        
        Args:
            label: Optional label name to get values for
            
        Returns:
            Label names or values
        """
        try:
            session = await self._get_session()
            
            if label:
                url = f"{self.base_url}/api/v1/label/{label}/values"
            else:
                url = f"{self.base_url}/api/v1/labels"
            
            async with session.get(url) as response:
                data = await response.json()
                
                if data.get("status") == "success":
                    return {
                        "success": True,
                        "data": data["data"],
                    }
                else:
                    return {
                        "success": False,
                        "error": data.get("error"),
                    }
                    
        except Exception as e:
            logger.error(f"PromQL labels query error: {e}")
            return {"success": False, "error": str(e)}
    
    async def check_health(self) -> Dict[str, Any]:
        """
        Check Prometheus health status.
        
        Returns:
            Health status
        """
        try:
            session = await self._get_session()
            
            # Check ready endpoint
            async with session.get(f"{self.base_url}/-/ready") as response:
                ready = response.status == 200
            
            # Check healthy endpoint
            async with session.get(f"{self.base_url}/-/healthy") as response:
                healthy = response.status == 200
            
            return {
                "success": True,
                "ready": ready,
                "healthy": healthy,
                "url": self.base_url,
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "url": self.base_url,
            }
    
    # Common metric query helpers
    
    async def get_cpu_usage(
        self,
        namespace: Optional[str] = None,
        duration: str = "5m"
    ) -> Dict[str, Any]:
        """Get CPU usage metrics."""
        query = f'avg(rate(container_cpu_usage_seconds_total[{duration}])) by (namespace, pod)'
        
        if namespace:
            query = f'avg(rate(container_cpu_usage_seconds_total{{namespace="{namespace}"}}[{duration}])) by (pod)'
        
        return await self.query(query)
    
    async def get_memory_usage(
        self,
        namespace: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get memory usage metrics."""
        query = 'container_memory_working_set_bytes'
        
        if namespace:
            query = f'container_memory_working_set_bytes{{namespace="{namespace}"}}'
        
        query = f'sum({query}) by (namespace, pod)'
        
        return await self.query(query)
    
    async def get_disk_usage(self) -> Dict[str, Any]:
        """Get disk usage metrics."""
        query = '''
        (
            sum(node_filesystem_size_bytes{mountpoint="/"}) - 
            sum(node_filesystem_avail_bytes{mountpoint="/"})
        ) / sum(node_filesystem_size_bytes{mountpoint="/"}) * 100
        '''
        
        return await self.query(query)
    
    async def get_network_io(
        self,
        duration: str = "5m"
    ) -> Dict[str, Any]:
        """Get network I/O metrics."""
        receive_query = f'sum(rate(container_network_receive_bytes_total[{duration}])) by (namespace)'
        transmit_query = f'sum(rate(container_network_transmit_bytes_total[{duration}])) by (namespace)'
        
        receive = await self.query(receive_query)
        transmit = await self.query(transmit_query)
        
        return {
            "receive": receive,
            "transmit": transmit,
        }
    
    async def get_pod_restart_count(
        self,
        namespace: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get pod restart counts."""
        query = 'kube_pod_container_status_restarts_total'
        
        if namespace:
            query = f'kube_pod_container_status_restarts_total{{namespace="{namespace}"}}'
        
        return await self.query(query)
    
    async def get_request_rate(
        self,
        service: Optional[str] = None,
        duration: str = "5m"
    ) -> Dict[str, Any]:
        """Get HTTP request rate."""
        query = f'sum(rate(http_requests_total[{duration}])) by (service, method, status)'
        
        if service:
            query = f'sum(rate(http_requests_total{{service="{service}"}}[{duration}])) by (method, status)'
        
        return await self.query(query)
    
    async def get_request_latency(
        self,
        service: Optional[str] = None,
        percentile: float = 0.95
    ) -> Dict[str, Any]:
        """Get HTTP request latency percentile."""
        query = f'histogram_quantile({percentile}, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, service))'
        
        if service:
            query = f'histogram_quantile({percentile}, sum(rate(http_request_duration_seconds_bucket{{service="{service}"}}[5m])) by (le))'
        
        return await self.query(query)


# Synchronous wrapper for non-async contexts
class SyncPromQLClient:
    """Synchronous wrapper for PromQLClient."""
    
    def __init__(self, config: Dict[str, Any]):
        self._async_client = PromQLClient(config)
    
    def _run(self, coro):
        """Run async coroutine synchronously."""
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()
    
    def query(self, query: str, time: Optional[datetime] = None) -> Dict[str, Any]:
        return self._run(self._async_client.query(query, time))
    
    def query_range(
        self,
        query: str,
        start: datetime,
        end: Optional[datetime] = None,
        step: str = "1m"
    ) -> Dict[str, Any]:
        return self._run(self._async_client.query_range(query, start, end, step))
    
    def check_health(self) -> Dict[str, Any]:
        return self._run(self._async_client.check_health())
    
    def get_cpu_usage(self, namespace: Optional[str] = None) -> Dict[str, Any]:
        return self._run(self._async_client.get_cpu_usage(namespace))
    
    def get_memory_usage(self, namespace: Optional[str] = None) -> Dict[str, Any]:
        return self._run(self._async_client.get_memory_usage(namespace))
    
    def close(self):
        self._run(self._async_client.close())
