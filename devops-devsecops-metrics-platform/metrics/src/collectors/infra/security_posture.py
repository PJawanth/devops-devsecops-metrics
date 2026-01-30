"""
Security Posture Collector
Collects security data from Azure Defender for Cloud and policy compliance.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..base import BaseCollector


class SecurityPostureCollector(BaseCollector):
    """Collector for Azure security posture and compliance data."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.subscription_id = config.get("subscription_id")
        self.resource_group = config.get("resource_group")
        
        self._security_client = None
        self._policy_client = None
    
    async def _get_clients(self):
        """Initialize Azure security clients lazily."""
        if self._security_client is None:
            try:
                from azure.identity import DefaultAzureCredential
                from azure.mgmt.security import SecurityCenter
                from azure.mgmt.policyinsights import PolicyInsightsClient
                
                credential = DefaultAzureCredential()
                
                if self.subscription_id:
                    self._security_client = SecurityCenter(
                        credential, 
                        self.subscription_id,
                        asc_location="centralus"  # Default location
                    )
                    self._policy_client = PolicyInsightsClient(credential)
            except Exception as e:
                self.logger.error(f"Failed to initialize security clients: {e}")
                raise
        
        return self._security_client, self._policy_client
    
    async def collect(self, hours: int = 24, **kwargs) -> Dict[str, Any]:
        """
        Collect security posture data.
        
        Args:
            hours: Number of hours to look back (for some metrics)
            
        Returns:
            Dictionary containing security posture data
        """
        if not self.subscription_id:
            return {"error": "No subscription ID configured"}
        
        try:
            await self._get_clients()
        except Exception as e:
            return {"error": str(e)}
        
        results = {
            "collected_at": datetime.utcnow().isoformat(),
            "subscription_id": self.subscription_id,
        }
        
        try:
            # Collect secure score
            results["secure_score"] = await self._collect_secure_score()
            
            # Collect security recommendations
            results["recommendations"] = await self._collect_recommendations()
            
            # Collect security alerts
            results["alerts"] = await self._collect_alerts()
            
            # Collect regulatory compliance
            results["compliance"] = await self._collect_compliance()
            
            # Collect policy compliance
            results["policy_compliance"] = await self._collect_policy_compliance()
            
            # Calculate summary
            results["summary"] = self._calculate_summary(results)
            
        except Exception as e:
            self.logger.error(f"Error collecting security data: {e}")
            results["error"] = str(e)
        
        return results
    
    async def _collect_secure_score(self) -> Dict[str, Any]:
        """Collect Azure Secure Score."""
        try:
            scores = list(self._security_client.secure_scores.list())
            
            if scores:
                score = scores[0]
                current = score.current.as_dict() if hasattr(score, 'current') else {}
                max_score = score.max.as_dict() if hasattr(score, 'max') else {}
                
                current_score = current.get("score", 0)
                max_score_value = max_score.get("score", 100)
                percentage = (current_score / max_score_value * 100) if max_score_value else 0
                
                return {
                    "current_score": current_score,
                    "max_score": max_score_value,
                    "percentage": round(percentage, 2),
                    "weight": score.weight if hasattr(score, 'weight') else 0,
                }
            
            return {"current_score": 0, "max_score": 100, "percentage": 0}
            
        except Exception as e:
            self.logger.error(f"Error collecting secure score: {e}")
            return {"error": str(e)}
    
    async def _collect_recommendations(self) -> Dict[str, Any]:
        """Collect security recommendations."""
        try:
            scope = f"/subscriptions/{self.subscription_id}"
            recommendations = list(self._security_client.assessments.list(scope))
            
            by_severity = {"high": 0, "medium": 0, "low": 0}
            by_status = {"healthy": 0, "unhealthy": 0, "notApplicable": 0}
            unhealthy_high = []
            
            for rec in recommendations:
                status = rec.status.code if rec.status else "unknown"
                severity = rec.metadata.severity if rec.metadata else "low"
                
                if status.lower() in by_status:
                    by_status[status.lower()] += 1
                
                if status.lower() == "unhealthy":
                    if severity.lower() in by_severity:
                        by_severity[severity.lower()] += 1
                    
                    if severity.lower() == "high":
                        unhealthy_high.append({
                            "name": rec.display_name if hasattr(rec, 'display_name') else rec.name,
                            "description": rec.metadata.description if rec.metadata and hasattr(rec.metadata, 'description') else None,
                            "resource": rec.resource_details.id if rec.resource_details and hasattr(rec.resource_details, 'id') else None,
                        })
            
            return {
                "total": len(recommendations),
                "by_severity": by_severity,
                "by_status": by_status,
                "unhealthy_high_priority": unhealthy_high[:10],  # Top 10
                "unhealthy_total": by_status.get("unhealthy", 0),
            }
            
        except Exception as e:
            self.logger.error(f"Error collecting recommendations: {e}")
            return {"error": str(e)}
    
    async def _collect_alerts(self) -> Dict[str, Any]:
        """Collect security alerts."""
        try:
            alerts = list(self._security_client.alerts.list())
            
            by_severity = {"high": 0, "medium": 0, "low": 0, "informational": 0}
            by_status = {"active": 0, "resolved": 0, "dismissed": 0}
            active_high = []
            
            for alert in alerts:
                severity = alert.severity.lower() if alert.severity else "low"
                status = alert.status.lower() if alert.status else "active"
                
                if severity in by_severity:
                    by_severity[severity] += 1
                
                if status in by_status:
                    by_status[status] += 1
                
                if status == "active" and severity == "high":
                    active_high.append({
                        "name": alert.alert_display_name,
                        "description": alert.description,
                        "resource": alert.compromised_entity,
                        "time": alert.time_generated_utc.isoformat() if alert.time_generated_utc else None,
                    })
            
            return {
                "total": len(alerts),
                "by_severity": by_severity,
                "by_status": by_status,
                "active_high_priority": active_high[:10],
                "active_total": by_status.get("active", 0),
            }
            
        except Exception as e:
            self.logger.error(f"Error collecting alerts: {e}")
            return {"error": str(e)}
    
    async def _collect_compliance(self) -> Dict[str, Any]:
        """Collect regulatory compliance status."""
        try:
            scope = f"/subscriptions/{self.subscription_id}"
            standards = list(self._security_client.regulatory_compliance_standards.list(scope))
            
            compliance_data = []
            for standard in standards:
                state = standard.state if hasattr(standard, 'state') else "Unknown"
                passed = standard.passed_controls if hasattr(standard, 'passed_controls') else 0
                failed = standard.failed_controls if hasattr(standard, 'failed_controls') else 0
                skipped = standard.skipped_controls if hasattr(standard, 'skipped_controls') else 0
                total = passed + failed + skipped
                
                compliance_data.append({
                    "standard": standard.name,
                    "state": state,
                    "passed_controls": passed,
                    "failed_controls": failed,
                    "skipped_controls": skipped,
                    "compliance_pct": round((passed / total * 100) if total else 0, 2),
                })
            
            # Calculate overall compliance
            total_passed = sum(c["passed_controls"] for c in compliance_data)
            total_failed = sum(c["failed_controls"] for c in compliance_data)
            total_controls = total_passed + total_failed
            overall_pct = (total_passed / total_controls * 100) if total_controls else 0
            
            return {
                "standards": compliance_data,
                "standard_count": len(compliance_data),
                "overall_compliance_pct": round(overall_pct, 2),
            }
            
        except Exception as e:
            self.logger.error(f"Error collecting compliance: {e}")
            return {"error": str(e)}
    
    async def _collect_policy_compliance(self) -> Dict[str, Any]:
        """Collect Azure Policy compliance status."""
        try:
            scope = f"/subscriptions/{self.subscription_id}"
            
            # Get policy states summary
            summary = self._policy_client.policy_states.summarize_for_subscription(
                subscription_id=self.subscription_id,
                policy_states_summary_resource="latest"
            )
            
            if summary.value:
                result = summary.value[0]
                
                compliant = result.results.resource_details[0].compliance_state if result.results.resource_details else 0
                non_compliant = result.results.non_compliant_resources or 0
                
                return {
                    "total_resources": result.results.total_resources or 0,
                    "non_compliant_resources": non_compliant,
                    "compliant_resources": result.results.total_resources - non_compliant if result.results.total_resources else 0,
                    "compliance_pct": round(
                        ((result.results.total_resources - non_compliant) / result.results.total_resources * 100)
                        if result.results.total_resources else 0, 2
                    ),
                    "policy_assignments": len(result.policy_assignments or []),
                }
            
            return {"total_resources": 0, "non_compliant_resources": 0, "compliance_pct": 0}
            
        except Exception as e:
            self.logger.error(f"Error collecting policy compliance: {e}")
            return {"error": str(e)}
    
    def _calculate_summary(self, results: Dict) -> Dict[str, Any]:
        """Calculate summary of security posture."""
        secure_score = results.get("secure_score", {})
        recommendations = results.get("recommendations", {})
        alerts = results.get("alerts", {})
        compliance = results.get("compliance", {})
        
        # Determine health status
        score_pct = secure_score.get("percentage", 0)
        active_high_alerts = len(alerts.get("active_high_priority", []))
        unhealthy_high = recommendations.get("by_severity", {}).get("high", 0)
        
        issues = []
        if score_pct < 70:
            issues.append(f"Low secure score: {score_pct}%")
        if active_high_alerts > 0:
            issues.append(f"{active_high_alerts} active high-severity alerts")
        if unhealthy_high > 5:
            issues.append(f"{unhealthy_high} high-severity recommendations")
        
        if len(issues) == 0:
            health_status = "healthy"
        elif len(issues) == 1:
            health_status = "warning"
        else:
            health_status = "critical"
        
        return {
            "secure_score_pct": score_pct,
            "active_alerts": alerts.get("active_total", 0),
            "unhealthy_recommendations": recommendations.get("unhealthy_total", 0),
            "compliance_pct": compliance.get("overall_compliance_pct", 0),
            "health_status": health_status,
            "issues": issues,
        }
