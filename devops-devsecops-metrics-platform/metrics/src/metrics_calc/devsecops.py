"""
DevSecOps Metrics Calculator
Calculates security-related DevOps metrics from collected data.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class DevSecOpsCalculator:
    """Calculator for DevSecOps metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Vulnerability SLA (hours to remediate)
        self.vuln_sla = config.get("vulnerability_sla", {
            "critical": 24,
            "high": 72,
            "medium": 168,
            "low": 720,
        })
        
        # Scan coverage targets
        self.scan_coverage_targets = config.get("scan_coverage", {
            "sast": 100,
            "dast": 80,
            "sca": 100,
            "secrets": 100,
        })
        
        # Policy compliance target
        self.policy_compliance_target = config.get("policy_compliance_target", 95)
    
    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate DevSecOps metrics from collected data.
        
        Args:
            data: Dictionary containing collected security data
            
        Returns:
            Dictionary containing DevSecOps metrics
        """
        result = {
            "calculated_at": datetime.utcnow().isoformat(),
        }
        
        try:
            # Calculate Vulnerability Metrics
            result["vulnerabilities"] = self._calculate_vulnerability_metrics(data)
            
            # Calculate MTTR by Severity
            result["mttr_by_severity"] = self._calculate_mttr_by_severity(data)
            
            # Calculate SLA Compliance
            result["sla_compliance"] = self._calculate_sla_compliance(data)
            
            # Calculate Security Scan Coverage
            result["scan_coverage"] = self._calculate_scan_coverage(data)
            
            # Calculate Security Debt
            result["security_debt"] = self._calculate_security_debt(data)
            
            # Calculate Policy Compliance
            result["policy_compliance"] = self._calculate_policy_compliance(data)
            
            # Calculate overall security score
            result["security_score"] = self._calculate_security_score(result)
            
        except Exception as e:
            logger.error(f"Error calculating DevSecOps metrics: {e}")
            result["error"] = str(e)
        
        return result
    
    def _calculate_vulnerability_metrics(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate vulnerability metrics."""
        security = data.get("security", {})
        summary = security.get("summary", {})
        severity_dist = security.get("severity_distribution", {})
        
        # Total vulnerabilities by state
        total_open = (
            summary.get("open_critical", 0) +
            summary.get("open_high", 0) +
            summary.get("open_medium", 0) +
            summary.get("open_low", 0)
        )
        
        # Risk score calculation
        # Weighted by severity
        risk_score = (
            summary.get("open_critical", 0) * 10 +
            summary.get("open_high", 0) * 5 +
            summary.get("open_medium", 0) * 2 +
            summary.get("open_low", 0) * 1
        )
        
        # Normalize to 0-100 scale (assuming max reasonable is 500)
        normalized_risk = min(100, (risk_score / 5))
        
        return {
            "total_open": total_open,
            "by_severity": {
                "critical": summary.get("open_critical", 0),
                "high": summary.get("open_high", 0),
                "medium": summary.get("open_medium", 0),
                "low": summary.get("open_low", 0),
            },
            "total_dependabot": summary.get("total_dependabot_alerts", 0),
            "total_code_scanning": summary.get("total_code_scanning_alerts", 0),
            "total_secret_scanning": summary.get("total_secret_scanning_alerts", 0),
            "severity_distribution": severity_dist,
            "risk_score": round(risk_score, 2),
            "normalized_risk": round(normalized_risk, 2),
        }
    
    def _calculate_mttr_by_severity(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate Mean Time to Remediate by severity."""
        security = data.get("security", {})
        mttr = security.get("mttr_by_severity", {})
        
        results = {}
        
        for severity in ["critical", "high", "medium", "low"]:
            mttr_hours = mttr.get(severity, 0)
            sla_hours = self.vuln_sla.get(severity, 24)
            
            if mttr_hours > 0:
                sla_met = mttr_hours <= sla_hours
                sla_ratio = mttr_hours / sla_hours
            else:
                sla_met = True
                sla_ratio = 0
            
            results[severity] = {
                "mttr_hours": round(mttr_hours, 2),
                "sla_hours": sla_hours,
                "sla_met": sla_met,
                "sla_ratio": round(sla_ratio, 2),
            }
        
        return results
    
    def _calculate_sla_compliance(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate SLA compliance for vulnerability remediation."""
        security = data.get("security", {})
        alerts = security.get("alerts", {}).get("dependabot", [])
        
        # Track SLA compliance by severity
        compliance = {
            "critical": {"total": 0, "within_sla": 0, "breached": 0},
            "high": {"total": 0, "within_sla": 0, "breached": 0},
            "medium": {"total": 0, "within_sla": 0, "breached": 0},
            "low": {"total": 0, "within_sla": 0, "breached": 0},
        }
        
        for alert in alerts:
            severity = alert.get("severity", "low")
            fix_hours = alert.get("time_to_fix_hours")
            state = alert.get("state", "open")
            
            if severity not in compliance:
                continue
            
            if state == "fixed" and fix_hours is not None:
                compliance[severity]["total"] += 1
                sla = self.vuln_sla.get(severity, 24)
                
                if fix_hours <= sla:
                    compliance[severity]["within_sla"] += 1
                else:
                    compliance[severity]["breached"] += 1
        
        # Calculate compliance percentages
        for severity in compliance:
            total = compliance[severity]["total"]
            if total > 0:
                compliance[severity]["compliance_pct"] = round(
                    (compliance[severity]["within_sla"] / total) * 100, 2
                )
            else:
                compliance[severity]["compliance_pct"] = 100
        
        # Overall compliance
        total_all = sum(c["total"] for c in compliance.values())
        within_all = sum(c["within_sla"] for c in compliance.values())
        overall_pct = (within_all / total_all * 100) if total_all > 0 else 100
        
        return {
            "by_severity": compliance,
            "overall_compliance_pct": round(overall_pct, 2),
            "total_fixed": total_all,
            "within_sla": within_all,
            "breached": total_all - within_all,
        }
    
    def _calculate_scan_coverage(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate security scan coverage."""
        # This would typically come from pipeline data
        # For now, we infer from the presence of alerts
        security = data.get("security", {})
        summary = security.get("summary", {})
        
        # Infer coverage from whether we have data
        coverage = {
            "sast": {
                "enabled": summary.get("total_code_scanning_alerts", 0) >= 0,
                "coverage_pct": 100 if summary.get("total_code_scanning_alerts", 0) >= 0 else 0,
                "target_pct": self.scan_coverage_targets.get("sast", 100),
            },
            "sca": {
                "enabled": summary.get("total_dependabot_alerts", 0) >= 0,
                "coverage_pct": 100 if summary.get("total_dependabot_alerts", 0) >= 0 else 0,
                "target_pct": self.scan_coverage_targets.get("sca", 100),
            },
            "secrets": {
                "enabled": summary.get("total_secret_scanning_alerts", 0) >= 0,
                "coverage_pct": 100 if summary.get("total_secret_scanning_alerts", 0) >= 0 else 0,
                "target_pct": self.scan_coverage_targets.get("secrets", 100),
            },
            "dast": {
                "enabled": False,  # Would need separate configuration
                "coverage_pct": 0,
                "target_pct": self.scan_coverage_targets.get("dast", 80),
            },
        }
        
        # Calculate meets target
        for scan_type in coverage:
            coverage[scan_type]["meets_target"] = (
                coverage[scan_type]["coverage_pct"] >= coverage[scan_type]["target_pct"]
            )
        
        # Overall coverage
        total_coverage = sum(c["coverage_pct"] for c in coverage.values()) / len(coverage)
        
        return {
            "by_scan_type": coverage,
            "overall_coverage_pct": round(total_coverage, 2),
            "all_targets_met": all(c["meets_target"] for c in coverage.values()),
        }
    
    def _calculate_security_debt(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate security debt (aging vulnerabilities)."""
        security = data.get("security", {})
        alerts = security.get("alerts", {}).get("dependabot", [])
        
        now = datetime.utcnow()
        aging = {
            "0-7_days": {"count": 0, "critical": 0, "high": 0},
            "8-30_days": {"count": 0, "critical": 0, "high": 0},
            "31-90_days": {"count": 0, "critical": 0, "high": 0},
            "90+_days": {"count": 0, "critical": 0, "high": 0},
        }
        
        for alert in alerts:
            if alert.get("state") != "open":
                continue
            
            created_str = alert.get("created_at")
            if not created_str:
                continue
            
            try:
                created = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
                age_days = (now - created.replace(tzinfo=None)).days
            except:
                continue
            
            severity = alert.get("severity", "low")
            
            if age_days <= 7:
                bucket = "0-7_days"
            elif age_days <= 30:
                bucket = "8-30_days"
            elif age_days <= 90:
                bucket = "31-90_days"
            else:
                bucket = "90+_days"
            
            aging[bucket]["count"] += 1
            if severity == "critical":
                aging[bucket]["critical"] += 1
            elif severity == "high":
                aging[bucket]["high"] += 1
        
        # Calculate debt score (higher is worse)
        debt_score = (
            aging["0-7_days"]["count"] * 1 +
            aging["8-30_days"]["count"] * 2 +
            aging["31-90_days"]["count"] * 5 +
            aging["90+_days"]["count"] * 10
        )
        
        # Add extra weight for critical/high severity aging
        debt_score += (
            aging["31-90_days"]["critical"] * 10 +
            aging["90+_days"]["critical"] * 20 +
            aging["31-90_days"]["high"] * 5 +
            aging["90+_days"]["high"] * 10
        )
        
        return {
            "aging_buckets": aging,
            "debt_score": debt_score,
            "oldest_vulnerabilities": self._get_oldest_vulnerabilities(alerts, 5),
            "status": "healthy" if debt_score < 50 else ("warning" if debt_score < 100 else "critical"),
        }
    
    def _get_oldest_vulnerabilities(self, alerts: List[Dict], limit: int) -> List[Dict]:
        """Get the oldest open vulnerabilities."""
        open_alerts = [a for a in alerts if a.get("state") == "open"]
        
        # Sort by created date
        sorted_alerts = sorted(
            open_alerts,
            key=lambda x: x.get("created_at", ""),
        )
        
        return [
            {
                "package": a.get("package"),
                "severity": a.get("severity"),
                "created_at": a.get("created_at"),
                "repository": a.get("repository"),
            }
            for a in sorted_alerts[:limit]
        ]
    
    def _calculate_policy_compliance(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate policy compliance metrics."""
        security = data.get("security", {})
        
        # This would come from GitHub branch protection, CODEOWNERS, etc.
        # For now, provide placeholder structure
        return {
            "branch_protection": {
                "enabled": True,
                "require_reviews": True,
                "require_status_checks": True,
                "compliance_pct": 100,
            },
            "code_owners": {
                "enabled": True,
                "coverage_pct": 80,
            },
            "signed_commits": {
                "enabled": False,
                "percentage": 0,
            },
            "overall_compliance_pct": 75,
            "target_pct": self.policy_compliance_target,
            "meets_target": 75 >= self.policy_compliance_target,
        }
    
    def _calculate_security_score(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall security score."""
        # Component scores (0-100)
        scores = {}
        
        # Vulnerability score (inverse of normalized risk)
        vuln = metrics.get("vulnerabilities", {})
        scores["vulnerabilities"] = 100 - vuln.get("normalized_risk", 0)
        
        # SLA compliance score
        sla = metrics.get("sla_compliance", {})
        scores["sla_compliance"] = sla.get("overall_compliance_pct", 0)
        
        # Scan coverage score
        coverage = metrics.get("scan_coverage", {})
        scores["scan_coverage"] = coverage.get("overall_coverage_pct", 0)
        
        # Security debt score (inverse)
        debt = metrics.get("security_debt", {})
        debt_score = debt.get("debt_score", 0)
        scores["security_debt"] = max(0, 100 - debt_score)
        
        # Policy compliance score
        policy = metrics.get("policy_compliance", {})
        scores["policy_compliance"] = policy.get("overall_compliance_pct", 0)
        
        # Calculate weighted overall score
        weights = {
            "vulnerabilities": 0.30,
            "sla_compliance": 0.25,
            "scan_coverage": 0.15,
            "security_debt": 0.15,
            "policy_compliance": 0.15,
        }
        
        overall = sum(scores.get(k, 0) * v for k, v in weights.items())
        
        # Determine grade
        if overall >= 90:
            grade = "A"
        elif overall >= 80:
            grade = "B"
        elif overall >= 70:
            grade = "C"
        elif overall >= 60:
            grade = "D"
        else:
            grade = "F"
        
        return {
            "overall_score": round(overall, 2),
            "grade": grade,
            "component_scores": scores,
            "weights": weights,
            "status": "healthy" if overall >= 80 else ("warning" if overall >= 60 else "critical"),
        }
