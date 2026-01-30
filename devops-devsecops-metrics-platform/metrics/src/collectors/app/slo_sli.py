"""
SLO/SLI Collector
Collects and calculates Service Level Indicators from various metrics sources.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..base import BaseCollector


class SLOSLICollector(BaseCollector):
    """Collector for Service Level Objectives and Indicators."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.slo_config = config.get("slo", {})
        self.app_insights_config = config.get("app_insights", {})
        self.workspace_id = self.app_insights_config.get("workspace_id")
        
        # Default SLO targets
        self.default_slos = self.slo_config.get("defaults", {
            "availability": 99.9,
            "latency_p95_ms": 500,
            "latency_p99_ms": 1000,
            "error_rate": 0.1,
        })
        
        # Error budget configuration
        self.error_budget_config = self.slo_config.get("error_budget", {
            "window_days": 30,
            "fast_burn_threshold": 14.4,
            "slow_burn_threshold": 6,
        })
        
        self._client = None
    
    async def _get_client(self):
        """Initialize Azure client lazily."""
        if self._client is None:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.monitor.query import LogsQueryClient
                
                credential = DefaultAzureCredential()
                self._client = LogsQueryClient(credential)
            except Exception as e:
                self.logger.error(f"Failed to initialize Azure client: {e}")
                raise
        
        return self._client
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect SLI metrics and calculate SLO compliance.
        
        Args:
            hours: Number of hours to collect metrics for
            
        Returns:
            Dictionary containing SLI/SLO metrics
        """
        if not self.workspace_id:
            return {"error": "No workspace ID configured"}
        
        try:
            await self._get_client()
        except Exception as e:
            return {"error": str(e)}
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "period_hours": hours,
            "slo_targets": self.default_slos,
        }
        
        try:
            # Collect availability SLI
            results["availability"] = await self._collect_availability_sli(hours)
            
            # Collect latency SLI
            results["latency"] = await self._collect_latency_sli(hours)
            
            # Collect error rate SLI
            results["error_rate"] = await self._collect_error_rate_sli(hours)
            
            # Collect throughput SLI
            results["throughput"] = await self._collect_throughput_sli(hours)
            
            # Calculate SLO compliance
            results["slo_compliance"] = self._calculate_slo_compliance(results)
            
            # Calculate error budget
            results["error_budget"] = await self._calculate_error_budget()
            
            # Calculate burn rate
            results["burn_rate"] = self._calculate_burn_rate(results)
            
        except Exception as e:
            self.logger.error(f"Error collecting SLI metrics: {e}")
            results["error"] = str(e)
        
        return results
    
    async def _collect_availability_sli(self, hours: int) -> Dict[str, Any]:
        """Collect availability SLI."""
        query = """
        requests
        | where timestamp > ago({hours}h)
        | summarize 
            total_requests = count(),
            successful_requests = countif(success == true)
        """.format(hours=hours)
        
        try:
            client = await self._get_client()
            response = client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            if response.tables and response.tables[0].rows:
                row = response.tables[0].rows[0]
                total = row[0] or 0
                successful = row[1] or 0
                availability = (successful / max(total, 1)) * 100
                
                return {
                    "total_requests": total,
                    "successful_requests": successful,
                    "availability_pct": round(availability, 4),
                    "slo_target": self.default_slos.get("availability", 99.9),
                    "meets_slo": availability >= self.default_slos.get("availability", 99.9),
                }
        except Exception as e:
            self.logger.error(f"Error collecting availability SLI: {e}")
        
        return {"error": "Failed to collect availability SLI"}
    
    async def _collect_latency_sli(self, hours: int) -> Dict[str, Any]:
        """Collect latency SLI (p95, p99)."""
        query = """
        requests
        | where timestamp > ago({hours}h)
        | summarize 
            p50 = percentile(duration, 50),
            p90 = percentile(duration, 90),
            p95 = percentile(duration, 95),
            p99 = percentile(duration, 99),
            avg_duration = avg(duration)
        """.format(hours=hours)
        
        try:
            client = await self._get_client()
            response = client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            if response.tables and response.tables[0].rows:
                row = response.tables[0].rows[0]
                p95 = row[2] or 0
                p99 = row[3] or 0
                
                p95_target = self.default_slos.get("latency_p95_ms", 500)
                p99_target = self.default_slos.get("latency_p99_ms", 1000)
                
                return {
                    "p50_ms": round(row[0] or 0, 2),
                    "p90_ms": round(row[1] or 0, 2),
                    "p95_ms": round(p95, 2),
                    "p99_ms": round(p99, 2),
                    "avg_ms": round(row[4] or 0, 2),
                    "slo_p95_target": p95_target,
                    "slo_p99_target": p99_target,
                    "p95_meets_slo": p95 <= p95_target,
                    "p99_meets_slo": p99 <= p99_target,
                }
        except Exception as e:
            self.logger.error(f"Error collecting latency SLI: {e}")
        
        return {"error": "Failed to collect latency SLI"}
    
    async def _collect_error_rate_sli(self, hours: int) -> Dict[str, Any]:
        """Collect error rate SLI."""
        query = """
        requests
        | where timestamp > ago({hours}h)
        | summarize 
            total_requests = count(),
            failed_requests = countif(success == false)
        """.format(hours=hours)
        
        try:
            client = await self._get_client()
            response = client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=hours)
            )
            
            if response.tables and response.tables[0].rows:
                row = response.tables[0].rows[0]
                total = row[0] or 0
                failed = row[1] or 0
                error_rate = (failed / max(total, 1)) * 100
                
                target = self.default_slos.get("error_rate", 0.1)
                
                return {
                    "total_requests": total,
                    "failed_requests": failed,
                    "error_rate_pct": round(error_rate, 4),
                    "slo_target": target,
                    "meets_slo": error_rate <= target,
                }
        except Exception as e:
            self.logger.error(f"Error collecting error rate SLI: {e}")
        
        return {"error": "Failed to collect error rate SLI"}
    
    async def _collect_throughput_sli(self, hours: int) -> Dict[str, Any]:
        """Collect throughput SLI (requests per second)."""
        query = """
        requests
        | where timestamp > ago({hours}h)
        | summarize 
            total_requests = count(),
            requests_by_hour = count() by bin(timestamp, 1h)
        """.format(hours=hours)
        
        try:
            client = await self._get_client()
            
            # Simple query for total
            simple_query = """
            requests
            | where timestamp > ago({hours}h)
            | summarize total_requests = count()
            """.format(hours=hours)
            
            response = client.query_workspace(
                workspace_id=self.workspace_id,
                query=simple_query,
                timespan=timedelta(hours=hours)
            )
            
            if response.tables and response.tables[0].rows:
                total = response.tables[0].rows[0][0] or 0
                rps = total / (hours * 3600)
                rpm = total / (hours * 60)
                
                return {
                    "total_requests": total,
                    "requests_per_second": round(rps, 2),
                    "requests_per_minute": round(rpm, 2),
                    "requests_per_hour": round(total / max(hours, 1), 2),
                }
        except Exception as e:
            self.logger.error(f"Error collecting throughput SLI: {e}")
        
        return {"error": "Failed to collect throughput SLI"}
    
    def _calculate_slo_compliance(self, results: Dict) -> Dict[str, Any]:
        """Calculate overall SLO compliance."""
        availability = results.get("availability", {})
        latency = results.get("latency", {})
        error_rate = results.get("error_rate", {})
        
        # Check individual SLOs
        slos_met = {
            "availability": availability.get("meets_slo", False),
            "latency_p95": latency.get("p95_meets_slo", False),
            "latency_p99": latency.get("p99_meets_slo", False),
            "error_rate": error_rate.get("meets_slo", False),
        }
        
        # Calculate overall compliance
        met_count = sum(1 for v in slos_met.values() if v)
        total_slos = len(slos_met)
        compliance_pct = (met_count / max(total_slos, 1)) * 100
        
        return {
            "individual_slos": slos_met,
            "slos_met": met_count,
            "total_slos": total_slos,
            "compliance_pct": round(compliance_pct, 2),
            "fully_compliant": met_count == total_slos,
        }
    
    async def _calculate_error_budget(self) -> Dict[str, Any]:
        """Calculate error budget consumption over the SLO window."""
        window_days = self.error_budget_config.get("window_days", 30)
        window_hours = window_days * 24
        
        # Get availability over the full window
        query = """
        requests
        | where timestamp > ago({hours}h)
        | summarize 
            total_requests = count(),
            successful_requests = countif(success == true)
        """.format(hours=window_hours)
        
        try:
            client = await self._get_client()
            response = client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=window_hours)
            )
            
            if response.tables and response.tables[0].rows:
                row = response.tables[0].rows[0]
                total = row[0] or 0
                successful = row[1] or 0
                
                availability_target = self.default_slos.get("availability", 99.9)
                error_budget_pct = 100 - availability_target  # e.g., 0.1% for 99.9% SLO
                
                actual_availability = (successful / max(total, 1)) * 100
                actual_error_rate = 100 - actual_availability
                
                # Calculate budget consumption
                budget_consumed_pct = (actual_error_rate / max(error_budget_pct, 0.001)) * 100
                budget_remaining_pct = max(0, 100 - budget_consumed_pct)
                
                # Calculate remaining error budget in requests
                allowed_errors = total * (error_budget_pct / 100)
                actual_errors = total - successful
                remaining_errors = max(0, allowed_errors - actual_errors)
                
                return {
                    "window_days": window_days,
                    "total_requests": total,
                    "availability_target": availability_target,
                    "actual_availability": round(actual_availability, 4),
                    "error_budget_pct": error_budget_pct,
                    "budget_consumed_pct": round(budget_consumed_pct, 2),
                    "budget_remaining_pct": round(budget_remaining_pct, 2),
                    "allowed_errors": int(allowed_errors),
                    "actual_errors": int(actual_errors),
                    "remaining_errors": int(remaining_errors),
                    "status": self._error_budget_status(budget_remaining_pct),
                }
        except Exception as e:
            self.logger.error(f"Error calculating error budget: {e}")
        
        return {"error": "Failed to calculate error budget"}
    
    def _error_budget_status(self, remaining_pct: float) -> str:
        """Determine error budget status."""
        if remaining_pct >= 75:
            return "healthy"
        elif remaining_pct >= 50:
            return "caution"
        elif remaining_pct >= 25:
            return "warning"
        elif remaining_pct > 0:
            return "critical"
        else:
            return "exhausted"
    
    def _calculate_burn_rate(self, results: Dict) -> Dict[str, Any]:
        """Calculate error budget burn rate."""
        error_budget = results.get("error_budget", {})
        
        if "error" in error_budget:
            return {"error": "Cannot calculate burn rate without error budget data"}
        
        budget_consumed = error_budget.get("budget_consumed_pct", 0)
        window_days = error_budget.get("window_days", 30)
        
        # Simple burn rate: how fast we're consuming the budget
        # A burn rate of 1 means we'll exhaust the budget exactly at the end of the window
        burn_rate = budget_consumed / max((100 / window_days), 0.001)
        
        # Calculate projected exhaustion
        if burn_rate > 0:
            days_until_exhaustion = (100 - budget_consumed) / (budget_consumed / max(window_days, 1))
        else:
            days_until_exhaustion = float('inf')
        
        fast_threshold = self.error_budget_config.get("fast_burn_threshold", 14.4)
        slow_threshold = self.error_budget_config.get("slow_burn_threshold", 6)
        
        return {
            "burn_rate": round(burn_rate, 2),
            "fast_burn_threshold": fast_threshold,
            "slow_burn_threshold": slow_threshold,
            "is_fast_burning": burn_rate >= fast_threshold,
            "is_slow_burning": burn_rate >= slow_threshold,
            "days_until_exhaustion": round(days_until_exhaustion, 1) if days_until_exhaustion != float('inf') else None,
            "alert_status": self._burn_rate_alert_status(burn_rate, fast_threshold, slow_threshold),
        }
    
    def _burn_rate_alert_status(self, burn_rate: float, fast_threshold: float, slow_threshold: float) -> str:
        """Determine burn rate alert status."""
        if burn_rate >= fast_threshold:
            return "page"  # Fast burn - page on-call
        elif burn_rate >= slow_threshold:
            return "ticket"  # Slow burn - create ticket
        elif burn_rate >= 1:
            return "monitor"  # Normal consumption but worth monitoring
        else:
            return "healthy"  # Under budget
