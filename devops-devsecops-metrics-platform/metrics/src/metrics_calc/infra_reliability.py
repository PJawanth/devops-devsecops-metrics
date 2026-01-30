"""
Infrastructure Reliability Calculator
Calculates infra reliability metrics (saturation, resource health, capacity).
"""

from datetime import datetime
from typing import Any, Dict, List
import logging

logger = logging.getLogger(__name__)


class InfraReliabilityCalculator:
    """Calculator for infrastructure reliability metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Saturation thresholds (%)
        self.saturation_thresholds = config.get("saturation", {
            "cpu": {"warning": 70, "critical": 90},
            "memory": {"warning": 80, "critical": 95},
            "disk": {"warning": 80, "critical": 90},
            "network": {"warning": 70, "critical": 90},
        })
        
        # Pod health thresholds
        self.pod_health_thresholds = config.get("pod_health", {
            "restart_warning": 3,
            "restart_critical": 10,
        })
        
        # Node health
        self.node_health_threshold = config.get("node_health", {
            "ready_percentage": 100,
        })
    
    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate infrastructure reliability metrics.
        
        Args:
            data: Dictionary containing collected infra metrics
            
        Returns:
            Dictionary containing infra reliability metrics
        """
        result = {
            "calculated_at": datetime.utcnow().isoformat(),
        }
        
        try:
            # Calculate resource saturation
            result["saturation"] = self._calculate_saturation(data)
            
            # Calculate node health (if AKS/K8s)
            result["node_health"] = self._calculate_node_health(data)
            
            # Calculate pod health (if AKS/K8s)
            result["pod_health"] = self._calculate_pod_health(data)
            
            # Calculate VM health
            result["vm_health"] = self._calculate_vm_health(data)
            
            # Calculate capacity metrics
            result["capacity"] = self._calculate_capacity(data)
            
            # Calculate cost efficiency
            result["cost"] = self._calculate_cost_metrics(data)
            
            # Calculate security posture
            result["security"] = self._calculate_security_metrics(data)
            
            # Calculate overall infra health score
            result["health_score"] = self._calculate_health_score(result)
            
        except Exception as e:
            logger.error(f"Error calculating infra reliability: {e}")
            result["error"] = str(e)
        
        return result
    
    def _calculate_saturation(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate resource saturation metrics."""
        aks = data.get("aks", {})
        prometheus = data.get("prometheus", {})
        vm = data.get("vm", {})
        
        # Get utilization from various sources
        saturation = {}
        
        # CPU
        cpu_sources = [
            aks.get("utilization", {}).get("cpu", {}).get("usage_pct"),
            prometheus.get("cpu", {}).get("usage_avg"),
            vm.get("summary", {}).get("avg_cpu_pct"),
        ]
        cpu_pct = next((v for v in cpu_sources if v is not None), 0)
        saturation["cpu"] = self._evaluate_saturation("cpu", cpu_pct)
        
        # Memory
        mem_sources = [
            aks.get("utilization", {}).get("memory", {}).get("usage_pct"),
            prometheus.get("memory", {}).get("usage_pct"),
        ]
        mem_pct = next((v for v in mem_sources if v is not None), 0)
        saturation["memory"] = self._evaluate_saturation("memory", mem_pct)
        
        # Disk
        disk_sources = [
            prometheus.get("disk", {}).get("usage_pct"),
        ]
        disk_pct = next((v for v in disk_sources if v is not None), 0)
        saturation["disk"] = self._evaluate_saturation("disk", disk_pct)
        
        # Network (simplified - would need proper baseline)
        network_pct = 0  # Placeholder
        saturation["network"] = self._evaluate_saturation("network", network_pct)
        
        # Overall saturation status
        statuses = [s["status"] for s in saturation.values()]
        if "critical" in statuses:
            overall_status = "critical"
        elif "warning" in statuses:
            overall_status = "warning"
        else:
            overall_status = "healthy"
        
        return {
            "by_resource": saturation,
            "overall_status": overall_status,
            "critical_resources": [k for k, v in saturation.items() if v["status"] == "critical"],
            "warning_resources": [k for k, v in saturation.items() if v["status"] == "warning"],
        }
    
    def _evaluate_saturation(self, resource: str, usage_pct: float) -> Dict[str, Any]:
        """Evaluate saturation for a specific resource."""
        thresholds = self.saturation_thresholds.get(resource, {"warning": 70, "critical": 90})
        
        if usage_pct >= thresholds["critical"]:
            status = "critical"
        elif usage_pct >= thresholds["warning"]:
            status = "warning"
        else:
            status = "healthy"
        
        return {
            "usage_pct": round(usage_pct, 2),
            "warning_threshold": thresholds["warning"],
            "critical_threshold": thresholds["critical"],
            "status": status,
            "headroom_pct": round(100 - usage_pct, 2),
        }
    
    def _calculate_node_health(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate Kubernetes node health."""
        aks = data.get("aks", {})
        nodes = aks.get("nodes", {})
        
        if not nodes or "error" in nodes:
            return {"status": "unknown", "note": "No node data available"}
        
        total = nodes.get("total_nodes", 0)
        ready = nodes.get("ready_nodes", 0)
        not_ready = nodes.get("not_ready_nodes", 0)
        
        ready_pct = (ready / max(total, 1)) * 100
        target = self.node_health_threshold.get("ready_percentage", 100)
        
        if ready_pct >= target:
            status = "healthy"
        elif ready_pct >= 90:
            status = "warning"
        else:
            status = "critical"
        
        return {
            "total_nodes": total,
            "ready_nodes": ready,
            "not_ready_nodes": not_ready,
            "ready_pct": round(ready_pct, 2),
            "target_pct": target,
            "status": status,
            "meets_target": ready_pct >= target,
        }
    
    def _calculate_pod_health(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate Kubernetes pod health."""
        aks = data.get("aks", {})
        pods = aks.get("pods", {})
        
        if not pods or "error" in pods:
            return {"status": "unknown", "note": "No pod data available"}
        
        total = pods.get("total_pods", 0)
        running = pods.get("running_pods", 0)
        pending = pods.get("pending_pods", 0)
        failed = pods.get("failed_pods", 0)
        
        high_restart_pods = pods.get("high_restart_pods", [])
        pods_with_restarts = pods.get("pods_with_restarts", 0)
        
        running_pct = (running / max(total, 1)) * 100
        
        # Evaluate status
        restart_warning = self.pod_health_thresholds.get("restart_warning", 3)
        restart_critical = self.pod_health_thresholds.get("restart_critical", 10)
        
        critical_restart_pods = len([p for p in high_restart_pods if p.get("restart_count", 0) >= restart_critical])
        
        if failed > 0 or critical_restart_pods > 0:
            status = "critical"
        elif pending > 0 or len(high_restart_pods) > 0:
            status = "warning"
        else:
            status = "healthy"
        
        return {
            "total_pods": total,
            "running_pods": running,
            "pending_pods": pending,
            "failed_pods": failed,
            "running_pct": round(running_pct, 2),
            "pods_with_restarts": pods_with_restarts,
            "high_restart_pods": len(high_restart_pods),
            "status": status,
            "status_distribution": pods.get("status_distribution", {}),
        }
    
    def _calculate_vm_health(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate VM health metrics."""
        vm = data.get("vm", {})
        summary = vm.get("summary", {})
        
        if not summary:
            return {"status": "unknown", "note": "No VM data available"}
        
        return {
            "total_vms": summary.get("vm_count", 0),
            "healthy_vms": summary.get("healthy_vms", 0),
            "warning_vms": summary.get("warning_vms", 0),
            "critical_vms": summary.get("critical_vms", 0),
            "avg_cpu_pct": summary.get("avg_cpu_pct", 0),
            "status": summary.get("health_status", "unknown"),
        }
    
    def _calculate_capacity(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate capacity and scaling metrics."""
        aks = data.get("aks", {})
        utilization = aks.get("utilization", {})
        cluster_info = aks.get("cluster_info", {})
        
        cpu_usage = utilization.get("cpu", {}).get("usage_pct", 0)
        mem_usage = utilization.get("memory", {}).get("usage_pct", 0)
        
        # Estimate scaling need
        if cpu_usage > 80 or mem_usage > 80:
            scaling_recommendation = "scale_up"
            urgency = "high" if cpu_usage > 90 or mem_usage > 90 else "medium"
        elif cpu_usage < 30 and mem_usage < 30:
            scaling_recommendation = "scale_down"
            urgency = "low"
        else:
            scaling_recommendation = "maintain"
            urgency = "none"
        
        return {
            "cpu_utilization_pct": round(cpu_usage, 2),
            "memory_utilization_pct": round(mem_usage, 2),
            "total_nodes": cluster_info.get("total_nodes", 0),
            "node_pools": cluster_info.get("node_pools", []),
            "scaling_recommendation": scaling_recommendation,
            "urgency": urgency,
            "headroom": {
                "cpu_pct": round(100 - cpu_usage, 2),
                "memory_pct": round(100 - mem_usage, 2),
            },
        }
    
    def _calculate_cost_metrics(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate cost-related metrics."""
        cost = data.get("cost", {})
        summary = cost.get("summary", {})
        
        return {
            "current_month_cost": summary.get("current_month_cost", 0),
            "daily_burn_rate": summary.get("daily_burn_rate", 0),
            "projected_month_end": summary.get("projected_month_end", 0),
            "budget_status": summary.get("budget_status", "unknown"),
            "budget_consumption_pct": summary.get("budget_consumption_pct", 0),
            "top_service": summary.get("top_service", "Unknown"),
            "status": summary.get("health_status", "unknown"),
        }
    
    def _calculate_security_metrics(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate security posture metrics."""
        security = data.get("security", {})
        summary = security.get("summary", {})
        
        return {
            "secure_score_pct": summary.get("secure_score_pct", 0),
            "active_alerts": summary.get("active_alerts", 0),
            "unhealthy_recommendations": summary.get("unhealthy_recommendations", 0),
            "compliance_pct": summary.get("compliance_pct", 0),
            "status": summary.get("health_status", "unknown"),
            "issues": summary.get("issues", []),
        }
    
    def _calculate_health_score(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall infrastructure health score."""
        scores = {}
        
        # Saturation score
        saturation = metrics.get("saturation", {})
        critical = len(saturation.get("critical_resources", []))
        warning = len(saturation.get("warning_resources", []))
        scores["saturation"] = max(0, 100 - (critical * 30) - (warning * 10))
        
        # Node health score
        node_health = metrics.get("node_health", {})
        if node_health.get("status") == "healthy":
            scores["nodes"] = 100
        elif node_health.get("status") == "warning":
            scores["nodes"] = 70
        elif node_health.get("status") == "critical":
            scores["nodes"] = 30
        else:
            scores["nodes"] = 50  # Unknown
        
        # Pod health score
        pod_health = metrics.get("pod_health", {})
        if pod_health.get("status") == "healthy":
            scores["pods"] = 100
        elif pod_health.get("status") == "warning":
            scores["pods"] = 70
        else:
            scores["pods"] = 30
        
        # Security score
        security = metrics.get("security", {})
        scores["security"] = security.get("secure_score_pct", 50)
        
        # Cost score
        cost = metrics.get("cost", {})
        if cost.get("status") == "healthy":
            scores["cost"] = 100
        elif cost.get("status") == "warning":
            scores["cost"] = 70
        else:
            scores["cost"] = 50
        
        # Calculate weighted overall score
        weights = {
            "saturation": 0.30,
            "nodes": 0.20,
            "pods": 0.20,
            "security": 0.15,
            "cost": 0.15,
        }
        
        overall = sum(scores.get(k, 50) * v for k, v in weights.items())
        
        # Determine status
        if overall >= 90:
            status = "excellent"
        elif overall >= 75:
            status = "healthy"
        elif overall >= 60:
            status = "warning"
        else:
            status = "critical"
        
        return {
            "score": round(overall, 2),
            "status": status,
            "component_scores": {k: round(v, 2) for k, v in scores.items()},
            "weights": weights,
            "recommendations": self._generate_recommendations(metrics),
        }
    
    def _generate_recommendations(self, metrics: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on metrics."""
        recommendations = []
        
        # Saturation recommendations
        saturation = metrics.get("saturation", {})
        for resource in saturation.get("critical_resources", []):
            recommendations.append(f"Critical: {resource.upper()} saturation is critical. Consider scaling or optimization.")
        
        # Capacity recommendations
        capacity = metrics.get("capacity", {})
        if capacity.get("scaling_recommendation") == "scale_up":
            recommendations.append(f"Consider scaling up infrastructure. CPU/Memory headroom is low.")
        
        # Security recommendations
        security = metrics.get("security", {})
        if security.get("secure_score_pct", 100) < 70:
            recommendations.append("Improve security posture. Review and address security recommendations.")
        
        return recommendations
