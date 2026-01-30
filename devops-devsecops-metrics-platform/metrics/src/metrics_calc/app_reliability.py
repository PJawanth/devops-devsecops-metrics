"""
Application Reliability Calculator
Calculates app reliability metrics (latency, error rate, availability).
"""

from datetime import datetime
from typing import Any, Dict, List
import logging

logger = logging.getLogger(__name__)


class AppReliabilityCalculator:
    """Calculator for application reliability metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Latency thresholds (ms)
        self.latency_thresholds = config.get("latency", {
            "p50_target": 100,
            "p95_target": 500,
            "p99_target": 1000,
        })
        
        # Error rate thresholds (%)
        self.error_rate_thresholds = config.get("error_rate", {
            "target": 0.1,
            "warning": 1.0,
            "critical": 5.0,
        })
        
        # Availability thresholds (%)
        self.availability_thresholds = config.get("availability", {
            "target": 99.9,
            "warning": 99.5,
            "critical": 99.0,
        })
    
    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate application reliability metrics.
        
        Args:
            data: Dictionary containing collected app metrics
            
        Returns:
            Dictionary containing reliability metrics
        """
        result = {
            "calculated_at": datetime.utcnow().isoformat(),
        }
        
        try:
            # Calculate latency metrics
            result["latency"] = self._calculate_latency_metrics(data)
            
            # Calculate error rate metrics
            result["error_rate"] = self._calculate_error_rate(data)
            
            # Calculate availability metrics
            result["availability"] = self._calculate_availability(data)
            
            # Calculate request volume metrics
            result["request_volume"] = self._calculate_request_volume(data)
            
            # Calculate dependency health
            result["dependencies"] = self._calculate_dependency_health(data)
            
            # Calculate overall reliability score
            result["reliability_score"] = self._calculate_reliability_score(result)
            
        except Exception as e:
            logger.error(f"Error calculating app reliability: {e}")
            result["error"] = str(e)
        
        return result
    
    def _calculate_latency_metrics(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate latency metrics with percentiles."""
        apm = data.get("apm", {})
        requests = apm.get("requests", {})
        latency = requests.get("latency", {})
        
        p50 = latency.get("p50_ms", 0)
        p95 = latency.get("p95_ms", 0)
        p99 = latency.get("p99_ms", 0)
        avg = latency.get("avg_ms", 0)
        
        # Check against thresholds
        p50_target = self.latency_thresholds.get("p50_target", 100)
        p95_target = self.latency_thresholds.get("p95_target", 500)
        p99_target = self.latency_thresholds.get("p99_target", 1000)
        
        p50_status = "healthy" if p50 <= p50_target else "degraded"
        p95_status = "healthy" if p95 <= p95_target else ("warning" if p95 <= p95_target * 2 else "critical")
        p99_status = "healthy" if p99 <= p99_target else ("warning" if p99 <= p99_target * 2 else "critical")
        
        # Overall latency status
        if all(s == "healthy" for s in [p50_status, p95_status, p99_status]):
            overall_status = "healthy"
        elif "critical" in [p50_status, p95_status, p99_status]:
            overall_status = "critical"
        else:
            overall_status = "warning"
        
        return {
            "p50_ms": round(p50, 2),
            "p95_ms": round(p95, 2),
            "p99_ms": round(p99, 2),
            "avg_ms": round(avg, 2),
            "max_ms": latency.get("max_ms", 0),
            "targets": {
                "p50_target_ms": p50_target,
                "p95_target_ms": p95_target,
                "p99_target_ms": p99_target,
            },
            "status": {
                "p50": p50_status,
                "p95": p95_status,
                "p99": p99_status,
                "overall": overall_status,
            },
            "meets_slo": {
                "p50": p50 <= p50_target,
                "p95": p95 <= p95_target,
                "p99": p99 <= p99_target,
            },
        }
    
    def _calculate_error_rate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate error rate metrics."""
        apm = data.get("apm", {})
        requests = apm.get("requests", {})
        errors = apm.get("errors", {})
        
        total = requests.get("total", 0)
        failed = requests.get("failed", 0)
        total_exceptions = errors.get("total_exceptions", 0)
        
        # Calculate error rate
        if total > 0:
            error_rate = ((failed + total_exceptions) / total) * 100
        else:
            error_rate = 0
        
        # Check against thresholds
        target = self.error_rate_thresholds.get("target", 0.1)
        warning = self.error_rate_thresholds.get("warning", 1.0)
        critical = self.error_rate_thresholds.get("critical", 5.0)
        
        if error_rate <= target:
            status = "healthy"
        elif error_rate <= warning:
            status = "warning"
        elif error_rate <= critical:
            status = "degraded"
        else:
            status = "critical"
        
        return {
            "rate_pct": round(error_rate, 4),
            "total_requests": total,
            "failed_requests": failed,
            "total_exceptions": total_exceptions,
            "errors_by_type": errors.get("by_type", {}),
            "thresholds": {
                "target": target,
                "warning": warning,
                "critical": critical,
            },
            "status": status,
            "meets_slo": error_rate <= target,
        }
    
    def _calculate_availability(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate availability metrics."""
        apm = data.get("apm", {})
        requests = apm.get("requests", {})
        availability_data = apm.get("availability", {})
        
        # Calculate from request success rate
        success_rate = requests.get("success_rate", 0)
        
        # Or use availability test results if available
        overall_availability = availability_data.get("overall_availability", success_rate)
        
        # Check against thresholds
        target = self.availability_thresholds.get("target", 99.9)
        warning = self.availability_thresholds.get("warning", 99.5)
        critical = self.availability_thresholds.get("critical", 99.0)
        
        if overall_availability >= target:
            status = "healthy"
        elif overall_availability >= warning:
            status = "warning"
        elif overall_availability >= critical:
            status = "degraded"
        else:
            status = "critical"
        
        # Calculate downtime in the period
        period_hours = data.get("period_hours", 24)
        downtime_minutes = (100 - overall_availability) / 100 * period_hours * 60
        
        return {
            "availability_pct": round(overall_availability, 4),
            "downtime_minutes": round(downtime_minutes, 2),
            "period_hours": period_hours,
            "thresholds": {
                "target": target,
                "warning": warning,
                "critical": critical,
            },
            "status": status,
            "meets_slo": overall_availability >= target,
            "synthetic_tests": availability_data.get("tests", []),
        }
    
    def _calculate_request_volume(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate request volume metrics."""
        apm = data.get("apm", {})
        requests = apm.get("requests", {})
        
        total = requests.get("total", 0)
        period_hours = data.get("period_hours", 24)
        
        return {
            "total_requests": total,
            "requests_per_minute": round(requests.get("requests_per_minute", total / (period_hours * 60)), 2),
            "requests_per_second": round(total / (period_hours * 3600), 2),
            "peak_rpm": 0,  # Would need time series data
            "period_hours": period_hours,
        }
    
    def _calculate_dependency_health(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate dependency health metrics."""
        apm = data.get("apm", {})
        deps = apm.get("dependencies", {})
        
        dependencies = deps.get("dependencies", [])
        
        if not dependencies:
            return {
                "total_dependencies": 0,
                "healthy": 0,
                "degraded": 0,
                "status": "unknown",
            }
        
        # Evaluate each dependency
        healthy = 0
        degraded = 0
        unhealthy = 0
        
        for dep in dependencies:
            failure_rate = dep.get("failure_rate", 0)
            p95_latency = dep.get("p95_duration_ms", 0)
            
            if failure_rate < 1 and p95_latency < 1000:
                healthy += 1
            elif failure_rate < 5 and p95_latency < 5000:
                degraded += 1
            else:
                unhealthy += 1
        
        total = len(dependencies)
        healthy_pct = (healthy / total) * 100 if total > 0 else 0
        
        if healthy_pct >= 90:
            status = "healthy"
        elif healthy_pct >= 70:
            status = "warning"
        else:
            status = "critical"
        
        return {
            "total_dependencies": total,
            "healthy": healthy,
            "degraded": degraded,
            "unhealthy": unhealthy,
            "healthy_pct": round(healthy_pct, 2),
            "status": status,
            "top_dependencies": dependencies[:5],
        }
    
    def _calculate_reliability_score(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall reliability score."""
        # Component scores (0-100)
        scores = {}
        
        # Latency score
        latency = metrics.get("latency", {})
        p95 = latency.get("p95_ms", 0)
        p95_target = latency.get("targets", {}).get("p95_target_ms", 500)
        latency_ratio = min(p95 / max(p95_target, 1), 2)  # Cap at 2x
        scores["latency"] = max(0, 100 - (latency_ratio - 1) * 100) if latency_ratio > 0 else 100
        
        # Error rate score
        error_rate = metrics.get("error_rate", {})
        rate = error_rate.get("rate_pct", 0)
        target = error_rate.get("thresholds", {}).get("target", 0.1)
        error_ratio = rate / max(target, 0.001)
        scores["error_rate"] = max(0, 100 - (error_ratio - 1) * 50) if error_ratio > 0 else 100
        
        # Availability score
        availability = metrics.get("availability", {})
        avail_pct = availability.get("availability_pct", 99)
        target_avail = availability.get("thresholds", {}).get("target", 99.9)
        avail_gap = max(0, target_avail - avail_pct)
        scores["availability"] = max(0, 100 - avail_gap * 100)
        
        # Dependency score
        deps = metrics.get("dependencies", {})
        scores["dependencies"] = deps.get("healthy_pct", 100)
        
        # Calculate weighted overall score
        weights = {
            "availability": 0.35,
            "error_rate": 0.25,
            "latency": 0.25,
            "dependencies": 0.15,
        }
        
        overall = sum(scores.get(k, 0) * v for k, v in weights.items())
        
        # Determine status
        if overall >= 95:
            status = "excellent"
        elif overall >= 85:
            status = "healthy"
        elif overall >= 70:
            status = "warning"
        else:
            status = "critical"
        
        return {
            "score": round(overall, 2),
            "status": status,
            "component_scores": {k: round(v, 2) for k, v in scores.items()},
            "weights": weights,
            "meets_all_slos": all([
                latency.get("meets_slo", {}).get("p95", False),
                error_rate.get("meets_slo", False),
                availability.get("meets_slo", False),
            ]),
        }
