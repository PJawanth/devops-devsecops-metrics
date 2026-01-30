"""
JSON Exporter
Exports metrics data to JSON format.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class JSONExporter:
    """Exports metrics to JSON format."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.output_dir = Path(config.get("output_dir", "./output"))
        self.pretty_print = config.get("pretty_print", True)
        self.include_metadata = config.get("include_metadata", True)
    
    def export(
        self,
        data: Dict[str, Any],
        filename: Optional[str] = None,
        category: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Export data to JSON file.
        
        Args:
            data: Data to export
            filename: Optional filename (auto-generated if not provided)
            category: Optional category for file organization
            
        Returns:
            Export result with file path
        """
        try:
            # Ensure output directory exists
            output_path = self.output_dir
            if category:
                output_path = output_path / category
            output_path.mkdir(parents=True, exist_ok=True)
            
            # Generate filename if not provided
            if not filename:
                timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
                filename = f"metrics_{timestamp}.json"
            
            if not filename.endswith(".json"):
                filename += ".json"
            
            file_path = output_path / filename
            
            # Prepare export data
            export_data = self._prepare_data(data, category)
            
            # Write JSON file
            indent = 2 if self.pretty_print else None
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(export_data, f, indent=indent, default=str)
            
            logger.info(f"Exported JSON to {file_path}")
            
            return {
                "success": True,
                "file_path": str(file_path),
                "file_size_bytes": file_path.stat().st_size,
                "record_count": self._count_records(data),
            }
            
        except Exception as e:
            logger.error(f"Error exporting JSON: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def export_all(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Export all metrics categories to separate JSON files.
        
        Args:
            metrics: Dictionary containing all metrics
            
        Returns:
            Export results for all categories
        """
        results = {
            "exported_at": datetime.utcnow().isoformat(),
            "exports": [],
        }
        
        categories = [
            ("dora", "dora_metrics.json"),
            ("flow", "flow_metrics.json"),
            ("devsecops", "devsecops_metrics.json"),
            ("app_reliability", "app_reliability_metrics.json"),
            ("infra_reliability", "infra_reliability_metrics.json"),
            ("slo", "slo_metrics.json"),
            ("thresholds", "threshold_evaluation.json"),
        ]
        
        for category, filename in categories:
            if category in metrics:
                result = self.export(
                    metrics[category],
                    filename=filename,
                    category=category
                )
                results["exports"].append({
                    "category": category,
                    **result
                })
        
        # Export combined summary
        summary = self._create_summary(metrics)
        summary_result = self.export(summary, filename="summary.json")
        results["exports"].append({
            "category": "summary",
            **summary_result
        })
        
        # Overall success
        results["success"] = all(e.get("success") for e in results["exports"])
        results["total_files"] = len(results["exports"])
        
        return results
    
    def _prepare_data(self, data: Dict[str, Any], category: Optional[str]) -> Dict[str, Any]:
        """Prepare data for export with metadata."""
        if not self.include_metadata:
            return data
        
        return {
            "metadata": {
                "exported_at": datetime.utcnow().isoformat(),
                "category": category,
                "format": "json",
                "version": "1.0",
            },
            "data": data,
        }
    
    def _count_records(self, data: Any) -> int:
        """Count records in data structure."""
        if isinstance(data, dict):
            return len(data)
        elif isinstance(data, list):
            return len(data)
        else:
            return 1
    
    def _create_summary(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Create a summary of all metrics."""
        summary = {
            "generated_at": datetime.utcnow().isoformat(),
        }
        
        # DORA summary
        dora = metrics.get("dora", {})
        summary["dora"] = {
            "deployment_frequency": dora.get("deployment_frequency", {}).get("value"),
            "lead_time_hours": dora.get("lead_time_for_changes", {}).get("value"),
            "change_failure_rate": dora.get("change_failure_rate", {}).get("value"),
            "time_to_restore_hours": dora.get("time_to_restore", {}).get("value"),
            "overall_performance": dora.get("overall_performance", {}).get("level"),
        }
        
        # Security summary
        security = metrics.get("devsecops", {})
        summary["security"] = {
            "score": security.get("security_score", {}).get("overall_score"),
            "grade": security.get("security_score", {}).get("grade"),
            "open_vulnerabilities": security.get("vulnerabilities", {}).get("total_open"),
        }
        
        # Reliability summary
        reliability = metrics.get("app_reliability", {})
        summary["reliability"] = {
            "score": reliability.get("reliability_score", {}).get("score"),
            "availability": reliability.get("availability", {}).get("availability_pct"),
            "error_rate": reliability.get("error_rate", {}).get("rate_pct"),
        }
        
        # SLO summary
        slo = metrics.get("slo", {})
        summary["slo"] = {
            "compliance_pct": slo.get("overall_compliance", {}).get("compliance_pct"),
            "error_budget_remaining": slo.get("error_budget", {}).get("budget_remaining_pct"),
            "grade": slo.get("composite_sli", {}).get("grade"),
        }
        
        return summary
    
    def export_dashboard_data(
        self,
        metrics: Dict[str, Any],
        dashboard_dir: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Export data formatted for dashboard consumption.
        
        Args:
            metrics: All calculated metrics
            dashboard_dir: Dashboard data directory
            
        Returns:
            Export result
        """
        output_dir = Path(dashboard_dir) if dashboard_dir else self.output_dir / "dashboard"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        results = []
        
        # DORA dashboard data
        dora_data = self._format_dora_dashboard(metrics.get("dora", {}))
        result = self._write_json(output_dir / "dora.json", dora_data)
        results.append({"file": "dora.json", **result})
        
        # DevSecOps dashboard data
        devsecops_data = self._format_devsecops_dashboard(metrics.get("devsecops", {}))
        result = self._write_json(output_dir / "devsecops.json", devsecops_data)
        results.append({"file": "devsecops.json", **result})
        
        # Flow dashboard data
        flow_data = self._format_flow_dashboard(metrics.get("flow", {}))
        result = self._write_json(output_dir / "flow.json", flow_data)
        results.append({"file": "flow.json", **result})
        
        # App dashboard data
        app_data = self._format_app_dashboard(metrics.get("app_reliability", {}))
        result = self._write_json(output_dir / "app.json", app_data)
        results.append({"file": "app.json", **result})
        
        # Infra dashboard data
        infra_data = self._format_infra_dashboard(metrics.get("infra_reliability", {}))
        result = self._write_json(output_dir / "infra.json", infra_data)
        results.append({"file": "infra.json", **result})
        
        # SLO dashboard data
        slo_data = self._format_slo_dashboard(metrics.get("slo", {}))
        result = self._write_json(output_dir / "slo.json", slo_data)
        results.append({"file": "slo.json", **result})
        
        return {
            "success": all(r.get("success") for r in results),
            "output_dir": str(output_dir),
            "files": results,
        }
    
    def _write_json(self, path: Path, data: Dict[str, Any]) -> Dict[str, Any]:
        """Write JSON to file."""
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            return {"success": True, "path": str(path)}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _format_dora_dashboard(self, dora: Dict[str, Any]) -> Dict[str, Any]:
        """Format DORA metrics for dashboard."""
        return {
            "updated_at": datetime.utcnow().isoformat(),
            "metrics": {
                "deployment_frequency": {
                    "value": dora.get("deployment_frequency", {}).get("value", 0),
                    "unit": "per_week",
                    "level": dora.get("deployment_frequency", {}).get("performance_level", "unknown"),
                },
                "lead_time": {
                    "value": dora.get("lead_time_for_changes", {}).get("value", 0),
                    "unit": "hours",
                    "level": dora.get("lead_time_for_changes", {}).get("performance_level", "unknown"),
                },
                "change_failure_rate": {
                    "value": dora.get("change_failure_rate", {}).get("value", 0),
                    "unit": "percent",
                    "level": dora.get("change_failure_rate", {}).get("performance_level", "unknown"),
                },
                "time_to_restore": {
                    "value": dora.get("time_to_restore", {}).get("value", 0),
                    "unit": "hours",
                    "level": dora.get("time_to_restore", {}).get("performance_level", "unknown"),
                },
            },
            "overall": dora.get("overall_performance", {}),
        }
    
    def _format_devsecops_dashboard(self, devsecops: Dict[str, Any]) -> Dict[str, Any]:
        """Format DevSecOps metrics for dashboard."""
        return {
            "updated_at": datetime.utcnow().isoformat(),
            "security_score": devsecops.get("security_score", {}),
            "vulnerabilities": devsecops.get("vulnerabilities", {}),
            "sla_compliance": devsecops.get("sla_compliance", {}),
        }
    
    def _format_flow_dashboard(self, flow: Dict[str, Any]) -> Dict[str, Any]:
        """Format flow metrics for dashboard."""
        return {
            "updated_at": datetime.utcnow().isoformat(),
            "wip": flow.get("work_in_progress", {}),
            "cycle_time": flow.get("cycle_time", {}),
            "throughput": flow.get("throughput", {}),
            "health": flow.get("flow_health", {}),
        }
    
    def _format_app_dashboard(self, app: Dict[str, Any]) -> Dict[str, Any]:
        """Format app metrics for dashboard."""
        return {
            "updated_at": datetime.utcnow().isoformat(),
            "latency": app.get("latency", {}),
            "error_rate": app.get("error_rate", {}),
            "availability": app.get("availability", {}),
            "reliability_score": app.get("reliability_score", {}),
        }
    
    def _format_infra_dashboard(self, infra: Dict[str, Any]) -> Dict[str, Any]:
        """Format infra metrics for dashboard."""
        return {
            "updated_at": datetime.utcnow().isoformat(),
            "saturation": infra.get("saturation", {}),
            "node_health": infra.get("node_health", {}),
            "pod_health": infra.get("pod_health", {}),
            "health_score": infra.get("health_score", {}),
        }
    
    def _format_slo_dashboard(self, slo: Dict[str, Any]) -> Dict[str, Any]:
        """Format SLO metrics for dashboard."""
        return {
            "updated_at": datetime.utcnow().isoformat(),
            "error_budget": slo.get("error_budget", {}),
            "burn_rate": slo.get("burn_rate", {}),
            "compliance": slo.get("overall_compliance", {}),
            "composite_sli": slo.get("composite_sli", {}),
            "report": slo.get("report", {}),
        }
