"""
KQL Client Utility
Client for executing Kusto Query Language (KQL) queries against Azure Monitor.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union
import logging

logger = logging.getLogger(__name__)


class KQLClient:
    """Client for executing KQL queries against Azure Monitor / Log Analytics."""
    
    def __init__(self, config: Dict[str, Any], auth_manager=None):
        self.config = config
        self.auth_manager = auth_manager
        
        # Workspace configuration
        self.workspace_id = config.get("workspace_id")
        self.resource_id = config.get("resource_id")  # For resource-centric queries
        
        # Query defaults
        self.default_timespan = config.get("default_timespan_hours", 24)
        self.max_results = config.get("max_results", 10000)
        
        # Client
        self._client = None
    
    def _get_client(self):
        """Get or create the Log Analytics client."""
        if self._client is not None:
            return self._client
        
        try:
            from azure.monitor.query import LogsQueryClient
            
            if self.auth_manager:
                credential = self.auth_manager.get_credential()
            else:
                from azure.identity import DefaultAzureCredential
                credential = DefaultAzureCredential()
            
            self._client = LogsQueryClient(credential=credential)
            return self._client
            
        except ImportError:
            raise RuntimeError("Please install azure-monitor-query")
    
    def query(
        self,
        query: str,
        timespan: Optional[Union[timedelta, tuple]] = None,
        workspace_id: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Execute a KQL query.
        
        Args:
            query: KQL query string
            timespan: Query time range (timedelta or (start, end) tuple)
            workspace_id: Optional workspace ID override
            **kwargs: Additional query parameters
            
        Returns:
            Query results
        """
        try:
            from azure.monitor.query import LogsQueryStatus
            
            client = self._get_client()
            ws_id = workspace_id or self.workspace_id
            
            if not ws_id:
                raise ValueError("Workspace ID not configured")
            
            # Default timespan
            if timespan is None:
                timespan = timedelta(hours=self.default_timespan)
            
            # Execute query
            response = client.query_workspace(
                workspace_id=ws_id,
                query=query,
                timespan=timespan,
                **kwargs
            )
            
            # Process response
            if response.status == LogsQueryStatus.SUCCESS:
                tables = []
                for table in response.tables:
                    columns = [col.name for col in table.columns]
                    rows = [dict(zip(columns, row)) for row in table.rows]
                    tables.append({
                        "columns": columns,
                        "rows": rows,
                        "row_count": len(rows),
                    })
                
                return {
                    "success": True,
                    "tables": tables,
                    "total_rows": sum(t["row_count"] for t in tables),
                }
            else:
                return {
                    "success": False,
                    "status": str(response.status),
                    "error": response.partial_error if hasattr(response, 'partial_error') else None,
                }
                
        except Exception as e:
            logger.error(f"KQL query error: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def query_resource(
        self,
        query: str,
        resource_id: Optional[str] = None,
        timespan: Optional[Union[timedelta, tuple]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Execute a resource-centric KQL query.
        
        Args:
            query: KQL query string
            resource_id: Azure resource ID
            timespan: Query time range
            **kwargs: Additional query parameters
            
        Returns:
            Query results
        """
        try:
            from azure.monitor.query import LogsQueryStatus
            
            client = self._get_client()
            res_id = resource_id or self.resource_id
            
            if not res_id:
                raise ValueError("Resource ID not configured")
            
            if timespan is None:
                timespan = timedelta(hours=self.default_timespan)
            
            response = client.query_resource(
                resource_id=res_id,
                query=query,
                timespan=timespan,
                **kwargs
            )
            
            if response.status == LogsQueryStatus.SUCCESS:
                tables = []
                for table in response.tables:
                    columns = [col.name for col in table.columns]
                    rows = [dict(zip(columns, row)) for row in table.rows]
                    tables.append({
                        "columns": columns,
                        "rows": rows,
                        "row_count": len(rows),
                    })
                
                return {
                    "success": True,
                    "tables": tables,
                    "total_rows": sum(t["row_count"] for t in tables),
                }
            else:
                return {
                    "success": False,
                    "status": str(response.status),
                }
                
        except Exception as e:
            logger.error(f"KQL resource query error: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def query_batch(
        self,
        queries: List[Dict[str, Any]],
        workspace_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute multiple KQL queries in a batch.
        
        Args:
            queries: List of query specifications
                     [{"id": "query1", "query": "...", "timespan": ...}, ...]
            workspace_id: Optional workspace ID override
            
        Returns:
            List of query results
        """
        try:
            from azure.monitor.query import LogsQueryStatus, LogsBatchQuery
            
            client = self._get_client()
            ws_id = workspace_id or self.workspace_id
            
            if not ws_id:
                raise ValueError("Workspace ID not configured")
            
            # Prepare batch
            batch = []
            for q in queries:
                batch.append(LogsBatchQuery(
                    workspace_id=ws_id,
                    query=q["query"],
                    timespan=q.get("timespan", timedelta(hours=self.default_timespan)),
                ))
            
            # Execute batch
            responses = client.query_batch(batch)
            
            results = []
            for i, response in enumerate(responses):
                query_id = queries[i].get("id", f"query_{i}")
                
                if response.status == LogsQueryStatus.SUCCESS:
                    tables = []
                    for table in response.tables:
                        columns = [col.name for col in table.columns]
                        rows = [dict(zip(columns, row)) for row in table.rows]
                        tables.append({
                            "columns": columns,
                            "rows": rows,
                        })
                    
                    results.append({
                        "id": query_id,
                        "success": True,
                        "tables": tables,
                    })
                else:
                    results.append({
                        "id": query_id,
                        "success": False,
                        "status": str(response.status),
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"KQL batch query error: {e}")
            return [{"success": False, "error": str(e)}]
    
    # Common query helpers
    
    def get_request_metrics(
        self,
        timespan: Optional[timedelta] = None,
        app_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get Application Insights request metrics."""
        query = """
        requests
        | where timestamp > ago(24h)
        | summarize 
            total_requests = count(),
            failed_requests = countif(success == false),
            avg_duration_ms = avg(duration),
            p50_duration = percentile(duration, 50),
            p95_duration = percentile(duration, 95),
            p99_duration = percentile(duration, 99)
        """
        
        if app_name:
            query = query.replace("where timestamp", f"where cloud_RoleName == '{app_name}' and timestamp")
        
        return self.query(query, timespan)
    
    def get_exception_metrics(
        self,
        timespan: Optional[timedelta] = None
    ) -> Dict[str, Any]:
        """Get Application Insights exception metrics."""
        query = """
        exceptions
        | where timestamp > ago(24h)
        | summarize 
            total_exceptions = count(),
            by_type = count() by type
        | order by total_exceptions desc
        """
        
        return self.query(query, timespan)
    
    def get_availability_results(
        self,
        timespan: Optional[timedelta] = None
    ) -> Dict[str, Any]:
        """Get Application Insights availability test results."""
        query = """
        availabilityResults
        | where timestamp > ago(24h)
        | summarize 
            total_tests = count(),
            successful = countif(success == true),
            failed = countif(success == false),
            avg_duration_ms = avg(duration)
            by name
        | extend availability_pct = (successful * 100.0) / total_tests
        """
        
        return self.query(query, timespan)
    
    def get_dependency_metrics(
        self,
        timespan: Optional[timedelta] = None
    ) -> Dict[str, Any]:
        """Get Application Insights dependency metrics."""
        query = """
        dependencies
        | where timestamp > ago(24h)
        | summarize 
            total_calls = count(),
            failed_calls = countif(success == false),
            avg_duration_ms = avg(duration),
            p95_duration = percentile(duration, 95)
            by target, type
        | extend failure_rate = (failed_calls * 100.0) / total_calls
        | order by total_calls desc
        """
        
        return self.query(query, timespan)
    
    def get_error_logs(
        self,
        timespan: Optional[timedelta] = None,
        limit: int = 100
    ) -> Dict[str, Any]:
        """Get error-level logs from traces."""
        query = f"""
        traces
        | where timestamp > ago(24h)
        | where severityLevel >= 3
        | project timestamp, message, severityLevel, customDimensions
        | order by timestamp desc
        | take {limit}
        """
        
        return self.query(query, timespan)
    
    def get_container_logs(
        self,
        container_name: Optional[str] = None,
        timespan: Optional[timedelta] = None,
        limit: int = 100
    ) -> Dict[str, Any]:
        """Get container logs from AKS."""
        query = f"""
        ContainerLog
        | where TimeGenerated > ago(24h)
        """
        
        if container_name:
            query += f"\n| where ContainerName == '{container_name}'"
        
        query += f"""
        | project TimeGenerated, ContainerName, LogEntry
        | order by TimeGenerated desc
        | take {limit}
        """
        
        return self.query(query, timespan)
