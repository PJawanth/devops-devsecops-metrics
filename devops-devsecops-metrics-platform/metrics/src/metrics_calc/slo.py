"""
SLO Calculator
Calculates SLO compliance and error budget metrics.
"""

from datetime import datetime
from typing import Any, Dict, List
import logging

logger = logging.getLogger(__name__)


class SLOCalculator:
    """Calculator for SLO compliance and error budget."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Default SLO targets
        self.defaults = config.get("defaults", {
            "availability": 99.9,
            "latency_p95_ms": 500,
            "latency_p99_ms": 1000,
            "error_rate": 0.1,
        })
        
        # Error budget configuration
        self.error_budget_config = config.get("error_budget", {
            "window_days": 30,
            "burn_rate": {
                "fast_burn_threshold": 14.4,
                "slow_burn_threshold": 6,
            },
            "alert_threshold": 25,
        })
    
    def calculate(self, app_data: Dict[str, Any], infra_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate SLO compliance from app and infra data.
        
        Args:
            app_data: Application reliability metrics
            infra_data: Infrastructure reliability metrics
            
        Returns:
            Dictionary containing SLO metrics
        """
        result = {
            "calculated_at": datetime.utcnow().isoformat(),
            "slo_targets": self.defaults,
        }
        
        try:
            # Calculate individual SLO compliance
            result["availability_slo"] = self._calculate_availability_slo(app_data)
            result["latency_slo"] = self._calculate_latency_slo(app_data)
            result["error_rate_slo"] = self._calculate_error_rate_slo(app_data)
            
            # Calculate error budget
            result["error_budget"] = self._calculate_error_budget(app_data)
            
            # Calculate burn rate
            result["burn_rate"] = self._calculate_burn_rate(result["error_budget"])
            
            # Calculate overall SLO status
            result["overall_compliance"] = self._calculate_overall_compliance(result)
            
            # Calculate composite SLI
            result["composite_sli"] = self._calculate_composite_sli(result)
            
            # Generate SLO report
            result["report"] = self._generate_slo_report(result)
            
        except Exception as e:
            logger.error(f"Error calculating SLO metrics: {e}")
            result["error"] = str(e)
        
        return result
    
    def _calculate_availability_slo(self, app_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate availability SLO compliance."""
        availability = app_data.get("availability", {})
        
        actual = availability.get("availability_pct", 0)
        target = self.defaults.get("availability", 99.9)
        
        meets_slo = actual >= target
        gap = target - actual
        
        # Calculate error budget consumption for availability
        error_budget_total = 100 - target  # e.g., 0.1% for 99.9% SLO
        error_consumed = max(0, target - actual)
        consumption_pct = (error_consumed / error_budget_total * 100) if error_budget_total > 0 else 0
        
        return {
            "actual_pct": round(actual, 4),
            "target_pct": target,
            "meets_slo": meets_slo,
            "gap_pct": round(gap, 4),
            "error_budget_total_pct": error_budget_total,
            "error_consumed_pct": round(error_consumed, 4),
            "budget_consumption_pct": round(consumption_pct, 2),
            "status": self._slo_status(consumption_pct),
        }
    
    def _calculate_latency_slo(self, app_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate latency SLO compliance."""
        latency = app_data.get("latency", {})
        
        p95_actual = latency.get("p95_ms", 0)
        p99_actual = latency.get("p99_ms", 0)
        p95_target = self.defaults.get("latency_p95_ms", 500)
        p99_target = self.defaults.get("latency_p99_ms", 1000)
        
        p95_meets = p95_actual <= p95_target
        p99_meets = p99_actual <= p99_target
        
        return {
            "p95": {
                "actual_ms": round(p95_actual, 2),
                "target_ms": p95_target,
                "meets_slo": p95_meets,
                "ratio": round(p95_actual / max(p95_target, 1), 2),
            },
            "p99": {
                "actual_ms": round(p99_actual, 2),
                "target_ms": p99_target,
                "meets_slo": p99_meets,
                "ratio": round(p99_actual / max(p99_target, 1), 2),
            },
            "overall_meets_slo": p95_meets and p99_meets,
            "status": "healthy" if (p95_meets and p99_meets) else ("warning" if p95_meets else "critical"),
        }
    
    def _calculate_error_rate_slo(self, app_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate error rate SLO compliance."""
        error_rate = app_data.get("error_rate", {})
        
        actual = error_rate.get("rate_pct", 0)
        target = self.defaults.get("error_rate", 0.1)
        
        meets_slo = actual <= target
        
        # Calculate how much of error budget is consumed
        budget_consumed_pct = (actual / target * 100) if target > 0 else 0
        
        return {
            "actual_pct": round(actual, 4),
            "target_pct": target,
            "meets_slo": meets_slo,
            "ratio": round(actual / max(target, 0.001), 2),
            "budget_consumed_pct": round(min(budget_consumed_pct, 100), 2),
            "status": "healthy" if meets_slo else ("warning" if actual <= target * 2 else "critical"),
        }
    
    def _calculate_error_budget(self, app_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate error budget status."""
        availability = app_data.get("availability", {})
        
        actual_availability = availability.get("availability_pct", 99.9)
        target_availability = self.defaults.get("availability", 99.9)
        
        # Error budget = 100% - SLO target
        error_budget_total = 100 - target_availability  # e.g., 0.1% for 99.9% SLO
        
        # Error consumed = SLO target - actual availability
        error_consumed = max(0, target_availability - actual_availability)
        
        # Budget remaining
        budget_remaining_pct = ((error_budget_total - error_consumed) / error_budget_total * 100) if error_budget_total > 0 else 100
        budget_remaining_pct = max(0, min(100, budget_remaining_pct))
        
        # Convert to time
        window_days = self.error_budget_config.get("window_days", 30)
        total_minutes = window_days * 24 * 60
        budget_minutes_total = total_minutes * (error_budget_total / 100)
        budget_minutes_consumed = total_minutes * (error_consumed / 100)
        budget_minutes_remaining = budget_minutes_total - budget_minutes_consumed
        
        return {
            "window_days": window_days,
            "target_availability": target_availability,
            "actual_availability": round(actual_availability, 4),
            "budget_total_pct": round(error_budget_total, 4),
            "budget_consumed_pct": round(error_consumed, 4),
            "budget_remaining_pct": round(budget_remaining_pct, 2),
            "budget_minutes_total": round(budget_minutes_total, 2),
            "budget_minutes_consumed": round(budget_minutes_consumed, 2),
            "budget_minutes_remaining": round(max(0, budget_minutes_remaining), 2),
            "status": self._error_budget_status(budget_remaining_pct),
        }
    
    def _error_budget_status(self, remaining_pct: float) -> str:
        """Determine error budget status."""
        alert_threshold = self.error_budget_config.get("alert_threshold", 25)
        
        if remaining_pct >= 75:
            return "healthy"
        elif remaining_pct >= 50:
            return "caution"
        elif remaining_pct >= alert_threshold:
            return "warning"
        elif remaining_pct > 0:
            return "critical"
        else:
            return "exhausted"
    
    def _calculate_burn_rate(self, error_budget: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate error budget burn rate."""
        window_days = error_budget.get("window_days", 30)
        consumed_pct = 100 - error_budget.get("budget_remaining_pct", 100)
        
        # Ideal burn rate = 100% over window_days (burn rate of 1)
        # Actual burn rate = how fast we're consuming relative to ideal
        
        # Simplified: if we've consumed X% of budget, at what rate?
        # Assuming linear consumption over the period elapsed
        # For a more accurate calculation, you'd need to know time elapsed
        
        # For now, estimate based on consumption percentage
        burn_rate = consumed_pct / 100 * window_days  # Normalized to window
        
        fast_threshold = self.error_budget_config.get("burn_rate", {}).get("fast_burn_threshold", 14.4)
        slow_threshold = self.error_budget_config.get("burn_rate", {}).get("slow_burn_threshold", 6)
        
        # Determine if burning fast
        is_fast = burn_rate >= fast_threshold
        is_slow = burn_rate >= slow_threshold
        
        # Estimate time until exhaustion
        if consumed_pct > 0:
            remaining_pct = 100 - consumed_pct
            # Very simplified projection
            days_remaining = remaining_pct / max(consumed_pct, 1) * window_days
        else:
            days_remaining = float('inf')
        
        return {
            "burn_rate": round(burn_rate, 2),
            "fast_burn_threshold": fast_threshold,
            "slow_burn_threshold": slow_threshold,
            "is_fast_burning": is_fast,
            "is_slow_burning": is_slow and not is_fast,
            "projected_exhaustion_days": round(days_remaining, 1) if days_remaining != float('inf') else None,
            "alert_level": "page" if is_fast else ("ticket" if is_slow else "none"),
        }
    
    def _slo_status(self, consumption_pct: float) -> str:
        """Determine SLO status based on budget consumption."""
        if consumption_pct <= 50:
            return "healthy"
        elif consumption_pct <= 75:
            return "caution"
        elif consumption_pct <= 100:
            return "warning"
        else:
            return "breached"
    
    def _calculate_overall_compliance(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall SLO compliance."""
        availability = result.get("availability_slo", {})
        latency = result.get("latency_slo", {})
        error_rate = result.get("error_rate_slo", {})
        
        slos_met = {
            "availability": availability.get("meets_slo", False),
            "latency_p95": latency.get("p95", {}).get("meets_slo", False),
            "latency_p99": latency.get("p99", {}).get("meets_slo", False),
            "error_rate": error_rate.get("meets_slo", False),
        }
        
        met_count = sum(1 for v in slos_met.values() if v)
        total = len(slos_met)
        compliance_pct = (met_count / total * 100) if total > 0 else 0
        
        return {
            "slos_met": slos_met,
            "met_count": met_count,
            "total_slos": total,
            "compliance_pct": round(compliance_pct, 2),
            "all_met": met_count == total,
            "status": "healthy" if met_count == total else ("warning" if met_count >= total / 2 else "critical"),
        }
    
    def _calculate_composite_sli(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate a composite SLI score."""
        # Weighted composite of all SLIs
        weights = {
            "availability": 0.4,
            "latency": 0.3,
            "error_rate": 0.3,
        }
        
        scores = {}
        
        # Availability score (how close to 100%)
        avail = result.get("availability_slo", {})
        scores["availability"] = min(100, avail.get("actual_pct", 0) / avail.get("target_pct", 99.9) * 100)
        
        # Latency score (inverse - lower is better)
        latency = result.get("latency_slo", {})
        p95_ratio = latency.get("p95", {}).get("ratio", 1)
        scores["latency"] = max(0, 100 - (p95_ratio - 1) * 50) if p95_ratio <= 2 else 0
        
        # Error rate score (inverse - lower is better)
        error = result.get("error_rate_slo", {})
        error_ratio = error.get("ratio", 1)
        scores["error_rate"] = max(0, 100 - (error_ratio - 1) * 50) if error_ratio <= 2 else 0
        
        # Composite score
        composite = sum(scores.get(k, 0) * v for k, v in weights.items())
        
        return {
            "composite_score": round(composite, 2),
            "component_scores": {k: round(v, 2) for k, v in scores.items()},
            "weights": weights,
            "grade": self._score_to_grade(composite),
        }
    
    def _score_to_grade(self, score: float) -> str:
        """Convert score to letter grade."""
        if score >= 95:
            return "A+"
        elif score >= 90:
            return "A"
        elif score >= 85:
            return "B+"
        elif score >= 80:
            return "B"
        elif score >= 75:
            return "C+"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"
    
    def _generate_slo_report(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a summary SLO report."""
        overall = result.get("overall_compliance", {})
        error_budget = result.get("error_budget", {})
        burn_rate = result.get("burn_rate", {})
        
        # Generate recommendations
        recommendations = []
        
        if not result.get("availability_slo", {}).get("meets_slo"):
            recommendations.append("Availability is below SLO target. Investigate infrastructure stability.")
        
        if not result.get("latency_slo", {}).get("overall_meets_slo"):
            recommendations.append("Latency exceeds SLO targets. Consider performance optimization.")
        
        if not result.get("error_rate_slo", {}).get("meets_slo"):
            recommendations.append("Error rate exceeds SLO target. Review error logs and fix issues.")
        
        if error_budget.get("status") in ["warning", "critical", "exhausted"]:
            recommendations.append(f"Error budget is {error_budget.get('status')}. Reduce deployment risk.")
        
        if burn_rate.get("is_fast_burning"):
            recommendations.append("Fast burn detected! Consider incident response.")
        
        return {
            "summary": {
                "compliance_status": overall.get("status"),
                "slos_met": f"{overall.get('met_count')}/{overall.get('total_slos')}",
                "error_budget_remaining": f"{error_budget.get('budget_remaining_pct')}%",
                "composite_grade": result.get("composite_sli", {}).get("grade"),
            },
            "recommendations": recommendations,
            "alert_required": burn_rate.get("alert_level") != "none",
            "alert_type": burn_rate.get("alert_level"),
        }
