"""
DORA Metrics Calculator
Calculates the four key DORA metrics from collected delivery data.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class DORACalculator:
    """Calculator for DORA metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Performance level thresholds
        self.deployment_frequency_thresholds = config.get("deployment_frequency", {
            "elite": 7,      # Multiple per day (7+ per week)
            "high": 1,       # Daily to weekly
            "medium": 0.25,  # Weekly to monthly
            "low": 0.08,     # Monthly to quarterly
        })
        
        self.lead_time_thresholds = config.get("lead_time", {
            "elite": 24,      # Less than one day
            "high": 168,      # Less than one week
            "medium": 720,    # Less than one month
            "low": 4320,      # Less than six months
        })
        
        self.change_failure_rate_thresholds = config.get("change_failure_rate", {
            "elite": 5,
            "high": 10,
            "medium": 15,
            "low": 30,
        })
        
        self.time_to_restore_thresholds = config.get("time_to_restore", {
            "elite": 1,
            "high": 24,
            "medium": 168,
            "low": 720,
        })
    
    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate all DORA metrics from collected data.
        
        Args:
            data: Dictionary containing collected delivery data
            
        Returns:
            Dictionary containing DORA metrics
        """
        result = {
            "calculated_at": datetime.utcnow().isoformat(),
        }
        
        try:
            # Calculate Deployment Frequency
            result["deployment_frequency"] = self._calculate_deployment_frequency(data)
            
            # Calculate Lead Time for Changes
            result["lead_time_for_changes"] = self._calculate_lead_time(data)
            
            # Calculate Change Failure Rate
            result["change_failure_rate"] = self._calculate_change_failure_rate(data)
            
            # Calculate Time to Restore Service (MTTR)
            result["time_to_restore"] = self._calculate_time_to_restore(data)
            
            # Calculate overall DORA performance level
            result["overall_performance"] = self._calculate_overall_performance(result)
            
            # Add trends if historical data available
            result["trends"] = self._calculate_trends(data)
            
        except Exception as e:
            logger.error(f"Error calculating DORA metrics: {e}")
            result["error"] = str(e)
        
        return result
    
    def _calculate_deployment_frequency(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate deployment frequency metric."""
        deployments = data.get("deployments", {})
        
        # Get production deployments
        prod_deployments = deployments.get("production_deployments", 0)
        period_days = deployments.get("period_days", 30)
        
        # Calculate frequency
        deployments_per_day = prod_deployments / max(period_days, 1)
        deployments_per_week = deployments_per_day * 7
        
        # Determine performance level
        performance_level = self._classify_deployment_frequency(deployments_per_week)
        
        return {
            "value": round(deployments_per_week, 2),
            "unit": "deployments_per_week",
            "total_deployments": prod_deployments,
            "period_days": period_days,
            "deployments_per_day": round(deployments_per_day, 2),
            "performance_level": performance_level,
            "target": self.deployment_frequency_thresholds.get("high", 1),
            "meets_target": deployments_per_week >= self.deployment_frequency_thresholds.get("high", 1),
            "daily_breakdown": deployments.get("daily_stats", {}).get("by_date", {}),
        }
    
    def _classify_deployment_frequency(self, per_week: float) -> str:
        """Classify deployment frequency into performance levels."""
        if per_week >= self.deployment_frequency_thresholds["elite"]:
            return "elite"
        elif per_week >= self.deployment_frequency_thresholds["high"]:
            return "high"
        elif per_week >= self.deployment_frequency_thresholds["medium"]:
            return "medium"
        else:
            return "low"
    
    def _calculate_lead_time(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate lead time for changes metric."""
        prs = data.get("pull_requests", {})
        commits = data.get("commits", {})
        deployments = data.get("deployments", {})
        
        # Lead time = time from commit to production deployment
        # Approximate using PR merge time + deployment time
        avg_pr_time_hours = prs.get("avg_time_to_merge_hours", 0)
        
        # Get deployment times from the data
        deployment_list = deployments.get("deployments", [])
        deployment_times = [
            d.get("duration_seconds", 0) / 3600  # Convert to hours
            for d in deployment_list
            if d.get("duration_seconds")
        ]
        avg_deployment_time = sum(deployment_times) / len(deployment_times) if deployment_times else 0
        
        # Total lead time (simplified - commit to deploy)
        # In reality, you'd track specific commits through to their deployment
        lead_time_hours = avg_pr_time_hours + avg_deployment_time
        
        # Determine performance level
        performance_level = self._classify_lead_time(lead_time_hours)
        
        return {
            "value": round(lead_time_hours, 2),
            "unit": "hours",
            "components": {
                "code_review_hours": round(avg_pr_time_hours, 2),
                "deployment_hours": round(avg_deployment_time, 2),
            },
            "performance_level": performance_level,
            "target": self.lead_time_thresholds.get("high", 168),
            "meets_target": lead_time_hours <= self.lead_time_thresholds.get("high", 168),
            "breakdown": {
                "p50_pr_merge_hours": prs.get("avg_time_to_merge_hours", 0),
            }
        }
    
    def _classify_lead_time(self, hours: float) -> str:
        """Classify lead time into performance levels."""
        if hours <= self.lead_time_thresholds["elite"]:
            return "elite"
        elif hours <= self.lead_time_thresholds["high"]:
            return "high"
        elif hours <= self.lead_time_thresholds["medium"]:
            return "medium"
        else:
            return "low"
    
    def _calculate_change_failure_rate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate change failure rate metric."""
        deployments = data.get("deployments", {})
        
        total_prod = deployments.get("production_deployments", 0)
        failed_prod = deployments.get("failed_production", 0)
        
        # Calculate failure rate
        if total_prod > 0:
            failure_rate = (failed_prod / total_prod) * 100
        else:
            failure_rate = 0
        
        # Determine performance level
        performance_level = self._classify_change_failure_rate(failure_rate)
        
        return {
            "value": round(failure_rate, 2),
            "unit": "percentage",
            "failed_deployments": failed_prod,
            "total_deployments": total_prod,
            "successful_deployments": deployments.get("successful_production", 0),
            "performance_level": performance_level,
            "target": self.change_failure_rate_thresholds.get("high", 10),
            "meets_target": failure_rate <= self.change_failure_rate_thresholds.get("high", 10),
        }
    
    def _classify_change_failure_rate(self, rate: float) -> str:
        """Classify change failure rate into performance levels."""
        if rate <= self.change_failure_rate_thresholds["elite"]:
            return "elite"
        elif rate <= self.change_failure_rate_thresholds["high"]:
            return "high"
        elif rate <= self.change_failure_rate_thresholds["medium"]:
            return "medium"
        else:
            return "low"
    
    def _calculate_time_to_restore(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate time to restore service (MTTR) metric."""
        issues = data.get("issues", {})
        
        # Get incident MTTR
        incidents = issues.get("incidents", {})
        mttr_hours = incidents.get("mttr_hours", 0)
        
        closed_incidents = incidents.get("closed", 0)
        open_incidents = incidents.get("open", 0)
        
        # Determine performance level
        performance_level = self._classify_time_to_restore(mttr_hours) if mttr_hours > 0 else "unknown"
        
        return {
            "value": round(mttr_hours, 2),
            "unit": "hours",
            "total_incidents": incidents.get("total", 0),
            "open_incidents": open_incidents,
            "closed_incidents": closed_incidents,
            "performance_level": performance_level,
            "target": self.time_to_restore_thresholds.get("high", 24),
            "meets_target": mttr_hours <= self.time_to_restore_thresholds.get("high", 24) if mttr_hours > 0 else True,
        }
    
    def _classify_time_to_restore(self, hours: float) -> str:
        """Classify time to restore into performance levels."""
        if hours <= self.time_to_restore_thresholds["elite"]:
            return "elite"
        elif hours <= self.time_to_restore_thresholds["high"]:
            return "high"
        elif hours <= self.time_to_restore_thresholds["medium"]:
            return "medium"
        else:
            return "low"
    
    def _calculate_overall_performance(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall DORA performance level."""
        levels = {
            "elite": 4,
            "high": 3,
            "medium": 2,
            "low": 1,
            "unknown": 0,
        }
        
        # Get performance levels for each metric
        df_level = metrics.get("deployment_frequency", {}).get("performance_level", "unknown")
        lt_level = metrics.get("lead_time_for_changes", {}).get("performance_level", "unknown")
        cfr_level = metrics.get("change_failure_rate", {}).get("performance_level", "unknown")
        ttr_level = metrics.get("time_to_restore", {}).get("performance_level", "unknown")
        
        individual_levels = {
            "deployment_frequency": df_level,
            "lead_time_for_changes": lt_level,
            "change_failure_rate": cfr_level,
            "time_to_restore": ttr_level,
        }
        
        # Calculate average score
        scores = [levels.get(l, 0) for l in individual_levels.values() if l != "unknown"]
        avg_score = sum(scores) / len(scores) if scores else 0
        
        # Determine overall level
        if avg_score >= 3.5:
            overall_level = "elite"
        elif avg_score >= 2.5:
            overall_level = "high"
        elif avg_score >= 1.5:
            overall_level = "medium"
        else:
            overall_level = "low"
        
        # Count targets met
        targets_met = sum(1 for key in ["deployment_frequency", "lead_time_for_changes", 
                                        "change_failure_rate", "time_to_restore"]
                        if metrics.get(key, {}).get("meets_target", False))
        
        return {
            "level": overall_level,
            "score": round(avg_score, 2),
            "individual_levels": individual_levels,
            "targets_met": targets_met,
            "total_targets": 4,
            "health_score": round((avg_score / 4) * 100, 2),
        }
    
    def _calculate_trends(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate trends from historical data."""
        # This would compare with historical data
        # For now, return placeholder
        return {
            "deployment_frequency": {"direction": "stable", "change_pct": 0},
            "lead_time": {"direction": "stable", "change_pct": 0},
            "change_failure_rate": {"direction": "stable", "change_pct": 0},
            "time_to_restore": {"direction": "stable", "change_pct": 0},
            "note": "Trend calculation requires historical data",
        }
