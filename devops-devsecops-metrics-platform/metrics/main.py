#!/usr/bin/env python3
"""
DevOps/DevSecOps Metrics Platform
Main entry point for collecting, calculating, and reporting metrics.
"""

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import yaml

# Collectors
from src.collectors.github_commits import GitHubCommitsCollector
from src.collectors.github_prs import GitHubPRsCollector
from src.collectors.github_deployments import GitHubDeploymentsCollector
from src.collectors.github_issues import GitHubIssuesCollector
from src.collectors.github_security import GitHubSecurityCollector
from src.collectors.app.apm_appinsights import AppInsightsCollector
from src.collectors.app.logs_azuremonitor import AzureMonitorLogsCollector
from src.collectors.app.slo_sli import SLOSLICollector
from src.collectors.app.synthetic_checks import SyntheticChecksCollector
from src.collectors.infra.aks_metrics import AKSMetricsCollector
from src.collectors.infra.prometheus import PrometheusCollector
from src.collectors.infra.azure_monitor_vm import AzureVMMetricsCollector
from src.collectors.infra.cost_management import CostManagementCollector
from src.collectors.infra.security_posture import SecurityPostureCollector

# Metrics Calculators
from src.metrics_calc.dora import DORACalculator
from src.metrics_calc.flow import FlowCalculator
from src.metrics_calc.devsecops import DevSecOpsCalculator
from src.metrics_calc.app_reliability import AppReliabilityCalculator
from src.metrics_calc.infra_reliability import InfraReliabilityCalculator
from src.metrics_calc.slo import SLOCalculator

# Governance
from src.governance.thresholds import ThresholdEvaluator
from src.governance.slo_gates import SLOGateEvaluator

# Reporting
from src.reporting.export_json import JSONExporter
from src.reporting.export_markdown import MarkdownExporter
from src.reporting.export_csv import CSVExporter

# Storage
from src.storage.local_json import LocalJSONStorage

