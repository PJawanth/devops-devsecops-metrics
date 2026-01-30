"""
Azure Application Insights Collector
Collects APM metrics (request rate, errors, latency) from Azure Application Insights.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..base import BaseCollector


class AppInsightsCollector(BaseCollector):
    """Collector for Azure Application Insights metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.app_insights_config = config.get("app_insights", {})
        self.app_id = self.app_insights_config.get("app_id")
        self.workspace_id = self.app_insights_config.get("workspace_id")
        
        self._client = None
        self._metrics_client = None
    
    async def _get_clients(self):
        """Initialize Azure clients lazily."""
        if self._client is None:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.monitor.query import MetricsQueryClient, LogsQueryClient
                
                credential = DefaultAzureCredential()
                self._metrics_client = MetricsQueryClient(credential)
                self._client = LogsQueryClient(credential)
            except Exception as e:
                self.logger.error(f"Failed to initialize Azure clients: {e}")
                raise
        
        return self._client, self._metrics_client
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect Application Insights metrics.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            Dictionary containing APM metrics
        """
        if not self.workspace_id:
            return {"error": "No workspace ID configured", "metrics": {}}
        
        try:
            logs_client, metrics_client = await self._get_clients()
        except Exception as e:
            return {"error": str(e), "metrics": {}}
        
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "period_hours": hours,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
        }
        
        try:
            # Collect request metrics
            results["requests"] = await self._collect_request_metrics(hours)
            
            # Collect error metrics
            results["errors"] = await self._collect_error_metrics(hours)
            
            # Collect latency metrics
            results["latency"] = await self._collect_latency_metrics(hours)
            
            # Collect dependency metrics
            results["dependencies"] = await self._collect_dependency_metrics(hours)
            
            # Collect availability metrics
            results["availability"] = await self._collect_availability_metrics(hours)
            
            # Calculate summary
            results["summary"] = self._calculate_summary(results)
            
        except Exception as e:
            self.logger.error(f"Error collecting App Insights metrics: {e}")
            results["error"] = str(e)
        
        return results
    
    async def _collect_request_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect request rate and volume metrics."""
        query = """
        requests
        | where timestamp > ago({hours}h)
        | summarize 
            total_requests = count(),
            successful_requests = countif(success == true),
            failed_requests = countif(success == false),
            avg_duration_ms = avg(duration),
            p50_duration_ms = percentile(duration, 50),
            p95_duration_ms = percentile(duration, 95),
            p99_duration_ms = percentile(duration, 99),
            max_duration_ms = max(duration)
        """.format(hours=hours)
        
        try:
            logs_client, _ = await self._get_clients()
            response = logs_client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            if response.tables and response.tables[0].rows:
                row = response.tables[0].rows[0]
                columns = [col.name for col in response.tables[0].columns]
                data = dict(zip(columns, row))
                
                return {
                    "total": data.get("total_requests", 0),
                    "successful": data.get("successful_requests", 0),
                    "failed": data.get("failed_requests", 0),
                    "success_rate": (data.get("successful_requests", 0) / max(data.get("total_requests", 1), 1)) * 100,
                    "requests_per_minute": data.get("total_requests", 0) / (hours * 60),
                    "latency": {
                        "avg_ms": data.get("avg_duration_ms", 0),
                        "p50_ms": data.get("p50_duration_ms", 0),
                        "p95_ms": data.get("p95_duration_ms", 0),
                        "p99_ms": data.get("p99_duration_ms", 0),
                        "max_ms": data.get("max_duration_ms", 0),
                    }
                }
        except Exception as e:
            self.logger.error(f"Error collecting request metrics: {e}")
        
        return {"error": "Failed to collect request metrics"}
    
    async def _collect_error_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect error rate and exception metrics."""
        query = """
        exceptions
        | where timestamp > ago({hours}h)
        | summarize 
            total_exceptions = count(),
            unique_exceptions = dcount(type),
            by_type = count() by type
        """.format(hours=hours)
        
        try:
            logs_client, _ = await self._get_clients()
            response = logs_client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            exceptions_by_type = {}
            total_exceptions = 0
            
            if response.tables:
                for table in response.tables:
                    for row in table.rows:
                        if len(row) >= 2:
                            exc_type = row[0]
                            count = row[1]
                            exceptions_by_type[exc_type] = count
                            total_exceptions += count
            
            return {
                "total_exceptions": total_exceptions,
                "unique_exception_types": len(exceptions_by_type),
                "by_type": exceptions_by_type,
                "exceptions_per_hour": total_exceptions / max(hours, 1),
            }
        except Exception as e:
            self.logger.error(f"Error collecting error metrics: {e}")
        
        return {"error": "Failed to collect error metrics"}
    
    async def _collect_latency_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect detailed latency metrics with time series."""
        query = """
        requests
        | where timestamp > ago({hours}h)
        | summarize 
            p50 = percentile(duration, 50),
            p90 = percentile(duration, 90),
            p95 = percentile(duration, 95),
            p99 = percentile(duration, 99),
            avg_duration = avg(duration),
            count = count()
            by bin(timestamp, 1h)
        | order by timestamp asc
        """.format(hours=hours)
        
        try:
            logs_client, _ = await self._get_clients()
            response = logs_client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            time_series = []
            if response.tables and response.tables[0].rows:
                for row in response.tables[0].rows:
                    time_series.append({
                        "timestamp": row[0].isoformat() if hasattr(row[0], 'isoformat') else str(row[0]),
                        "p50_ms": row[1],
                        "p90_ms": row[2],
                        "p95_ms": row[3],
                        "p99_ms": row[4],
                        "avg_ms": row[5],
                        "request_count": row[6],
                    })
            
            return {
                "time_series": time_series,
                "aggregated": self._aggregate_latency(time_series),
            }
        except Exception as e:
            self.logger.error(f"Error collecting latency metrics: {e}")
        
        return {"error": "Failed to collect latency metrics"}
    
    async def _collect_dependency_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect external dependency metrics."""
        query = """
        dependencies
        | where timestamp > ago({hours}h)
        | summarize 
            total_calls = count(),
            failed_calls = countif(success == false),
            avg_duration_ms = avg(duration),
            p95_duration_ms = percentile(duration, 95)
            by target, type
        | order by total_calls desc
        | take 20
        """.format(hours=hours)
        
        try:
            logs_client, _ = await self._get_clients()
            response = logs_client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            dependencies = []
            if response.tables and response.tables[0].rows:
                for row in response.tables[0].rows:
                    dependencies.append({
                        "target": row[0],
                        "type": row[1],
                        "total_calls": row[2],
                        "failed_calls": row[3],
                        "failure_rate": (row[3] / max(row[2], 1)) * 100,
                        "avg_duration_ms": row[4],
                        "p95_duration_ms": row[5],
                    })
            
            return {
                "dependencies": dependencies,
                "total_dependency_calls": sum(d["total_calls"] for d in dependencies),
                "total_failures": sum(d["failed_calls"] for d in dependencies),
            }
        except Exception as e:
            self.logger.error(f"Error collecting dependency metrics: {e}")
        
        return {"error": "Failed to collect dependency metrics"}
    
    async def _collect_availability_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect availability test results."""
        query = """
        availabilityResults
        | where timestamp > ago({hours}h)
        | summarize 
            total_tests = count(),
            successful_tests = countif(success == true),
            failed_tests = countif(success == false),
            avg_duration_ms = avg(duration)
            by name, location
        """.format(hours=hours)
        
        try:
            logs_client, _ = await self._get_clients()
            response = logs_client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            tests = []
            if response.tables and response.tables[0].rows:
                for row in response.tables[0].rows:
                    tests.append({
                        "name": row[0],
                        "location": row[1],
                        "total": row[2],
                        "successful": row[3],
                        "failed": row[4],
                        "availability_pct": (row[3] / max(row[2], 1)) * 100,
                        "avg_duration_ms": row[5],
                    })
            
            total = sum(t["total"] for t in tests)
            successful = sum(t["successful"] for t in tests)
            
            return {
                "tests": tests,
                "overall_availability": (successful / max(total, 1)) * 100,
                "total_tests": total,
                "successful_tests": successful,
            }
        except Exception as e:
            self.logger.error(f"Error collecting availability metrics: {e}")
        
        return {"error": "Failed to collect availability metrics"}
    
    def _aggregate_latency(self, time_series: List[Dict]) -> Dict[str, float]:
        """Aggregate latency time series data."""
        if not time_series:
            return {}
        
        return {
            "avg_p50_ms": sum(t.get("p50_ms", 0) for t in time_series) / len(time_series),
            "avg_p95_ms": sum(t.get("p95_ms", 0) for t in time_series) / len(time_series),
            "avg_p99_ms": sum(t.get("p99_ms", 0) for t in time_series) / len(time_series),
            "max_p99_ms": max(t.get("p99_ms", 0) for t in time_series),
            "total_requests": sum(t.get("request_count", 0) for t in time_series),
        }
    
    def _calculate_summary(self, results: Dict) -> Dict[str, Any]:
        """Calculate summary metrics."""
        requests = results.get("requests", {})
        errors = results.get("errors", {})
        availability = results.get("availability", {})
        
        total_requests = requests.get("total", 0)
        failed_requests = requests.get("failed", 0)
        total_exceptions = errors.get("total_exceptions", 0)
        
        error_rate = ((failed_requests + total_exceptions) / max(total_requests, 1)) * 100
        
        return {
            "request_volume": total_requests,
            "error_rate_pct": round(error_rate, 4),
            "availability_pct": round(availability.get("overall_availability", 0), 4),
            "avg_latency_ms": requests.get("latency", {}).get("avg_ms", 0),
            "p95_latency_ms": requests.get("latency", {}).get("p95_ms", 0),
            "p99_latency_ms": requests.get("latency", {}).get("p99_ms", 0),
            "health_status": self._determine_health_status(error_rate, availability.get("overall_availability", 0)),
        }
    
    def _determine_health_status(self, error_rate: float, availability: float) -> str:
        """Determine overall health status."""
        if availability >= 99.9 and error_rate < 0.1:
            return "healthy"
        elif availability >= 99.5 and error_rate < 1:
            return "degraded"
        elif availability >= 99.0 and error_rate < 5:
            return "warning"
        else:
            return "critical"
