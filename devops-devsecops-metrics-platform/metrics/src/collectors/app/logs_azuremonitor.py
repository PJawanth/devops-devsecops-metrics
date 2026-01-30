"""
Azure Monitor Logs Collector
Collects logs and executes KQL queries against Azure Monitor Log Analytics.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..base import BaseCollector


class AzureMonitorLogsCollector(BaseCollector):
    """Collector for Azure Monitor Logs using KQL queries."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.monitor_config = config.get("monitor", {})
        self.workspace_id = self.monitor_config.get("workspace_id") or self.monitor_config.get("log_analytics_workspace")
        
        self._client = None
    
    async def _get_client(self):
        """Initialize Azure Log Analytics client lazily."""
        if self._client is None:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.monitor.query import LogsQueryClient
                
                credential = DefaultAzureCredential()
                self._client = LogsQueryClient(credential)
            except Exception as e:
                self.logger.error(f"Failed to initialize Log Analytics client: {e}")
                raise
        
        return self._client
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect logs and metrics from Azure Monitor.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            Dictionary containing log metrics and insights
        """
        if not self.workspace_id:
            return {"error": "No workspace ID configured", "logs": {}}
        
        try:
            await self._get_client()
        except Exception as e:
            return {"error": str(e), "logs": {}}
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "period_hours": hours,
            "workspace_id": self.workspace_id,
        }
        
        try:
            # Collect error logs
            results["error_logs"] = await self._collect_error_logs(hours)
            
            # Collect warning logs
            results["warning_logs"] = await self._collect_warning_logs(hours)
            
            # Collect custom metrics from logs
            results["custom_metrics"] = await self._collect_custom_metrics(hours)
            
            # Collect container logs if available
            results["container_logs"] = await self._collect_container_logs(hours)
            
            # Collect security logs
            results["security_logs"] = await self._collect_security_logs(hours)
            
            # Calculate summary
            results["summary"] = self._calculate_summary(results)
            
        except Exception as e:
            self.logger.error(f"Error collecting Azure Monitor logs: {e}")
            results["error"] = str(e)
        
        return results
    
    async def execute_query(self, query: str, hours: int = 24) -> Dict[str, Any]:
        """
        Execute a custom KQL query.
        
        Args:
            query: KQL query string
            hours: Time range in hours
            
        Returns:
            Query results
        """
        try:
            client = await self._get_client()
            response = client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            results = []
            if response.tables:
                for table in response.tables:
                    columns = [col.name for col in table.columns]
                    for row in table.rows:
                        results.append(dict(zip(columns, row)))
            
            return {
                "success": True,
                "row_count": len(results),
                "results": results,
            }
        except Exception as e:
            self.logger.error(f"Error executing query: {e}")
            return {"success": False, "error": str(e)}
    
    async def _collect_error_logs(self, hours: int) -> Dict[str, Any]:
        """Collect error log summary."""
        query = """
        union withsource=TableName *
        | where TimeGenerated > ago({hours}h)
        | where Level == "Error" or severityLevel >= 3 or LogLevel == "Error"
        | summarize 
            error_count = count(),
            unique_errors = dcount(coalesce(Message, message, _RawData))
            by TableName
        | order by error_count desc
        """.format(hours=hours)
        
        result = await self.execute_query(query, hours)
        
        if result.get("success"):
            total_errors = sum(r.get("error_count", 0) for r in result.get("results", []))
            return {
                "total_errors": total_errors,
                "by_table": result.get("results", []),
                "errors_per_hour": total_errors / max(hours, 1),
            }
        
        return {"error": result.get("error", "Unknown error")}
    
    async def _collect_warning_logs(self, hours: int) -> Dict[str, Any]:
        """Collect warning log summary."""
        query = """
        union withsource=TableName *
        | where TimeGenerated > ago({hours}h)
        | where Level == "Warning" or severityLevel == 2 or LogLevel == "Warning"
        | summarize 
            warning_count = count()
            by TableName
        | order by warning_count desc
        """.format(hours=hours)
        
        result = await self.execute_query(query, hours)
        
        if result.get("success"):
            total_warnings = sum(r.get("warning_count", 0) for r in result.get("results", []))
            return {
                "total_warnings": total_warnings,
                "by_table": result.get("results", []),
                "warnings_per_hour": total_warnings / max(hours, 1),
            }
        
        return {"error": result.get("error", "Unknown error")}
    
    async def _collect_custom_metrics(self, hours: int) -> Dict[str, Any]:
        """Collect custom metrics from logs."""
        query = """
        customMetrics
        | where timestamp > ago({hours}h)
        | summarize 
            avg_value = avg(value),
            min_value = min(value),
            max_value = max(value),
            count = count()
            by name
        | order by count desc
        | take 50
        """.format(hours=hours)
        
        result = await self.execute_query(query, hours)
        
        if result.get("success"):
            return {
                "metrics": result.get("results", []),
                "metric_count": len(result.get("results", [])),
            }
        
        return {"metrics": [], "metric_count": 0}
    
    async def _collect_container_logs(self, hours: int) -> Dict[str, Any]:
        """Collect container insights logs."""
        query = """
        ContainerLog
        | where TimeGenerated > ago({hours}h)
        | summarize 
            log_count = count(),
            error_count = countif(LogEntrySource == "stderr"),
            stdout_count = countif(LogEntrySource == "stdout")
            by ContainerID, Name
        | order by log_count desc
        | take 20
        """.format(hours=hours)
        
        result = await self.execute_query(query, hours)
        
        if result.get("success"):
            return {
                "containers": result.get("results", []),
                "container_count": len(result.get("results", [])),
                "total_logs": sum(r.get("log_count", 0) for r in result.get("results", [])),
            }
        
        # Container logs table might not exist
        return {"containers": [], "container_count": 0, "note": "Container logs not available"}
    
    async def _collect_security_logs(self, hours: int) -> Dict[str, Any]:
        """Collect security-related logs."""
        query = """
        SecurityEvent
        | where TimeGenerated > ago({hours}h)
        | summarize 
            event_count = count()
            by EventID, Activity
        | order by event_count desc
        | take 20
        """.format(hours=hours)
        
        result = await self.execute_query(query, hours)
        
        if result.get("success"):
            return {
                "events": result.get("results", []),
                "event_types": len(result.get("results", [])),
                "total_events": sum(r.get("event_count", 0) for r in result.get("results", [])),
            }
        
        # Security logs might not exist
        return {"events": [], "event_types": 0, "note": "Security logs not available"}
    
    def _calculate_summary(self, results: Dict) -> Dict[str, Any]:
        """Calculate summary of log metrics."""
        error_logs = results.get("error_logs", {})
        warning_logs = results.get("warning_logs", {})
        
        return {
            "total_errors": error_logs.get("total_errors", 0),
            "total_warnings": warning_logs.get("total_warnings", 0),
            "errors_per_hour": error_logs.get("errors_per_hour", 0),
            "warnings_per_hour": warning_logs.get("warnings_per_hour", 0),
            "health_status": self._determine_health(
                error_logs.get("errors_per_hour", 0),
                warning_logs.get("warnings_per_hour", 0)
            ),
        }
    
    def _determine_health(self, errors_per_hour: float, warnings_per_hour: float) -> str:
        """Determine log health status."""
        if errors_per_hour < 1 and warnings_per_hour < 10:
            return "healthy"
        elif errors_per_hour < 10 and warnings_per_hour < 50:
            return "warning"
        elif errors_per_hour < 50:
            return "degraded"
        else:
            return "critical"