# Utils
from src.utils.azure_auth import AzureAuthenticator

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MetricsPlatform:
    """Main orchestrator for the DevOps/DevSecOps Metrics Platform."""
    
    def __init__(self, config_path: str = "config/defaults.yml"):
        self.config = self._load_config(config_path)
        self.storage = LocalJSONStorage(self.config.get("storage", {}))
        self.azure_auth = AzureAuthenticator(self.config.get("azure", {}))
        
        # Initialize collectors
        self._init_collectors()
        
        # Initialize calculators
        self._init_calculators()
        
        # Initialize governance
        self._init_governance()
        
        # Initialize exporters
        self._init_exporters()
    
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file."""
        path = Path(__file__).parent / config_path
        if path.exists():
            with open(path, 'r') as f:
                return yaml.safe_load(f)
        logger.warning(f"Config file not found: {config_path}, using defaults")
        return {}
    
    def _init_collectors(self):
        """Initialize all data collectors."""
        github_config = self.config.get("github", {})
        azure_config = self.config.get("azure", {})
        
        # Delivery collectors
        self.github_commits = GitHubCommitsCollector(github_config)
        self.github_prs = GitHubPRsCollector(github_config)
        self.github_deployments = GitHubDeploymentsCollector(github_config)
        self.github_issues = GitHubIssuesCollector(github_config)
        self.github_security = GitHubSecurityCollector(github_config)
        
        # App collectors
        self.app_insights = AppInsightsCollector(azure_config)
        self.azure_monitor_logs = AzureMonitorLogsCollector(azure_config)
        self.slo_sli = SLOSLICollector(azure_config)
        self.synthetic_checks = SyntheticChecksCollector(azure_config)
        
        # Infra collectors
        self.aks_metrics = AKSMetricsCollector(azure_config)
        self.prometheus = PrometheusCollector(self.config.get("prometheus", {}))
        self.vm_metrics = AzureVMMetricsCollector(azure_config)
        self.cost_management = CostManagementCollector(azure_config)
        self.security_posture = SecurityPostureCollector(azure_config)
    
    def _init_calculators(self):
        """Initialize metrics calculators."""
        self.dora_calc = DORACalculator(self.config.get("dora", {}))
        self.flow_calc = FlowCalculator(self.config.get("flow", {}))
        self.devsecops_calc = DevSecOpsCalculator(self.config.get("devsecops", {}))
        self.app_reliability_calc = AppReliabilityCalculator(self.config.get("app_reliability", {}))
        self.infra_reliability_calc = InfraReliabilityCalculator(self.config.get("infra_reliability", {}))
        self.slo_calc = SLOCalculator(self.config.get("slo", {}))
    
    def _init_governance(self):
        """Initialize governance evaluators."""
        self.threshold_evaluator = ThresholdEvaluator(self.config.get("thresholds", {}))
        self.slo_gate_evaluator = SLOGateEvaluator(self.config.get("slo_gates", {}))
    
    def _init_exporters(self):
        """Initialize report exporters."""
        export_config = self.config.get("export", {})
        self.json_exporter = JSONExporter(export_config)
        self.markdown_exporter = MarkdownExporter(export_config)
        self.csv_exporter = CSVExporter(export_config)
    
    async def collect_delivery_metrics(self, days: int = 30) -> dict:
        """Collect all delivery/DORA related metrics."""
        logger.info(f"Collecting delivery metrics for last {days} days")
        
        results = {}
        try:
            results["commits"] = await self.github_commits.collect(days=days)
            results["pull_requests"] = await self.github_prs.collect(days=days)
            results["deployments"] = await self.github_deployments.collect(days=days)
            results["issues"] = await self.github_issues.collect(days=days)
            results["security"] = await self.github_security.collect(days=days)
        except Exception as e:
            logger.error(f"Error collecting delivery metrics: {e}")
            raise
        
        return results
    
    async def collect_app_metrics(self, hours: int = 24) -> dict:
        """Collect application performance metrics."""
        logger.info(f"Collecting app metrics for last {hours} hours")
        
        results = {}
        try:
            results["apm"] = await self.app_insights.collect(hours=hours)
            results["logs"] = await self.azure_monitor_logs.collect(hours=hours)
            results["slo_sli"] = await self.slo_sli.collect(hours=hours)
            results["synthetic"] = await self.synthetic_checks.collect(hours=hours)
        except Exception as e:
            logger.error(f"Error collecting app metrics: {e}")
            raise
        
        return results
    
    async def collect_infra_metrics(self, hours: int = 24) -> dict:
        """Collect infrastructure metrics."""
        logger.info(f"Collecting infra metrics for last {hours} hours")
        
        results = {}
        try:
            results["aks"] = await self.aks_metrics.collect(hours=hours)
            results["prometheus"] = await self.prometheus.collect(hours=hours)
            results["vm"] = await self.vm_metrics.collect(hours=hours)
            results["cost"] = await self.cost_management.collect(hours=hours)
            results["security"] = await self.security_posture.collect(hours=hours)
        except Exception as e:
            logger.error(f"Error collecting infra metrics: {e}")
            raise
        
        return results
    
    def calculate_dora_metrics(self, delivery_data: dict) -> dict:
        """Calculate DORA metrics from collected data."""
        return self.dora_calc.calculate(delivery_data)
    
    def calculate_flow_metrics(self, delivery_data: dict) -> dict:
        """Calculate flow metrics from collected data."""
        return self.flow_calc.calculate(delivery_data)
    
    def calculate_devsecops_metrics(self, delivery_data: dict) -> dict:
        """Calculate DevSecOps metrics from collected data."""
        return self.devsecops_calc.calculate(delivery_data)
    
    def calculate_app_reliability(self, app_data: dict) -> dict:
        """Calculate application reliability metrics."""
        return self.app_reliability_calc.calculate(app_data)
    
    def calculate_infra_reliability(self, infra_data: dict) -> dict:
        """Calculate infrastructure reliability metrics."""
        return self.infra_reliability_calc.calculate(infra_data)
    
    def calculate_slo_compliance(self, app_data: dict, infra_data: dict) -> dict:
        """Calculate SLO compliance and burn rate."""
        return self.slo_calc.calculate(app_data, infra_data)
    
    def evaluate_thresholds(self, metrics: dict) -> dict:
        """Evaluate metrics against defined thresholds."""
        return self.threshold_evaluator.evaluate(metrics)
    
    def evaluate_slo_gates(self, slo_data: dict) -> dict:
        """Evaluate SLO gates for pass/warn/fail status."""
        return self.slo_gate_evaluator.evaluate(slo_data)
    
    def export_results(self, results: dict, output_dir: str = "../dashboard/data"):
        """Export results to all configured formats."""
        output_path = Path(__file__).parent.parent / output_dir
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Export JSON for dashboard consumption
        self.json_exporter.export(results.get("dora", {}), output_path / "dora.json")
        self.json_exporter.export(results.get("devsecops", {}), output_path / "devsecops.json")
        self.json_exporter.export(results.get("flow", {}), output_path / "flow.json")
        self.json_exporter.export(results.get("app", {}), output_path / "app.json")
        self.json_exporter.export(results.get("infra", {}), output_path / "infra.json")
        self.json_exporter.export(results.get("slo", {}), output_path / "slo.json")
        
        # Update history
        self.storage.append_history(results, output_path / "history.json")
        
        logger.info(f"Results exported to {output_path}")
    
    async def run(self, 
                  collect_delivery: bool = True,
                  collect_app: bool = True,
                  collect_infra: bool = True,
                  days: int = 30,
                  hours: int = 24) -> dict:
        """Run the full metrics collection and calculation pipeline."""
        logger.info("Starting metrics collection pipeline")
        
        results = {
            "timestamp": datetime.utcnow().isoformat(),
            "period": {
                "delivery_days": days,
                "observability_hours": hours
            }
        }
        
        # Collect raw data
        if collect_delivery:
            delivery_data = await self.collect_delivery_metrics(days=days)
            results["dora"] = self.calculate_dora_metrics(delivery_data)
            results["flow"] = self.calculate_flow_metrics(delivery_data)
            results["devsecops"] = self.calculate_devsecops_metrics(delivery_data)
        
        if collect_app:
            app_data = await self.collect_app_metrics(hours=hours)
            results["app"] = self.calculate_app_reliability(app_data)
        
        if collect_infra:
            infra_data = await self.collect_infra_metrics(hours=hours)
            results["infra"] = self.calculate_infra_reliability(infra_data)
        
        # Calculate SLO compliance if we have both app and infra data
        if collect_app and collect_infra:
            results["slo"] = self.calculate_slo_compliance(
                results.get("app", {}),
                results.get("infra", {})
            )
        
        # Evaluate governance
        results["threshold_evaluation"] = self.evaluate_thresholds(results)
        if "slo" in results:
            results["slo_gates"] = self.evaluate_slo_gates(results["slo"])
        
        # Export results
        self.export_results(results)
        
        logger.info("Metrics collection pipeline completed")
        return results


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="DevOps/DevSecOps Metrics Platform"
    )
    parser.add_argument(
        "--config", "-c",
        default="config/defaults.yml",
        help="Path to configuration file"
    )
    parser.add_argument(
        "--days", "-d",
        type=int,
        default=30,
        help="Number of days for delivery metrics"
    )
    parser.add_argument(
        "--hours", "-H",
        type=int,
        default=24,
        help="Number of hours for observability metrics"
    )
    parser.add_argument(
        "--skip-delivery",
        action="store_true",
        help="Skip delivery/DORA metrics collection"
    )
    parser.add_argument(
        "--skip-app",
        action="store_true",
        help="Skip application metrics collection"
    )
    parser.add_argument(
        "--skip-infra",
        action="store_true",
        help="Skip infrastructure metrics collection"
    )
    parser.add_argument(
        "--output", "-o",
        default="../dashboard/data",
        help="Output directory for results"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Initialize and run platform
    platform = MetricsPlatform(config_path=args.config)
    
    results = asyncio.run(platform.run(
        collect_delivery=not args.skip_delivery,
        collect_app=not args.skip_app,
        collect_infra=not args.skip_infra,
        days=args.days,
        hours=args.hours
    ))
    
    # Print summary
    print("\n" + "="*60)
    print("METRICS COLLECTION SUMMARY")
    print("="*60)
    
    if "dora" in results:
        dora = results["dora"]
        print(f"\nDORA Metrics:")
        print(f"  Deployment Frequency: {dora.get('deployment_frequency', 'N/A')}")
        print(f"  Lead Time for Changes: {dora.get('lead_time_for_changes', 'N/A')}")
        print(f"  Change Failure Rate: {dora.get('change_failure_rate', 'N/A')}")
        print(f"  Time to Restore: {dora.get('time_to_restore', 'N/A')}")
    
    if "slo" in results:
        slo = results["slo"]
        print(f"\nSLO Compliance:")
        print(f"  Availability: {slo.get('availability_compliance', 'N/A')}")
        print(f"  Latency: {slo.get('latency_compliance', 'N/A')}")
        print(f"  Error Budget Remaining: {slo.get('error_budget_remaining', 'N/A')}")
    
    if "slo_gates" in results:
        gates = results["slo_gates"]
        print(f"\nSLO Gates: {gates.get('status', 'N/A')}")
    
    print("\n" + "="*60)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
