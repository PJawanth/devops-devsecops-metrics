"""
Flow Metrics Calculator
Calculates flow metrics (WIP, cycle time, throughput) from collected data.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class FlowCalculator:
    """Calculator for flow metrics."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.wip_limit = config.get("wip_limit", 10)
        self.cycle_time_config = config.get("cycle_time", {
            "target": 5,
            "warning": 10,
            "critical": 20,
        })
        self.throughput_period = config.get("throughput_period_days", 7)
    
    def calculate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate flow metrics from collected data.
        
        Args:
            data: Dictionary containing collected delivery data
            
        Returns:
            Dictionary containing flow metrics
        """
        result = {
            "calculated_at": datetime.utcnow().isoformat(),
        }
        
        try:
            # Calculate Work in Progress
            result["work_in_progress"] = self._calculate_wip(data)
            
            # Calculate Cycle Time
            result["cycle_time"] = self._calculate_cycle_time(data)
            
            # Calculate Throughput
            result["throughput"] = self._calculate_throughput(data)
            
            # Calculate Flow Efficiency
            result["flow_efficiency"] = self._calculate_flow_efficiency(data)
            
            # Calculate Flow Distribution
            result["flow_distribution"] = self._calculate_flow_distribution(data)
            
            # Calculate overall flow health
            result["flow_health"] = self._calculate_flow_health(result)
            
        except Exception as e:
            logger.error(f"Error calculating flow metrics: {e}")
            result["error"] = str(e)
        
        return result
    
    def _calculate_wip(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate Work in Progress metrics."""
        prs = data.get("pull_requests", {})
        issues = data.get("issues", {})
        
        # WIP = open PRs + in-progress issues
        open_prs = prs.get("open_prs", 0)
        open_issues = issues.get("open_issues", 0)
        
        # Estimate in-progress (not all open issues are in progress)
        # Typically ~40-60% of open items are actively being worked on
        estimated_in_progress = int(open_issues * 0.5)
        
        total_wip = open_prs + estimated_in_progress
        
        # WIP health
        wip_ratio = total_wip / max(self.wip_limit, 1)
        
        if wip_ratio <= 0.8:
            status = "healthy"
        elif wip_ratio <= 1.0:
            status = "at_limit"
        elif wip_ratio <= 1.5:
            status = "over_limit"
        else:
            status = "critical"
        
        return {
            "total": total_wip,
            "open_prs": open_prs,
            "in_progress_issues": estimated_in_progress,
            "wip_limit": self.wip_limit,
            "wip_ratio": round(wip_ratio, 2),
            "status": status,
            "exceeds_limit": total_wip > self.wip_limit,
            "by_repository": prs.get("repositories", {}),
        }
    
    def _calculate_cycle_time(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate cycle time metrics."""
        prs = data.get("pull_requests", {})
        
        # Cycle time = PR creation to merge (simplified)
        # Full cycle time would be: idea -> production
        avg_merge_hours = prs.get("avg_time_to_merge_hours", 0)
        avg_cycle_days = avg_merge_hours / 24
        
        # Get distribution from PR data
        pr_list = prs.get("pull_requests", [])
        cycle_times = [
            p.get("time_to_merge_hours", 0) / 24
            for p in pr_list
            if p.get("time_to_merge_hours")
        ]
        
        if cycle_times:
            cycle_times.sort()
            p50 = cycle_times[int(len(cycle_times) * 0.5)]
            p85 = cycle_times[int(len(cycle_times) * 0.85)]
            p95 = cycle_times[int(len(cycle_times) * 0.95)]
        else:
            p50 = p85 = p95 = 0
        
        # Determine status
        target = self.cycle_time_config.get("target", 5)
        warning = self.cycle_time_config.get("warning", 10)
        critical = self.cycle_time_config.get("critical", 20)
        
        if avg_cycle_days <= target:
            status = "healthy"
        elif avg_cycle_days <= warning:
            status = "warning"
        else:
            status = "critical"
        
        return {
            "average_days": round(avg_cycle_days, 2),
            "p50_days": round(p50, 2),
            "p85_days": round(p85, 2),
            "p95_days": round(p95, 2),
            "target_days": target,
            "status": status,
            "meets_target": avg_cycle_days <= target,
            "items_measured": len(cycle_times),
        }
    
    def _calculate_throughput(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate throughput metrics."""
        prs = data.get("pull_requests", {})
        issues = data.get("issues", {})
        deployments = data.get("deployments", {})
        
        period_days = prs.get("period_days", 30)
        weeks = period_days / 7
        
        # Items completed (merged PRs, closed issues, deployments)
        merged_prs = prs.get("merged_prs", 0)
        closed_issues = issues.get("closed_issues", 0)
        successful_deploys = deployments.get("successful_production", 0)
        
        # Calculate throughput rates
        prs_per_week = merged_prs / max(weeks, 1)
        issues_per_week = closed_issues / max(weeks, 1)
        deploys_per_week = successful_deploys / max(weeks, 1)
        
        # Total throughput (PRs as primary measure)
        total_per_week = prs_per_week
        
        return {
            "prs_per_week": round(prs_per_week, 2),
            "issues_per_week": round(issues_per_week, 2),
            "deployments_per_week": round(deploys_per_week, 2),
            "total_per_week": round(total_per_week, 2),
            "period_days": period_days,
            "totals": {
                "merged_prs": merged_prs,
                "closed_issues": closed_issues,
                "successful_deployments": successful_deploys,
            },
            "velocity_trend": self._calculate_velocity_trend(prs),
        }
    
    def _calculate_velocity_trend(self, prs: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate velocity trend from PR data."""
        # This would compare current velocity with historical
        # For now, return placeholder based on available data
        return {
            "direction": "stable",
            "change_pct": 0,
            "note": "Requires historical comparison",
        }
    
    def _calculate_flow_efficiency(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate flow efficiency.
        Flow Efficiency = Active Time / Total Time
        """
        prs = data.get("pull_requests", {})
        
        # Estimate based on PR review wait time vs active work time
        # This is a simplified calculation
        avg_merge_hours = prs.get("avg_time_to_merge_hours", 0)
        avg_first_review_hours = prs.get("avg_time_to_first_review_hours", 0)
        
        # Assume active work is merge time minus wait time
        # Typical wait time is review wait + approval wait
        estimated_wait_time = avg_first_review_hours * 2 if avg_first_review_hours else avg_merge_hours * 0.7
        estimated_active_time = max(avg_merge_hours - estimated_wait_time, avg_merge_hours * 0.3)
        
        if avg_merge_hours > 0:
            efficiency = (estimated_active_time / avg_merge_hours) * 100
        else:
            efficiency = 0
        
        # Typical flow efficiency benchmarks
        if efficiency >= 40:
            status = "excellent"
        elif efficiency >= 25:
            status = "good"
        elif efficiency >= 15:
            status = "typical"
        else:
            status = "needs_improvement"
        
        return {
            "efficiency_pct": round(efficiency, 2),
            "active_time_hours": round(estimated_active_time, 2),
            "wait_time_hours": round(estimated_wait_time, 2),
            "total_time_hours": round(avg_merge_hours, 2),
            "status": status,
            "benchmark": {
                "excellent": 40,
                "good": 25,
                "typical": 15,
            },
        }
    
    def _calculate_flow_distribution(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate flow distribution by work type."""
        prs = data.get("pull_requests", {})
        issues = data.get("issues", {})
        
        # Categorize by work type (using labels if available)
        pr_list = prs.get("pull_requests", [])
        
        distribution = {
            "feature": 0,
            "bugfix": 0,
            "maintenance": 0,
            "documentation": 0,
            "other": 0,
        }
        
        for pr in pr_list:
            labels = [l.lower() for l in pr.get("labels", [])]
            
            if any(l in labels for l in ["feature", "enhancement", "feat"]):
                distribution["feature"] += 1
            elif any(l in labels for l in ["bug", "bugfix", "fix", "hotfix"]):
                distribution["bugfix"] += 1
            elif any(l in labels for l in ["maintenance", "chore", "refactor", "tech-debt"]):
                distribution["maintenance"] += 1
            elif any(l in labels for l in ["docs", "documentation"]):
                distribution["documentation"] += 1
            else:
                distribution["other"] += 1
        
        total = sum(distribution.values())
        percentages = {
            k: round((v / max(total, 1)) * 100, 2)
            for k, v in distribution.items()
        }
        
        return {
            "counts": distribution,
            "percentages": percentages,
            "total_items": total,
            "primary_focus": max(distribution, key=distribution.get) if total > 0 else "unknown",
        }
    
    def _calculate_flow_health(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall flow health score."""
        wip = metrics.get("work_in_progress", {})
        cycle_time = metrics.get("cycle_time", {})
        flow_efficiency = metrics.get("flow_efficiency", {})
        
        # Score each dimension (0-100)
        scores = {}
        
        # WIP score (inverse - lower ratio is better)
        wip_ratio = wip.get("wip_ratio", 1)
        if wip_ratio <= 0.8:
            scores["wip"] = 100
        elif wip_ratio <= 1.0:
            scores["wip"] = 80
        elif wip_ratio <= 1.5:
            scores["wip"] = 50
        else:
            scores["wip"] = 20
        
        # Cycle time score
        if cycle_time.get("status") == "healthy":
            scores["cycle_time"] = 100
        elif cycle_time.get("status") == "warning":
            scores["cycle_time"] = 60
        else:
            scores["cycle_time"] = 30
        
        # Flow efficiency score
        efficiency = flow_efficiency.get("efficiency_pct", 0)
        scores["flow_efficiency"] = min(100, efficiency * 2.5)  # 40% efficiency = 100 score
        
        # Overall score
        overall_score = sum(scores.values()) / len(scores)
        
        if overall_score >= 80:
            status = "healthy"
        elif overall_score >= 60:
            status = "good"
        elif overall_score >= 40:
            status = "needs_attention"
        else:
            status = "critical"
        
        return {
            "score": round(overall_score, 2),
            "status": status,
            "component_scores": scores,
            "recommendations": self._generate_recommendations(metrics),
        }
    
    def _generate_recommendations(self, metrics: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on flow metrics."""
        recommendations = []
        
        wip = metrics.get("work_in_progress", {})
        if wip.get("exceeds_limit"):
            recommendations.append(
                f"WIP exceeds limit ({wip.get('total')} vs {wip.get('wip_limit')}). "
                "Consider finishing work in progress before starting new items."
            )
        
        cycle_time = metrics.get("cycle_time", {})
        if cycle_time.get("status") in ["warning", "critical"]:
            recommendations.append(
                f"Cycle time is high ({cycle_time.get('average_days')} days). "
                "Review process bottlenecks and reduce batch sizes."
            )
        
        efficiency = metrics.get("flow_efficiency", {})
        if efficiency.get("status") == "needs_improvement":
            recommendations.append(
                f"Flow efficiency is low ({efficiency.get('efficiency_pct')}%). "
                "Reduce wait times in code review and approval processes."
            )
        
        return recommendations
