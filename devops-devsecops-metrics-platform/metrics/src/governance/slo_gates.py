"""
SLO Gates
Implements SLO-based deployment gates and checks.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class SLOGate:
    """SLO-based gate for deployment decisions."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Gate configuration
        self.enabled = config.get("enabled", True)
        self.mode = config.get("mode", "advisory")  # advisory, blocking
        
        # SLO requirements for gate pass
        self.requirements = config.get("requirements", {
            "error_budget_remaining_pct": 25,
            "availability_pct": 99.5,
            "error_rate_max_pct": 1.0,
            "latency_p95_max_ms": 1000,
        })
        
        # Exemptions
        self.exemptions = config.get("exemptions", {
            "hotfix": True,          # Allow hotfixes through
            "rollback": True,        # Allow rollbacks through
            "security_patch": True,  # Allow security patches
        })
    
    def evaluate(
        self,
        slo_metrics: Dict[str, Any],
        deployment_type: str = "regular",
        override_reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Evaluate SLO gate for a deployment.
        
        Args:
            slo_metrics: Current SLO metrics
            deployment_type: Type of deployment (regular, hotfix, rollback, security_patch)
            override_reason: Optional reason for override
            
        Returns:
            Gate evaluation result
        """
        result = {
            "evaluated_at": datetime.utcnow().isoformat(),
            "gate_enabled": self.enabled,
            "mode": self.mode,
            "deployment_type": deployment_type,
        }
        
        # Check if gate is enabled
        if not self.enabled:
            result["decision"] = "pass"
            result["reason"] = "Gate is disabled"
            return result
        
        # Check for exemptions
        if self._check_exemption(deployment_type):
            result["decision"] = "pass"
            result["reason"] = f"Exempted deployment type: {deployment_type}"
            result["exempted"] = True
            return result
        
        # Check for override
        if override_reason:
            result["decision"] = "pass" if self.mode == "advisory" else "warning"
            result["reason"] = f"Override requested: {override_reason}"
            result["override"] = True
            return result
        
        # Evaluate SLO requirements
        checks = self._evaluate_requirements(slo_metrics)
        result["checks"] = checks
        
        # Determine overall decision
        failed_checks = [c for c in checks if not c["passed"]]
        
        if not failed_checks:
            result["decision"] = "pass"
            result["reason"] = "All SLO requirements met"
        else:
            if self.mode == "blocking":
                result["decision"] = "block"
                result["reason"] = f"{len(failed_checks)} SLO requirement(s) not met"
            else:
                result["decision"] = "warning"
                result["reason"] = f"Advisory: {len(failed_checks)} SLO requirement(s) not met"
        
        result["passed_checks"] = len(checks) - len(failed_checks)
        result["failed_checks"] = len(failed_checks)
        result["total_checks"] = len(checks)
        
        # Add recommendations
        result["recommendations"] = self._generate_recommendations(
            failed_checks, slo_metrics
        )
        
        return result
    
    def _check_exemption(self, deployment_type: str) -> bool:
        """Check if deployment type is exempted."""
        return self.exemptions.get(deployment_type, False)
    
    def _evaluate_requirements(self, slo_metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Evaluate all SLO requirements."""
        checks = []
        
        # Error Budget Check
        error_budget = slo_metrics.get("error_budget", {})
        budget_remaining = error_budget.get("budget_remaining_pct", 100)
        min_budget = self.requirements.get("error_budget_remaining_pct", 25)
        
        checks.append({
            "name": "Error Budget",
            "requirement": f">= {min_budget}% remaining",
            "actual": f"{budget_remaining}%",
            "passed": budget_remaining >= min_budget,
            "critical": budget_remaining <= 0,
        })
        
        # Availability Check
        availability = slo_metrics.get("availability_slo", {})
        actual_avail = availability.get("actual_pct", 100)
        min_avail = self.requirements.get("availability_pct", 99.5)
        
        checks.append({
            "name": "Availability",
            "requirement": f">= {min_avail}%",
            "actual": f"{actual_avail}%",
            "passed": actual_avail >= min_avail,
            "critical": actual_avail < 99.0,
        })
        
        # Error Rate Check
        error_rate = slo_metrics.get("error_rate_slo", {})
        actual_error = error_rate.get("actual_pct", 0)
        max_error = self.requirements.get("error_rate_max_pct", 1.0)
        
        checks.append({
            "name": "Error Rate",
            "requirement": f"<= {max_error}%",
            "actual": f"{actual_error}%",
            "passed": actual_error <= max_error,
            "critical": actual_error >= 5.0,
        })
        
        # Latency Check
        latency = slo_metrics.get("latency_slo", {})
        actual_p95 = latency.get("p95", {}).get("actual_ms", 0)
        max_latency = self.requirements.get("latency_p95_max_ms", 1000)
        
        checks.append({
            "name": "Latency P95",
            "requirement": f"<= {max_latency}ms",
            "actual": f"{actual_p95}ms",
            "passed": actual_p95 <= max_latency,
            "critical": actual_p95 >= max_latency * 2,
        })
        
        # Burn Rate Check (if available)
        burn_rate = slo_metrics.get("burn_rate", {})
        if burn_rate.get("is_fast_burning"):
            checks.append({
                "name": "Burn Rate",
                "requirement": "Not fast burning",
                "actual": f"Burn rate: {burn_rate.get('burn_rate', 0)}",
                "passed": False,
                "critical": True,
            })
        
        return checks
    
    def _generate_recommendations(
        self, failed_checks: List[Dict[str, Any]], slo_metrics: Dict[str, Any]
    ) -> List[str]:
        """Generate recommendations based on failed checks."""
        recommendations = []
        
        for check in failed_checks:
            name = check["name"]
            
            if name == "Error Budget":
                remaining = slo_metrics.get("error_budget", {}).get("budget_remaining_pct", 0)
                if remaining <= 0:
                    recommendations.append(
                        "Error budget is exhausted. Consider delaying deployment "
                        "until budget recovers or implementing additional safeguards."
                    )
                else:
                    recommendations.append(
                        f"Error budget is low ({remaining}%). Consider smaller, "
                        "lower-risk deployment or canary release."
                    )
            
            elif name == "Availability":
                recommendations.append(
                    "Availability is below threshold. Investigate and resolve "
                    "current stability issues before deploying."
                )
            
            elif name == "Error Rate":
                recommendations.append(
                    "Error rate is elevated. Fix existing errors before "
                    "introducing new changes."
                )
            
            elif name == "Latency P95":
                recommendations.append(
                    "Latency is high. Address performance issues before "
                    "adding new load."
                )
            
            elif name == "Burn Rate":
                recommendations.append(
                    "Error budget is burning fast. Stop deployments and "
                    "investigate the cause."
                )
        
        if not recommendations:
            recommendations.append("All SLO checks passed. Safe to proceed with deployment.")
        
        return recommendations
    
    def get_gate_status(self, slo_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get current gate status without evaluating for a specific deployment.
        
        Returns current SLO health and whether gate would pass.
        """
        evaluation = self.evaluate(slo_metrics)
        
        return {
            "gate_would_pass": evaluation.get("decision") == "pass",
            "mode": self.mode,
            "checks": evaluation.get("checks", []),
            "summary": {
                "passed": evaluation.get("passed_checks", 0),
                "failed": evaluation.get("failed_checks", 0),
                "total": evaluation.get("total_checks", 0),
            },
            "error_budget_status": slo_metrics.get("error_budget", {}).get("status"),
            "recommendations": evaluation.get("recommendations", []),
        }


class DeploymentGateManager:
    """Manages multiple SLO gates for different environments."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Create gates for different environments
        self.gates = {}
        
        environments = config.get("environments", {
            "development": {"enabled": False},
            "staging": {
                "enabled": True,
                "mode": "advisory",
                "requirements": {
                    "error_budget_remaining_pct": 10,
                    "availability_pct": 99.0,
                    "error_rate_max_pct": 2.0,
                    "latency_p95_max_ms": 2000,
                },
            },
            "production": {
                "enabled": True,
                "mode": "blocking",
                "requirements": {
                    "error_budget_remaining_pct": 25,
                    "availability_pct": 99.5,
                    "error_rate_max_pct": 1.0,
                    "latency_p95_max_ms": 1000,
                },
            },
        })
        
        for env_name, env_config in environments.items():
            self.gates[env_name] = SLOGate(env_config)
    
    def evaluate_deployment(
        self,
        environment: str,
        slo_metrics: Dict[str, Any],
        deployment_type: str = "regular",
        override_reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Evaluate deployment for a specific environment.
        
        Args:
            environment: Target environment
            slo_metrics: Current SLO metrics
            deployment_type: Type of deployment
            override_reason: Optional override reason
            
        Returns:
            Gate evaluation result
        """
        if environment not in self.gates:
            return {
                "decision": "pass",
                "reason": f"No gate configured for environment: {environment}",
            }
        
        gate = self.gates[environment]
        result = gate.evaluate(slo_metrics, deployment_type, override_reason)
        result["environment"] = environment
        
        return result
    
    def get_all_gate_statuses(self, slo_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Get status of all gates."""
        statuses = {}
        
        for env_name, gate in self.gates.items():
            statuses[env_name] = gate.get_gate_status(slo_metrics)
        
        return {
            "evaluated_at": datetime.utcnow().isoformat(),
            "environments": statuses,
        }
