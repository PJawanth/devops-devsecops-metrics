"""
Threshold Management
Manages metric thresholds for alerting and reporting.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class ThresholdEvaluator:
    """Evaluates metrics against configurable thresholds."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Default thresholds by metric category
        self.thresholds = self._load_thresholds(config)
    
    def _load_thresholds(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Load threshold configuration."""
        return {
            "dora": config.get("dora", {
                "deployment_frequency": {
                    "warning": 1,    # < 1/week
                    "critical": 0.25,  # < 1/month
                    "direction": "higher_is_better",
                },
                "lead_time_hours": {
                    "warning": 168,   # > 1 week
                    "critical": 720,  # > 1 month
                    "direction": "lower_is_better",
                },
                "change_failure_rate": {
                    "warning": 15,
                    "critical": 30,
                    "direction": "lower_is_better",
                },
                "time_to_restore_hours": {
                    "warning": 24,
                    "critical": 168,
                    "direction": "lower_is_better",
                },
            }),
            "security": config.get("security", {
                "critical_vulnerabilities": {
                    "warning": 1,
                    "critical": 5,
                    "direction": "lower_is_better",
                },
                "high_vulnerabilities": {
                    "warning": 5,
                    "critical": 20,
                    "direction": "lower_is_better",
                },
                "security_score": {
                    "warning": 70,
                    "critical": 50,
                    "direction": "higher_is_better",
                },
            }),
            "reliability": config.get("reliability", {
                "availability_pct": {
                    "warning": 99.5,
                    "critical": 99.0,
                    "direction": "higher_is_better",
                },
                "error_rate_pct": {
                    "warning": 1.0,
                    "critical": 5.0,
                    "direction": "lower_is_better",
                },
                "latency_p95_ms": {
                    "warning": 500,
                    "critical": 2000,
                    "direction": "lower_is_better",
                },
            }),
            "infrastructure": config.get("infrastructure", {
                "cpu_usage_pct": {
                    "warning": 70,
                    "critical": 90,
                    "direction": "lower_is_better",
                },
                "memory_usage_pct": {
                    "warning": 80,
                    "critical": 95,
                    "direction": "lower_is_better",
                },
                "disk_usage_pct": {
                    "warning": 80,
                    "critical": 90,
                    "direction": "lower_is_better",
                },
            }),
            "cost": config.get("cost", {
                "budget_consumption_pct": {
                    "warning": 80,
                    "critical": 100,
                    "direction": "lower_is_better",
                },
            }),
        }
    
    def evaluate_all(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate all metrics against thresholds.
        
        Args:
            metrics: Dictionary containing all calculated metrics
            
        Returns:
            Evaluation results with status for each metric
        """
        result = {
            "evaluated_at": datetime.utcnow().isoformat(),
            "evaluations": {},
            "summary": {
                "total_metrics": 0,
                "healthy": 0,
                "warning": 0,
                "critical": 0,
            },
            "alerts": [],
        }
        
        try:
            # Evaluate DORA metrics
            if "dora" in metrics:
                result["evaluations"]["dora"] = self._evaluate_dora(metrics["dora"])
            
            # Evaluate security metrics
            if "devsecops" in metrics:
                result["evaluations"]["security"] = self._evaluate_security(metrics["devsecops"])
            
            # Evaluate app reliability
            if "app_reliability" in metrics:
                result["evaluations"]["reliability"] = self._evaluate_reliability(metrics["app_reliability"])
            
            # Evaluate infrastructure
            if "infra_reliability" in metrics:
                result["evaluations"]["infrastructure"] = self._evaluate_infrastructure(metrics["infra_reliability"])
            
            # Aggregate summary
            result["summary"] = self._aggregate_summary(result["evaluations"])
            
            # Generate alerts
            result["alerts"] = self._generate_alerts(result["evaluations"])
            
        except Exception as e:
            logger.error(f"Error evaluating thresholds: {e}")
            result["error"] = str(e)
        
        return result
    
    def _evaluate_metric(self, value: float, threshold_config: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate a single metric against thresholds."""
        warning = threshold_config.get("warning")
        critical = threshold_config.get("critical")
        direction = threshold_config.get("direction", "lower_is_better")
        
        if direction == "lower_is_better":
            if value >= critical:
                status = "critical"
            elif value >= warning:
                status = "warning"
            else:
                status = "healthy"
        else:  # higher_is_better
            if value <= critical:
                status = "critical"
            elif value <= warning:
                status = "warning"
            else:
                status = "healthy"
        
        return {
            "value": value,
            "warning_threshold": warning,
            "critical_threshold": critical,
            "status": status,
            "direction": direction,
        }
    
    def _evaluate_dora(self, dora: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate DORA metrics."""
        evaluations = {}
        thresholds = self.thresholds.get("dora", {})
        
        # Deployment Frequency
        df = dora.get("deployment_frequency", {})
        if "value" in df:
            evaluations["deployment_frequency"] = self._evaluate_metric(
                df["value"],
                thresholds.get("deployment_frequency", {})
            )
        
        # Lead Time
        lt = dora.get("lead_time_for_changes", {})
        if "value" in lt:
            evaluations["lead_time_hours"] = self._evaluate_metric(
                lt["value"],
                thresholds.get("lead_time_hours", {})
            )
        
        # Change Failure Rate
        cfr = dora.get("change_failure_rate", {})
        if "value" in cfr:
            evaluations["change_failure_rate"] = self._evaluate_metric(
                cfr["value"],
                thresholds.get("change_failure_rate", {})
            )
        
        # Time to Restore
        ttr = dora.get("time_to_restore", {})
        if "value" in ttr:
            evaluations["time_to_restore_hours"] = self._evaluate_metric(
                ttr["value"],
                thresholds.get("time_to_restore_hours", {})
            )
        
        return evaluations
    
    def _evaluate_security(self, security: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate security metrics."""
        evaluations = {}
        thresholds = self.thresholds.get("security", {})
        
        vulns = security.get("vulnerabilities", {})
        by_severity = vulns.get("by_severity", {})
        
        # Critical vulnerabilities
        if "critical" in by_severity:
            evaluations["critical_vulnerabilities"] = self._evaluate_metric(
                by_severity["critical"],
                thresholds.get("critical_vulnerabilities", {})
            )
        
        # High vulnerabilities
        if "high" in by_severity:
            evaluations["high_vulnerabilities"] = self._evaluate_metric(
                by_severity["high"],
                thresholds.get("high_vulnerabilities", {})
            )
        
        # Security score
        score = security.get("security_score", {})
        if "overall_score" in score:
            evaluations["security_score"] = self._evaluate_metric(
                score["overall_score"],
                thresholds.get("security_score", {})
            )
        
        return evaluations
    
    def _evaluate_reliability(self, reliability: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate reliability metrics."""
        evaluations = {}
        thresholds = self.thresholds.get("reliability", {})
        
        # Availability
        avail = reliability.get("availability", {})
        if "availability_pct" in avail:
            evaluations["availability_pct"] = self._evaluate_metric(
                avail["availability_pct"],
                thresholds.get("availability_pct", {})
            )
        
        # Error rate
        error = reliability.get("error_rate", {})
        if "rate_pct" in error:
            evaluations["error_rate_pct"] = self._evaluate_metric(
                error["rate_pct"],
                thresholds.get("error_rate_pct", {})
            )
        
        # Latency
        latency = reliability.get("latency", {})
        if "p95_ms" in latency:
            evaluations["latency_p95_ms"] = self._evaluate_metric(
                latency["p95_ms"],
                thresholds.get("latency_p95_ms", {})
            )
        
        return evaluations
    
    def _evaluate_infrastructure(self, infra: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate infrastructure metrics."""
        evaluations = {}
        thresholds = self.thresholds.get("infrastructure", {})
        
        saturation = infra.get("saturation", {}).get("by_resource", {})
        
        # CPU
        cpu = saturation.get("cpu", {})
        if "usage_pct" in cpu:
            evaluations["cpu_usage_pct"] = self._evaluate_metric(
                cpu["usage_pct"],
                thresholds.get("cpu_usage_pct", {})
            )
        
        # Memory
        mem = saturation.get("memory", {})
        if "usage_pct" in mem:
            evaluations["memory_usage_pct"] = self._evaluate_metric(
                mem["usage_pct"],
                thresholds.get("memory_usage_pct", {})
            )
        
        # Disk
        disk = saturation.get("disk", {})
        if "usage_pct" in disk:
            evaluations["disk_usage_pct"] = self._evaluate_metric(
                disk["usage_pct"],
                thresholds.get("disk_usage_pct", {})
            )
        
        return evaluations
    
    def _aggregate_summary(self, evaluations: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate evaluation summary."""
        summary = {
            "total_metrics": 0,
            "healthy": 0,
            "warning": 0,
            "critical": 0,
        }
        
        for category, metrics in evaluations.items():
            for metric_name, evaluation in metrics.items():
                summary["total_metrics"] += 1
                status = evaluation.get("status", "unknown")
                if status == "healthy":
                    summary["healthy"] += 1
                elif status == "warning":
                    summary["warning"] += 1
                elif status == "critical":
                    summary["critical"] += 1
        
        # Calculate health percentage
        if summary["total_metrics"] > 0:
            summary["health_pct"] = round(
                (summary["healthy"] / summary["total_metrics"]) * 100, 2
            )
        else:
            summary["health_pct"] = 100
        
        # Overall status
        if summary["critical"] > 0:
            summary["overall_status"] = "critical"
        elif summary["warning"] > 0:
            summary["overall_status"] = "warning"
        else:
            summary["overall_status"] = "healthy"
        
        return summary
    
    def _generate_alerts(self, evaluations: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate alerts for threshold violations."""
        alerts = []
        
        for category, metrics in evaluations.items():
            for metric_name, evaluation in metrics.items():
                if evaluation.get("status") in ["warning", "critical"]:
                    alerts.append({
                        "category": category,
                        "metric": metric_name,
                        "value": evaluation.get("value"),
                        "threshold": (
                            evaluation.get("critical_threshold")
                            if evaluation.get("status") == "critical"
                            else evaluation.get("warning_threshold")
                        ),
                        "severity": evaluation.get("status"),
                        "message": self._format_alert_message(
                            category, metric_name, evaluation
                        ),
                    })
        
        # Sort by severity (critical first)
        alerts.sort(key=lambda x: 0 if x["severity"] == "critical" else 1)
        
        return alerts
    
    def _format_alert_message(
        self, category: str, metric: str, evaluation: Dict[str, Any]
    ) -> str:
        """Format an alert message."""
        status = evaluation.get("status", "unknown")
        value = evaluation.get("value", 0)
        direction = evaluation.get("direction", "lower_is_better")
        threshold = (
            evaluation.get("critical_threshold")
            if status == "critical"
            else evaluation.get("warning_threshold")
        )
        
        comparator = ">" if direction == "lower_is_better" else "<"
        
        return (
            f"{category.title()} - {metric}: {value} {comparator} "
            f"threshold {threshold} ({status})"
        )
    
    def update_threshold(
        self, category: str, metric: str, warning: float, critical: float
    ) -> bool:
        """Update a specific threshold."""
        if category in self.thresholds and metric in self.thresholds[category]:
            self.thresholds[category][metric]["warning"] = warning
            self.thresholds[category][metric]["critical"] = critical
            logger.info(f"Updated threshold: {category}/{metric}")
            return True
        return False
    
    def get_thresholds(self) -> Dict[str, Any]:
        """Get all configured thresholds."""
        return self.thresholds
