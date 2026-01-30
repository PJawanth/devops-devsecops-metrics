"""
Synthetic Checks Collector
Performs synthetic monitoring checks (ping/endpoint health checks).
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx

from ..base import BaseCollector


class SyntheticChecksCollector(BaseCollector):
    """Collector for synthetic endpoint monitoring."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.synthetic_config = config.get("synthetic", {})
        self.enabled = self.synthetic_config.get("enabled", False)
        self.endpoints = self.synthetic_config.get("endpoints", [])
        self.timeout = self.synthetic_config.get("timeout_seconds", 10)
        self.check_interval = self.synthetic_config.get("check_interval_seconds", 60)
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect synthetic check results.
        
        Args:
            hours: Not used for synthetic checks (they run in real-time)
            
        Returns:
            Dictionary containing check results
        """
        if not self.enabled:
            return {
                "enabled": False,
                "message": "Synthetic checks are disabled",
            }
        
        if not self.endpoints:
            return {
                "enabled": True,
                "message": "No endpoints configured",
                "endpoints": [],
            }
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "enabled": True,
            "endpoint_count": len(self.endpoints),
        }
        
        try:
            # Run checks on all endpoints
            check_results = await self._run_checks()
            results["checks"] = check_results
            
            # Calculate summary
            results["summary"] = self._calculate_summary(check_results)
            
        except Exception as e:
            self.logger.error(f"Error running synthetic checks: {e}")
            results["error"] = str(e)
        
        return results
    
    async def _run_checks(self) -> List[Dict[str, Any]]:
        """Run health checks on all configured endpoints."""
        tasks = []
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for endpoint in self.endpoints:
                task = self._check_endpoint(client, endpoint)
                tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
        
        return [r for r in results if isinstance(r, dict)]
    
    async def _check_endpoint(self, client: httpx.AsyncClient, endpoint: Dict[str, Any]) -> Dict[str, Any]:
        """Check a single endpoint."""
        name = endpoint.get("name", "unknown")
        url = endpoint.get("url")
        method = endpoint.get("method", "GET").upper()
        expected_status = endpoint.get("expected_status", 200)
        expected_content = endpoint.get("expected_content")
        headers = endpoint.get("headers", {})
        
        if not url:
            return {
                "name": name,
                "url": None,
                "success": False,
                "error": "No URL configured",
            }
        
        start_time = time.time()
        
        try:
            if method == "GET":
                response = await client.get(url, headers=headers)
            elif method == "POST":
                body = endpoint.get("body", {})
                response = await client.post(url, headers=headers, json=body)
            elif method == "HEAD":
                response = await client.head(url, headers=headers)
            else:
                response = await client.request(method, url, headers=headers)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            # Check status code
            status_match = response.status_code == expected_status
            
            # Check content if specified
            content_match = True
            if expected_content:
                content_match = expected_content in response.text
            
            success = status_match and content_match
            
            return {
                "name": name,
                "url": url,
                "method": method,
                "success": success,
                "status_code": response.status_code,
                "expected_status": expected_status,
                "status_match": status_match,
                "content_match": content_match,
                "response_time_ms": round(elapsed_ms, 2),
                "response_size_bytes": len(response.content),
                "checked_at": datetime.utcnow().isoformat(),
            }
            
        except httpx.TimeoutException:
            elapsed_ms = (time.time() - start_time) * 1000
            return {
                "name": name,
                "url": url,
                "method": method,
                "success": False,
                "error": "Timeout",
                "response_time_ms": round(elapsed_ms, 2),
                "checked_at": datetime.utcnow().isoformat(),
            }
        except httpx.ConnectError as e:
            elapsed_ms = (time.time() - start_time) * 1000
            return {
                "name": name,
                "url": url,
                "method": method,
                "success": False,
                "error": f"Connection error: {str(e)}",
                "response_time_ms": round(elapsed_ms, 2),
                "checked_at": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            return {
                "name": name,
                "url": url,
                "method": method,
                "success": False,
                "error": str(e),
                "response_time_ms": round(elapsed_ms, 2),
                "checked_at": datetime.utcnow().isoformat(),
            }
    
    def _calculate_summary(self, check_results: List[Dict]) -> Dict[str, Any]:
        """Calculate summary of check results."""
        if not check_results:
            return {
                "total_checks": 0,
                "healthy": 0,
                "unhealthy": 0,
                "availability_pct": 0,
            }
        
        total = len(check_results)
        healthy = len([c for c in check_results if c.get("success")])
        unhealthy = total - healthy
        
        response_times = [c.get("response_time_ms", 0) for c in check_results if c.get("success")]
        
        return {
            "total_checks": total,
            "healthy": healthy,
            "unhealthy": unhealthy,
            "availability_pct": round((healthy / max(total, 1)) * 100, 2),
            "avg_response_time_ms": round(sum(response_times) / max(len(response_times), 1), 2) if response_times else 0,
            "max_response_time_ms": max(response_times) if response_times else 0,
            "min_response_time_ms": min(response_times) if response_times else 0,
            "unhealthy_endpoints": [c.get("name") for c in check_results if not c.get("success")],
            "health_status": "healthy" if unhealthy == 0 else ("degraded" if healthy > unhealthy else "critical"),
        }
    
    async def check_single_endpoint(self, url: str, method: str = "GET", 
                                    expected_status: int = 200) -> Dict[str, Any]:
        """
        Perform a single endpoint check.
        
        Args:
            url: URL to check
            method: HTTP method
            expected_status: Expected status code
            
        Returns:
            Check result dictionary
        """
        endpoint = {
            "name": "ad-hoc-check",
            "url": url,
            "method": method,
            "expected_status": expected_status,
        }
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            return await self._check_endpoint(client, endpoint)
