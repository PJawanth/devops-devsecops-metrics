"""
Markdown Exporter
Exports metrics data to Markdown format for reports.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class MarkdownExporter:
    """Exports metrics to Markdown format."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.output_dir = Path(config.get("output_dir", "./output"))
        self.include_toc = config.get("include_toc", True)
        self.include_badges = config.get("include_badges", True)
    
    def export(
        self,
        metrics: Dict[str, Any],
        filename: Optional[str] = None,
        title: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Export metrics to Markdown report.
        
        Args:
            metrics: All calculated metrics
            filename: Optional filename
            title: Optional report title
            
        Returns:
            Export result
        """
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            
            if not filename:
                timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
                filename = f"metrics_report_{timestamp}.md"
            
            if not filename.endswith(".md"):
                filename += ".md"
            
            file_path = self.output_dir / filename
            
            # Generate report content
            content = self._generate_report(metrics, title)
            
            # Write file
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            
            logger.info(f"Exported Markdown report to {file_path}")
            
            return {
                "success": True,
                "file_path": str(file_path),
                "file_size_bytes": file_path.stat().st_size,
            }
            
        except Exception as e:
            logger.error(f"Error exporting Markdown: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _generate_report(
        self,
        metrics: Dict[str, Any],
        title: Optional[str] = None
    ) -> str:
        """Generate the complete Markdown report."""
        lines = []
        
        # Title
        report_title = title or "DevOps & DevSecOps Metrics Report"
        lines.append(f"# {report_title}")
        lines.append("")
        lines.append(f"*Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}*")
        lines.append("")
        
        # Executive Summary
        lines.extend(self._generate_executive_summary(metrics))
        
        # Table of Contents
        if self.include_toc:
            lines.extend(self._generate_toc())
        
        # DORA Metrics
        lines.extend(self._generate_dora_section(metrics.get("dora", {})))
        
        # Flow Metrics
        lines.extend(self._generate_flow_section(metrics.get("flow", {})))
        
        # DevSecOps Metrics
        lines.extend(self._generate_devsecops_section(metrics.get("devsecops", {})))
        
        # App Reliability
        lines.extend(self._generate_app_section(metrics.get("app_reliability", {})))
        
        # Infrastructure
        lines.extend(self._generate_infra_section(metrics.get("infra_reliability", {})))
        
        # SLO Status
        lines.extend(self._generate_slo_section(metrics.get("slo", {})))
        
        # Recommendations
        lines.extend(self._generate_recommendations(metrics))
        
        return "\n".join(lines)
    
    def _generate_executive_summary(self, metrics: Dict[str, Any]) -> List[str]:
        """Generate executive summary section."""
        lines = [
            "## Executive Summary",
            "",
        ]
        
        # Status badges (if enabled)
        if self.include_badges:
            dora = metrics.get("dora", {})
            dora_level = dora.get("overall_performance", {}).get("level", "unknown")
            
            security = metrics.get("devsecops", {})
            security_grade = security.get("security_score", {}).get("grade", "N/A")
            
            slo = metrics.get("slo", {})
            slo_status = slo.get("overall_compliance", {}).get("status", "unknown")
            
            lines.append("### Status Overview")
            lines.append("")
            lines.append(f"| Category | Status |")
            lines.append(f"|----------|--------|")
            lines.append(f"| DORA Performance | {self._status_emoji(dora_level)} {dora_level.title()} |")
            lines.append(f"| Security Grade | {security_grade} |")
            lines.append(f"| SLO Compliance | {self._status_emoji(slo_status)} {slo_status.title()} |")
            lines.append("")
        
        # Key metrics summary
        lines.append("### Key Metrics")
        lines.append("")
        
        dora = metrics.get("dora", {})
        lines.append(f"- **Deployment Frequency**: {dora.get('deployment_frequency', {}).get('value', 'N/A')} per week")
        lines.append(f"- **Lead Time**: {dora.get('lead_time_for_changes', {}).get('value', 'N/A')} hours")
        lines.append(f"- **Change Failure Rate**: {dora.get('change_failure_rate', {}).get('value', 'N/A')}%")
        lines.append(f"- **MTTR**: {dora.get('time_to_restore', {}).get('value', 'N/A')} hours")
        lines.append("")
        
        slo = metrics.get("slo", {})
        lines.append(f"- **Error Budget Remaining**: {slo.get('error_budget', {}).get('budget_remaining_pct', 'N/A')}%")
        lines.append(f"- **SLO Compliance**: {slo.get('overall_compliance', {}).get('compliance_pct', 'N/A')}%")
        lines.append("")
        
        return lines
    
    def _status_emoji(self, status: str) -> str:
        """Get emoji for status."""
        mapping = {
            "elite": "🏆",
            "high": "✅",
            "medium": "⚠️",
            "low": "❌",
            "healthy": "✅",
            "warning": "⚠️",
            "critical": "❌",
            "unknown": "❓",
        }
        return mapping.get(status.lower(), "❓")
    
    def _generate_toc(self) -> List[str]:
        """Generate table of contents."""
        return [
            "## Table of Contents",
            "",
            "1. [Executive Summary](#executive-summary)",
            "2. [DORA Metrics](#dora-metrics)",
            "3. [Flow Metrics](#flow-metrics)",
            "4. [DevSecOps Metrics](#devsecops-metrics)",
            "5. [Application Reliability](#application-reliability)",
            "6. [Infrastructure Health](#infrastructure-health)",
            "7. [SLO Status](#slo-status)",
            "8. [Recommendations](#recommendations)",
            "",
        ]
    
    def _generate_dora_section(self, dora: Dict[str, Any]) -> List[str]:
        """Generate DORA metrics section."""
        lines = [
            "## DORA Metrics",
            "",
        ]
        
        if not dora:
            lines.append("*No DORA metrics available*")
            lines.append("")
            return lines
        
        # Performance summary
        perf = dora.get("overall_performance", {})
        lines.append(f"**Overall Performance Level**: {perf.get('level', 'N/A').title()}")
        lines.append(f"**Health Score**: {perf.get('health_score', 'N/A')}%")
        lines.append("")
        
        # Metrics table
        lines.append("| Metric | Value | Performance Level | Target Met |")
        lines.append("|--------|-------|-------------------|------------|")
        
        df = dora.get("deployment_frequency", {})
        lines.append(f"| Deployment Frequency | {df.get('value', 'N/A')}/week | {df.get('performance_level', 'N/A')} | {'✅' if df.get('meets_target') else '❌'} |")
        
        lt = dora.get("lead_time_for_changes", {})
        lines.append(f"| Lead Time | {lt.get('value', 'N/A')} hours | {lt.get('performance_level', 'N/A')} | {'✅' if lt.get('meets_target') else '❌'} |")
        
        cfr = dora.get("change_failure_rate", {})
        lines.append(f"| Change Failure Rate | {cfr.get('value', 'N/A')}% | {cfr.get('performance_level', 'N/A')} | {'✅' if cfr.get('meets_target') else '❌'} |")
        
        ttr = dora.get("time_to_restore", {})
        lines.append(f"| Time to Restore | {ttr.get('value', 'N/A')} hours | {ttr.get('performance_level', 'N/A')} | {'✅' if ttr.get('meets_target') else '❌'} |")
        
        lines.append("")
        
        return lines
    
    def _generate_flow_section(self, flow: Dict[str, Any]) -> List[str]:
        """Generate flow metrics section."""
        lines = [
            "## Flow Metrics",
            "",
        ]
        
        if not flow:
            lines.append("*No flow metrics available*")
            lines.append("")
            return lines
        
        # WIP
        wip = flow.get("work_in_progress", {})
        lines.append("### Work in Progress")
        lines.append(f"- **Total WIP**: {wip.get('total', 'N/A')} items")
        lines.append(f"- **WIP Limit**: {wip.get('wip_limit', 'N/A')}")
        lines.append(f"- **Status**: {wip.get('status', 'N/A')}")
        lines.append("")
        
        # Cycle Time
        ct = flow.get("cycle_time", {})
        lines.append("### Cycle Time")
        lines.append(f"- **Average**: {ct.get('average_days', 'N/A')} days")
        lines.append(f"- **P85**: {ct.get('p85_days', 'N/A')} days")
        lines.append(f"- **Target**: {ct.get('target_days', 'N/A')} days")
        lines.append("")
        
        # Throughput
        tp = flow.get("throughput", {})
        lines.append("### Throughput")
        lines.append(f"- **PRs/Week**: {tp.get('prs_per_week', 'N/A')}")
        lines.append(f"- **Deployments/Week**: {tp.get('deployments_per_week', 'N/A')}")
        lines.append("")
        
        return lines
    
    def _generate_devsecops_section(self, devsecops: Dict[str, Any]) -> List[str]:
        """Generate DevSecOps metrics section."""
        lines = [
            "## DevSecOps Metrics",
            "",
        ]
        
        if not devsecops:
            lines.append("*No DevSecOps metrics available*")
            lines.append("")
            return lines
        
        # Security Score
        score = devsecops.get("security_score", {})
        lines.append(f"**Security Score**: {score.get('overall_score', 'N/A')}/100 (Grade: {score.get('grade', 'N/A')})")
        lines.append("")
        
        # Vulnerabilities
        vulns = devsecops.get("vulnerabilities", {})
        by_severity = vulns.get("by_severity", {})
        lines.append("### Open Vulnerabilities")
        lines.append("")
        lines.append("| Severity | Count |")
        lines.append("|----------|-------|")
        lines.append(f"| Critical | {by_severity.get('critical', 0)} |")
        lines.append(f"| High | {by_severity.get('high', 0)} |")
        lines.append(f"| Medium | {by_severity.get('medium', 0)} |")
        lines.append(f"| Low | {by_severity.get('low', 0)} |")
        lines.append("")
        
        # SLA Compliance
        sla = devsecops.get("sla_compliance", {})
        lines.append(f"**SLA Compliance**: {sla.get('overall_compliance_pct', 'N/A')}%")
        lines.append("")
        
        return lines
    
    def _generate_app_section(self, app: Dict[str, Any]) -> List[str]:
        """Generate application reliability section."""
        lines = [
            "## Application Reliability",
            "",
        ]
        
        if not app:
            lines.append("*No application metrics available*")
            lines.append("")
            return lines
        
        # Reliability Score
        score = app.get("reliability_score", {})
        lines.append(f"**Reliability Score**: {score.get('score', 'N/A')}/100 ({score.get('status', 'N/A')})")
        lines.append("")
        
        # Metrics table
        lines.append("| Metric | Value | Status |")
        lines.append("|--------|-------|--------|")
        
        avail = app.get("availability", {})
        lines.append(f"| Availability | {avail.get('availability_pct', 'N/A')}% | {avail.get('status', 'N/A')} |")
        
        error = app.get("error_rate", {})
        lines.append(f"| Error Rate | {error.get('rate_pct', 'N/A')}% | {error.get('status', 'N/A')} |")
        
        latency = app.get("latency", {})
        lines.append(f"| Latency P95 | {latency.get('p95_ms', 'N/A')}ms | {latency.get('status', {}).get('p95', 'N/A')} |")
        
        lines.append("")
        
        return lines
    
    def _generate_infra_section(self, infra: Dict[str, Any]) -> List[str]:
        """Generate infrastructure section."""
        lines = [
            "## Infrastructure Health",
            "",
        ]
        
        if not infra:
            lines.append("*No infrastructure metrics available*")
            lines.append("")
            return lines
        
        # Health Score
        score = infra.get("health_score", {})
        lines.append(f"**Infrastructure Health Score**: {score.get('score', 'N/A')}/100 ({score.get('status', 'N/A')})")
        lines.append("")
        
        # Resource saturation
        sat = infra.get("saturation", {})
        lines.append("### Resource Saturation")
        lines.append("")
        
        by_resource = sat.get("by_resource", {})
        lines.append("| Resource | Usage | Status |")
        lines.append("|----------|-------|--------|")
        for resource, data in by_resource.items():
            lines.append(f"| {resource.upper()} | {data.get('usage_pct', 'N/A')}% | {data.get('status', 'N/A')} |")
        lines.append("")
        
        # Node/Pod health (if available)
        node = infra.get("node_health", {})
        if node and node.get("status") != "unknown":
            lines.append("### Kubernetes Health")
            lines.append(f"- **Nodes**: {node.get('ready_nodes', 'N/A')}/{node.get('total_nodes', 'N/A')} ready")
            
            pod = infra.get("pod_health", {})
            lines.append(f"- **Pods**: {pod.get('running_pods', 'N/A')}/{pod.get('total_pods', 'N/A')} running")
            lines.append("")
        
        return lines
    
    def _generate_slo_section(self, slo: Dict[str, Any]) -> List[str]:
        """Generate SLO status section."""
        lines = [
            "## SLO Status",
            "",
        ]
        
        if not slo:
            lines.append("*No SLO metrics available*")
            lines.append("")
            return lines
        
        # Error Budget
        budget = slo.get("error_budget", {})
        lines.append("### Error Budget")
        lines.append(f"- **Remaining**: {budget.get('budget_remaining_pct', 'N/A')}%")
        lines.append(f"- **Minutes Remaining**: {budget.get('budget_minutes_remaining', 'N/A')} min")
        lines.append(f"- **Status**: {self._status_emoji(budget.get('status', 'unknown'))} {budget.get('status', 'N/A')}")
        lines.append("")
        
        # Burn Rate
        burn = slo.get("burn_rate", {})
        if burn.get("is_fast_burning"):
            lines.append(f"⚠️ **Alert**: Fast burn detected! Burn rate: {burn.get('burn_rate', 'N/A')}")
            lines.append("")
        
        # SLO Compliance
        compliance = slo.get("overall_compliance", {})
        lines.append("### SLO Compliance")
        lines.append(f"- **Overall**: {compliance.get('compliance_pct', 'N/A')}%")
        lines.append(f"- **SLOs Met**: {compliance.get('met_count', 'N/A')}/{compliance.get('total_slos', 'N/A')}")
        lines.append("")
        
        # Individual SLOs
        slos_met = compliance.get("slos_met", {})
        lines.append("| SLO | Status |")
        lines.append("|-----|--------|")
        for slo_name, met in slos_met.items():
            lines.append(f"| {slo_name.replace('_', ' ').title()} | {'✅' if met else '❌'} |")
        lines.append("")
        
        return lines
    
    def _generate_recommendations(self, metrics: Dict[str, Any]) -> List[str]:
        """Generate recommendations section."""
        lines = [
            "## Recommendations",
            "",
        ]
        
        recommendations = []
        
        # Gather recommendations from various sources
        flow = metrics.get("flow", {})
        flow_recs = flow.get("flow_health", {}).get("recommendations", [])
        recommendations.extend(flow_recs)
        
        infra = metrics.get("infra_reliability", {})
        infra_recs = infra.get("health_score", {}).get("recommendations", [])
        recommendations.extend(infra_recs)
        
        slo = metrics.get("slo", {})
        slo_recs = slo.get("report", {}).get("recommendations", [])
        recommendations.extend(slo_recs)
        
        if recommendations:
            for i, rec in enumerate(recommendations, 1):
                lines.append(f"{i}. {rec}")
            lines.append("")
        else:
            lines.append("*No specific recommendations at this time.*")
            lines.append("")
        
        return lines
