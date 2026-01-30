"""
Azure Cost Management Collector
Collects cost data including daily burn rate and budget alerts.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..base import BaseCollector


class CostManagementCollector(BaseCollector):
    """Collector for Azure Cost Management data."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.subscription_id = config.get("subscription_id")
        self.resource_group = config.get("resource_group")
        self.cost_config = config.get("cost", {})
        self.scope = self.cost_config.get("scope", "subscription")
        self.budget_name = self.cost_config.get("budget_name")
        
        self._cost_client = None
    
    async def _get_client(self):
        """Initialize Azure Cost Management client lazily."""
        if self._cost_client is None:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.mgmt.costmanagement import CostManagementClient
                
                credential = DefaultAzureCredential()
                self._cost_client = CostManagementClient(credential)
            except Exception as e:
                self.logger.error(f"Failed to initialize Cost Management client: {e}")
                raise
        
        return self._cost_client
    
    def _get_scope(self) -> str:
        """Get the scope for cost queries."""
        if self.scope == "resource_group" and self.resource_group:
            return f"/subscriptions/{self.subscription_id}/resourceGroups/{self.resource_group}"
        return f"/subscriptions/{self.subscription_id}"
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect cost management data.
        
        Args:
            hours: Not directly used, costs are typically daily
            
        Returns:
            Dictionary containing cost metrics
        """
        if not self.subscription_id:
            return {"error": "No subscription ID configured"}
        
        try:
            await self._get_client()
        except Exception as e:
            return {"error": str(e)}
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "subscription_id": self.subscription_id,
            "scope": self.scope,
        }
        
        try:
            # Collect current month costs
            results["current_month"] = await self._collect_current_month_costs()
            
            # Collect daily costs for the last 30 days
            results["daily_costs"] = await self._collect_daily_costs(30)
            
            # Collect cost by service
            results["by_service"] = await self._collect_costs_by_service()
            
            # Collect cost by resource group
            if self.scope == "subscription":
                results["by_resource_group"] = await self._collect_costs_by_resource_group()
            
            # Collect budget information
            if self.budget_name:
                results["budget"] = await self._collect_budget_info()
            
            # Calculate summary
            results["summary"] = self._calculate_summary(results)
            
        except Exception as e:
            self.logger.error(f"Error collecting cost data: {e}")
            results["error"] = str(e)
        
        return results
    
    async def _collect_current_month_costs(self) -> Dict[str, Any]:
        """Collect costs for the current month."""
        from azure.mgmt.costmanagement.models import (
            QueryDefinition,
            QueryTimePeriod,
            QueryDataset,
            QueryAggregation,
            TimeframeType,
        )
        
        try:
            query = QueryDefinition(
                type="ActualCost",
                timeframe=TimeframeType.MONTH_TO_DATE,
                dataset=QueryDataset(
                    granularity="None",
                    aggregation={
                        "totalCost": QueryAggregation(name="Cost", function="Sum"),
                        "totalCostUSD": QueryAggregation(name="CostUSD", function="Sum"),
                    }
                )
            )
            
            response = self._cost_client.query.usage(
                scope=self._get_scope(),
                parameters=query
            )
            
            if response.rows:
                row = response.rows[0]
                return {
                    "total_cost": row[0] if len(row) > 0 else 0,
                    "total_cost_usd": row[1] if len(row) > 1 else 0,
                    "currency": response.columns[0].name if response.columns else "USD",
                }
            
            return {"total_cost": 0, "total_cost_usd": 0}
            
        except Exception as e:
            self.logger.error(f"Error collecting current month costs: {e}")
            return {"error": str(e)}
    
    async def _collect_daily_costs(self, days: int = 30) -> Dict[str, Any]:
        """Collect daily cost breakdown."""
        from azure.mgmt.costmanagement.models import (
            QueryDefinition,
            QueryTimePeriod,
            QueryDataset,
            QueryAggregation,
            GranularityType,
        )
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        try:
            query = QueryDefinition(
                type="ActualCost",
                timeframe="Custom",
                time_period=QueryTimePeriod(
                    from_property=start_date,
                    to=end_date
                ),
                dataset=QueryDataset(
                    granularity=GranularityType.DAILY,
                    aggregation={
                        "totalCost": QueryAggregation(name="Cost", function="Sum"),
                    }
                )
            )
            
            response = self._cost_client.query.usage(
                scope=self._get_scope(),
                parameters=query
            )
            
            daily_data = []
            if response.rows:
                for row in response.rows:
                    daily_data.append({
                        "date": str(row[1]) if len(row) > 1 else None,
                        "cost": row[0] if len(row) > 0 else 0,
                    })
            
            # Calculate daily burn rate
            costs = [d["cost"] for d in daily_data if d.get("cost")]
            avg_daily = sum(costs) / len(costs) if costs else 0
            
            return {
                "days": len(daily_data),
                "total_cost": sum(costs),
                "average_daily_cost": round(avg_daily, 2),
                "min_daily_cost": round(min(costs), 2) if costs else 0,
                "max_daily_cost": round(max(costs), 2) if costs else 0,
                "daily_breakdown": daily_data,
            }
            
        except Exception as e:
            self.logger.error(f"Error collecting daily costs: {e}")
            return {"error": str(e)}
    
    async def _collect_costs_by_service(self) -> Dict[str, Any]:
        """Collect costs grouped by service."""
        from azure.mgmt.costmanagement.models import (
            QueryDefinition,
            QueryDataset,
            QueryAggregation,
            QueryGrouping,
            TimeframeType,
        )
        
        try:
            query = QueryDefinition(
                type="ActualCost",
                timeframe=TimeframeType.MONTH_TO_DATE,
                dataset=QueryDataset(
                    granularity="None",
                    aggregation={
                        "totalCost": QueryAggregation(name="Cost", function="Sum"),
                    },
                    grouping=[
                        QueryGrouping(type="Dimension", name="ServiceName")
                    ]
                )
            )
            
            response = self._cost_client.query.usage(
                scope=self._get_scope(),
                parameters=query
            )
            
            services = []
            if response.rows:
                for row in response.rows:
                    services.append({
                        "service": row[1] if len(row) > 1 else "Unknown",
                        "cost": round(row[0], 2) if len(row) > 0 else 0,
                    })
                
                # Sort by cost descending
                services.sort(key=lambda x: x["cost"], reverse=True)
            
            return {
                "service_count": len(services),
                "services": services[:20],  # Top 20 services
            }
            
        except Exception as e:
            self.logger.error(f"Error collecting costs by service: {e}")
            return {"error": str(e)}
    
    async def _collect_costs_by_resource_group(self) -> Dict[str, Any]:
        """Collect costs grouped by resource group."""
        from azure.mgmt.costmanagement.models import (
            QueryDefinition,
            QueryDataset,
            QueryAggregation,
            QueryGrouping,
            TimeframeType,
        )
        
        try:
            query = QueryDefinition(
                type="ActualCost",
                timeframe=TimeframeType.MONTH_TO_DATE,
                dataset=QueryDataset(
                    granularity="None",
                    aggregation={
                        "totalCost": QueryAggregation(name="Cost", function="Sum"),
                    },
                    grouping=[
                        QueryGrouping(type="Dimension", name="ResourceGroup")
                    ]
                )
            )
            
            response = self._cost_client.query.usage(
                scope=self._get_scope(),
                parameters=query
            )
            
            resource_groups = []
            if response.rows:
                for row in response.rows:
                    resource_groups.append({
                        "resource_group": row[1] if len(row) > 1 else "Unknown",
                        "cost": round(row[0], 2) if len(row) > 0 else 0,
                    })
                
                resource_groups.sort(key=lambda x: x["cost"], reverse=True)
            
            return {
                "resource_group_count": len(resource_groups),
                "resource_groups": resource_groups[:20],
            }
            
        except Exception as e:
            self.logger.error(f"Error collecting costs by resource group: {e}")
            return {"error": str(e)}
    
    async def _collect_budget_info(self) -> Dict[str, Any]:
        """Collect budget information and alerts."""
        try:
            from azure.mgmt.consumption import ConsumptionManagementClient
            from azure.identity import DefaultAzureCredential
            
            credential = DefaultAzureCredential()
            consumption_client = ConsumptionManagementClient(credential, self.subscription_id)
            
            scope = self._get_scope()
            budget = consumption_client.budgets.get(scope, self.budget_name)
            
            # Calculate budget consumption
            current_spend = budget.current_spend.amount if budget.current_spend else 0
            budget_amount = budget.amount
            consumption_pct = (current_spend / budget_amount * 100) if budget_amount else 0
            
            return {
                "name": budget.name,
                "amount": budget_amount,
                "currency": budget.current_spend.unit if budget.current_spend else "USD",
                "time_grain": budget.time_grain,
                "current_spend": current_spend,
                "consumption_pct": round(consumption_pct, 2),
                "remaining": round(budget_amount - current_spend, 2),
                "status": self._budget_status(consumption_pct),
                "notifications": [
                    {
                        "name": name,
                        "threshold": n.threshold,
                        "operator": n.operator,
                        "enabled": n.enabled,
                    }
                    for name, n in (budget.notifications or {}).items()
                ],
            }
            
        except Exception as e:
            self.logger.error(f"Error collecting budget info: {e}")
            return {"error": str(e)}
    
    def _budget_status(self, consumption_pct: float) -> str:
        """Determine budget status based on consumption percentage."""
        if consumption_pct >= 100:
            return "exceeded"
        elif consumption_pct >= 90:
            return "critical"
        elif consumption_pct >= 75:
            return "warning"
        else:
            return "healthy"
    
    def _calculate_summary(self, results: Dict) -> Dict[str, Any]:
        """Calculate summary of cost data."""
        current_month = results.get("current_month", {})
        daily_costs = results.get("daily_costs", {})
        budget = results.get("budget", {})
        
        # Project monthly cost based on daily burn rate
        avg_daily = daily_costs.get("average_daily_cost", 0)
        today = datetime.utcnow()
        days_in_month = 30  # Simplified
        days_remaining = days_in_month - today.day
        projected_cost = current_month.get("total_cost", 0) + (avg_daily * days_remaining)
        
        return {
            "current_month_cost": current_month.get("total_cost", 0),
            "daily_burn_rate": avg_daily,
            "projected_month_end": round(projected_cost, 2),
            "budget_status": budget.get("status", "no_budget"),
            "budget_consumption_pct": budget.get("consumption_pct", 0),
            "top_service": results.get("by_service", {}).get("services", [{}])[0].get("service", "Unknown"),
            "health_status": self._overall_cost_health(budget, projected_cost),
        }
    
    def _overall_cost_health(self, budget: Dict, projected_cost: float) -> str:
        """Determine overall cost health status."""
        budget_status = budget.get("status", "no_budget")
        
        if budget_status == "exceeded":
            return "critical"
        elif budget_status == "critical":
            return "warning"
        elif budget.get("amount") and projected_cost > budget.get("amount", float("inf")):
            return "warning"
        else:
            return "healthy"
