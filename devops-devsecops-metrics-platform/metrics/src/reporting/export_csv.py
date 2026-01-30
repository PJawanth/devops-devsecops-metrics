"""
CSV Exporter
Exports metrics data to CSV format for spreadsheet analysis.
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class CSVExporter:
    """Exports metrics to CSV format."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.output_dir = Path(config.get("output_dir", "./output"))
    
    def export(
        self,
        metrics: Dict[str, Any],
        filename_prefix: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Export all metrics to CSV files.
        
        Args:
            metrics: All calculated metrics
            filename_prefix: Optional prefix for filenames
            
        Returns:
            Export results
        """
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            prefix = filename_prefix or f"metrics_{timestamp}"
            
            results = []
            
            # Export DORA metrics
            if "dora" in metrics:
                result = self._export_dora(metrics["dora"], f"{prefix}_dora.csv")
                results.append({"category": "dora", **result})
            
            # Export flow metrics
            if "flow" in metrics:
                result = self._export_flow(metrics["flow"], f"{prefix}_flow.csv")
                results.append({"category": "flow", **result})
            
            # Export security metrics
            if "devsecops" in metrics:
                result = self._export_security(metrics["devsecops"], f"{prefix}_security.csv")
                results.append({"category": "security", **result})
            
            # Export app reliability metrics
            if "app_reliability" in metrics:
                result = self._export_app_reliability(metrics["app_reliability"], f"{prefix}_app.csv")
                results.append({"category": "app", **result})
            
            # Export infra metrics
            if "infra_reliability" in metrics:
                result = self._export_infra(metrics["infra_reliability"], f"{prefix}_infra.csv")
                results.append({"category": "infra", **result})
            
            # Export SLO metrics
            if "slo" in metrics:
                result = self._export_slo(metrics["slo"], f"{prefix}_slo.csv")
                results.append({"category": "slo", **result})
            
            # Export summary
            result = self._export_summary(metrics, f"{prefix}_summary.csv")
            results.append({"category": "summary", **result})
            
            logger.info(f"Exported {len(results)} CSV files")
            
            return {
                "success": all(r.get("success") for r in results),
                "exports": results,
                "total_files": len(results),
            }
            
        except Exception as e:
            logger.error(f"Error exporting CSV: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _write_csv(
        self,
        filename: str,
        headers: List[str],
        rows: List[List[Any]]
    ) -> Dict[str, Any]:
        """Write data to CSV file."""
        try:
            file_path = self.output_dir / filename
            
            with open(file_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(rows)
            
            return {
                "success": True,
                "file_path": str(file_path),
                "row_count": len(rows),
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }
    
    def _export_dora(self, dora: Dict[str, Any], filename: str) -> Dict[str, Any]:
        """Export DORA metrics to CSV."""
        headers = [
            "metric",
            "value",
            "unit",
            "performance_level",
            "target",
            "meets_target",
            "timestamp"
        ]
        
        timestamp = datetime.utcnow().isoformat()
        
        rows = []
        
        df = dora.get("deployment_frequency", {})
        rows.append([
            "deployment_frequency",
            df.get("value", ""),
            "per_week",
            df.get("performance_level", ""),
            df.get("target", ""),
            df.get("meets_target", ""),
            timestamp
        ])
        
        lt = dora.get("lead_time_for_changes", {})
        rows.append([
            "lead_time",
            lt.get("value", ""),
            "hours",
            lt.get("performance_level", ""),
            lt.get("target", ""),
            lt.get("meets_target", ""),
            timestamp
        ])
        
        cfr = dora.get("change_failure_rate", {})
        rows.append([
            "change_failure_rate",
            cfr.get("value", ""),
            "percent",
            cfr.get("performance_level", ""),
            cfr.get("target", ""),
            cfr.get("meets_target", ""),
            timestamp
        ])
        
        ttr = dora.get("time_to_restore", {})
        rows.append([
            "time_to_restore",
            ttr.get("value", ""),
            "hours",
            ttr.get("performance_level", ""),
            ttr.get("target", ""),
            ttr.get("meets_target", ""),
            timestamp
        ])
        
        return self._write_csv(filename, headers, rows)
    
    def _export_flow(self, flow: Dict[str, Any], filename: str) -> Dict[str, Any]:
        """Export flow metrics to CSV."""
        headers = [
            "metric",
            "value",
            "unit",
            "status",
            "target",
            "timestamp"
        ]
        
        timestamp = datetime.utcnow().isoformat()
        
        rows = []
        
        wip = flow.get("work_in_progress", {})
        rows.append([
            "wip_total",
            wip.get("total", ""),
            "items",
            wip.get("status", ""),
            wip.get("wip_limit", ""),
            timestamp
        ])
        
        ct = flow.get("cycle_time", {})
        rows.append([
            "cycle_time_avg",
            ct.get("average_days", ""),
            "days",
            ct.get("status", ""),
            ct.get("target_days", ""),
            timestamp
        ])
        
        tp = flow.get("throughput", {})
        rows.append([
            "throughput_prs",
            tp.get("prs_per_week", ""),
            "per_week",
            "",
            "",
            timestamp
        ])
        
        eff = flow.get("flow_efficiency", {})
        rows.append([
            "flow_efficiency",
            eff.get("efficiency_pct", ""),
            "percent",
            eff.get("status", ""),
            "25",
            timestamp
        ])
        
        return self._write_csv(filename, headers, rows)
    
    def _export_security(self, security: Dict[str, Any], filename: str) -> Dict[str, Any]:
        """Export security metrics to CSV."""
        headers = [
            "metric",
            "value",
            "status",
            "timestamp"
        ]
        
        timestamp = datetime.utcnow().isoformat()
        
        rows = []
        
        score = security.get("security_score", {})
        rows.append([
            "security_score",
            score.get("overall_score", ""),
            score.get("status", ""),
            timestamp
        ])
        rows.append([
            "security_grade",
            score.get("grade", ""),
            "",
            timestamp
        ])
        
        vulns = security.get("vulnerabilities", {})
        by_sev = vulns.get("by_severity", {})
        for severity in ["critical", "high", "medium", "low"]:
            rows.append([
                f"vulnerabilities_{severity}",
                by_sev.get(severity, 0),
                "",
                timestamp
            ])
        
        sla = security.get("sla_compliance", {})
        rows.append([
            "sla_compliance",
            sla.get("overall_compliance_pct", ""),
            "",
            timestamp
        ])
        
        return self._write_csv(filename, headers, rows)
    
    def _export_app_reliability(self, app: Dict[str, Any], filename: str) -> Dict[str, Any]:
        """Export app reliability metrics to CSV."""
        headers = [
            "metric",
            "value",
            "unit",
            "status",
            "meets_slo",
            "timestamp"
        ]
        
        timestamp = datetime.utcnow().isoformat()
        
        rows = []
        
        avail = app.get("availability", {})
        rows.append([
            "availability",
            avail.get("availability_pct", ""),
            "percent",
            avail.get("status", ""),
            avail.get("meets_slo", ""),
            timestamp
        ])
        
        error = app.get("error_rate", {})
        rows.append([
            "error_rate",
            error.get("rate_pct", ""),
            "percent",
            error.get("status", ""),
            error.get("meets_slo", ""),
            timestamp
        ])
        
        latency = app.get("latency", {})
        rows.append([
            "latency_p50",
            latency.get("p50_ms", ""),
            "ms",
            latency.get("status", {}).get("p50", ""),
            latency.get("meets_slo", {}).get("p50", ""),
            timestamp
        ])
        rows.append([
            "latency_p95",
            latency.get("p95_ms", ""),
            "ms",
            latency.get("status", {}).get("p95", ""),
            latency.get("meets_slo", {}).get("p95", ""),
            timestamp
        ])
        rows.append([
            "latency_p99",
            latency.get("p99_ms", ""),
            "ms",
            latency.get("status", {}).get("p99", ""),
            latency.get("meets_slo", {}).get("p99", ""),
            timestamp
        ])
        
        score = app.get("reliability_score", {})
        rows.append([
            "reliability_score",
            score.get("score", ""),
            "score",
            score.get("status", ""),
            "",
            timestamp
        ])
        
        return self._write_csv(filename, headers, rows)
    
    def _export_infra(self, infra: Dict[str, Any], filename: str) -> Dict[str, Any]:
        """Export infrastructure metrics to CSV."""
        headers = [
            "metric",
            "value",
            "unit",
            "status",
            "threshold_warning",
            "threshold_critical",
            "timestamp"
        ]
        
        timestamp = datetime.utcnow().isoformat()
        
        rows = []
        
        # Resource saturation
        saturation = infra.get("saturation", {}).get("by_resource", {})
        for resource, data in saturation.items():
            rows.append([
                f"{resource}_usage",
                data.get("usage_pct", ""),
                "percent",
                data.get("status", ""),
                data.get("warning_threshold", ""),
                data.get("critical_threshold", ""),
                timestamp
            ])
        
        # Node health
        nodes = infra.get("node_health", {})
        if nodes.get("status") != "unknown":
            rows.append([
                "nodes_ready",
                nodes.get("ready_nodes", ""),
                "count",
                nodes.get("status", ""),
                "",
                "",
                timestamp
            ])
            rows.append([
                "nodes_ready_pct",
                nodes.get("ready_pct", ""),
                "percent",
                nodes.get("status", ""),
                "",
                "",
                timestamp
            ])
        
        # Pod health
        pods = infra.get("pod_health", {})
        if pods.get("status") != "unknown":
            rows.append([
                "pods_running",
                pods.get("running_pods", ""),
                "count",
                pods.get("status", ""),
                "",
                "",
                timestamp
            ])
        
        # Health score
        score = infra.get("health_score", {})
        rows.append([
            "infra_health_score",
            score.get("score", ""),
            "score",
            score.get("status", ""),
            "",
            "",
            timestamp
        ])
        
        return self._write_csv(filename, headers, rows)
    
    def _export_slo(self, slo: Dict[str, Any], filename: str) -> Dict[str, Any]:
        """Export SLO metrics to CSV."""
        headers = [
            "metric",
            "value",
            "unit",
            "status",
            "target",
            "timestamp"
        ]
        
        timestamp = datetime.utcnow().isoformat()
        
        rows = []
        
        # Error budget
        budget = slo.get("error_budget", {})
        rows.append([
            "error_budget_remaining",
            budget.get("budget_remaining_pct", ""),
            "percent",
            budget.get("status", ""),
            "",
            timestamp
        ])
        rows.append([
            "error_budget_minutes_remaining",
            budget.get("budget_minutes_remaining", ""),
            "minutes",
            budget.get("status", ""),
            "",
            timestamp
        ])
        
        # Burn rate
        burn = slo.get("burn_rate", {})
        rows.append([
            "burn_rate",
            burn.get("burn_rate", ""),
            "rate",
            burn.get("alert_level", ""),
            "",
            timestamp
        ])
        
        # Compliance
        compliance = slo.get("overall_compliance", {})
        rows.append([
            "slo_compliance",
            compliance.get("compliance_pct", ""),
            "percent",
            compliance.get("status", ""),
            "100",
            timestamp
        ])
        
        # Individual SLOs
        slos = compliance.get("slos_met", {})
        for slo_name, met in slos.items():
            rows.append([
                f"slo_{slo_name}",
                1 if met else 0,
                "boolean",
                "met" if met else "not_met",
                "1",
                timestamp
            ])
        
        # Composite SLI
        composite = slo.get("composite_sli", {})
        rows.append([
            "composite_sli_score",
            composite.get("composite_score", ""),
            "score",
            composite.get("grade", ""),
            "",
            timestamp
        ])
        
        return self._write_csv(filename, headers, rows)
    
    def _export_summary(self, metrics: Dict[str, Any], filename: str) -> Dict[str, Any]:
        """Export summary metrics to CSV."""
        headers = [
            "category",
            "metric",
            "value",
            "status",
            "timestamp"
        ]
        
        timestamp = datetime.utcnow().isoformat()
        
        rows = []
        
        # DORA summary
        dora = metrics.get("dora", {})
        perf = dora.get("overall_performance", {})
        rows.append(["dora", "performance_level", perf.get("level", ""), "", timestamp])
        rows.append(["dora", "health_score", perf.get("health_score", ""), "", timestamp])
        
        # Security summary
        security = metrics.get("devsecops", {})
        score = security.get("security_score", {})
        rows.append(["security", "score", score.get("overall_score", ""), score.get("status", ""), timestamp])
        rows.append(["security", "grade", score.get("grade", ""), "", timestamp])
        
        # App reliability summary
        app = metrics.get("app_reliability", {})
        rel_score = app.get("reliability_score", {})
        rows.append(["app", "reliability_score", rel_score.get("score", ""), rel_score.get("status", ""), timestamp])
        
        # Infra summary
        infra = metrics.get("infra_reliability", {})
        infra_score = infra.get("health_score", {})
        rows.append(["infra", "health_score", infra_score.get("score", ""), infra_score.get("status", ""), timestamp])
        
        # SLO summary
        slo = metrics.get("slo", {})
        budget = slo.get("error_budget", {})
        rows.append(["slo", "error_budget_remaining", budget.get("budget_remaining_pct", ""), budget.get("status", ""), timestamp])
        compliance = slo.get("overall_compliance", {})
        rows.append(["slo", "compliance", compliance.get("compliance_pct", ""), compliance.get("status", ""), timestamp])
        
        return self._write_csv(filename, headers, rows)
    
    def export_historical(
        self,
        metrics_list: List[Dict[str, Any]],
        filename: str = "metrics_history.csv"
    ) -> Dict[str, Any]:
        """
        Export historical metrics to CSV for trend analysis.
        
        Args:
            metrics_list: List of metric snapshots over time
            filename: Output filename
            
        Returns:
            Export result
        """
        headers = [
            "timestamp",
            "dora_level",
            "dora_health_score",
            "deployment_frequency",
            "lead_time_hours",
            "change_failure_rate",
            "mttr_hours",
            "security_score",
            "security_grade",
            "availability_pct",
            "error_rate_pct",
            "reliability_score",
            "error_budget_remaining",
            "slo_compliance"
        ]
        
        rows = []
        
        for metrics in metrics_list:
            timestamp = metrics.get("timestamp", datetime.utcnow().isoformat())
            
            dora = metrics.get("dora", {})
            security = metrics.get("devsecops", {})
            app = metrics.get("app_reliability", {})
            slo = metrics.get("slo", {})
            
            rows.append([
                timestamp,
                dora.get("overall_performance", {}).get("level", ""),
                dora.get("overall_performance", {}).get("health_score", ""),
                dora.get("deployment_frequency", {}).get("value", ""),
                dora.get("lead_time_for_changes", {}).get("value", ""),
                dora.get("change_failure_rate", {}).get("value", ""),
                dora.get("time_to_restore", {}).get("value", ""),
                security.get("security_score", {}).get("overall_score", ""),
                security.get("security_score", {}).get("grade", ""),
                app.get("availability", {}).get("availability_pct", ""),
                app.get("error_rate", {}).get("rate_pct", ""),
                app.get("reliability_score", {}).get("score", ""),
                slo.get("error_budget", {}).get("budget_remaining_pct", ""),
                slo.get("overall_compliance", {}).get("compliance_pct", ""),
            ])
        
        return self._write_csv(filename, headers, rows)
