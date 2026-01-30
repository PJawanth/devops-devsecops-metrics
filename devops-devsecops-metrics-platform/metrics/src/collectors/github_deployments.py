"""
GitHub Deployments Collector
Collects deployment data from GitHub for deployment frequency metrics.
"""

import os
from datetime import datetime, timedelta
from typing import Any, Dict, List

from github import Github

from .base import BaseCollector


class GitHubDeploymentsCollector(BaseCollector):
    """Collector for GitHub deployment data."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.token = os.environ.get(config.get("token_env_var", "GITHUB_TOKEN"))
        self.organization = config.get("organization", "")
        self.repositories = config.get("repositories", [])
        self.production_environments = config.get("production_environments", ["production", "prod", "live"])
        
        if self.token:
            self.github = Github(self.token)
        else:
            self.github = None
    
    async def collect(self, days: int = 30, **kwargs) -> Dict[str, Any]:
        """Collect deployment data."""
        if not self.github:
            return {"error": "No GitHub token configured", "deployments": []}
        
        since = datetime.utcnow() - timedelta(days=days)
        all_deployments = []
        repo_stats = {}
        
        repos = await self._get_repositories()
        
        for repo in repos:
            try:
                deployments = await self._collect_repo_deployments(repo, since)
                all_deployments.extend(deployments)
                
                prod_deployments = [d for d in deployments if d.get("is_production")]
                successful = [d for d in deployments if d.get("state") == "success"]
                
                repo_stats[repo.full_name] = {
                    "total_deployments": len(deployments),
                    "production_deployments": len(prod_deployments),
                    "successful_deployments": len(successful),
                    "failed_deployments": len([d for d in deployments if d.get("state") == "failure"]),
                    "environments": list(set(d.get("environment") for d in deployments)),
                }
            except Exception as e:
                self.logger.error(f"Error collecting deployments from {repo.full_name}: {e}")
                repo_stats[repo.full_name] = {"error": str(e)}
        
        prod_deployments = [d for d in all_deployments if d.get("is_production")]
        successful_prod = [d for d in prod_deployments if d.get("state") == "success"]
        failed_prod = [d for d in prod_deployments if d.get("state") == "failure"]
        
        return {
            "collected_at": datetime.utcnow().isoformat(),
            "period_days": days,
            "total_deployments": len(all_deployments),
            "production_deployments": len(prod_deployments),
            "successful_production": len(successful_prod),
            "failed_production": len(failed_prod),
            "deployment_frequency_per_day": len(prod_deployments) / max(days, 1),
            "deployment_frequency_per_week": len(prod_deployments) / max(days / 7, 1),
            "success_rate": len(successful_prod) / max(len(prod_deployments), 1) * 100,
            "repositories": repo_stats,
            "deployments": all_deployments,
            "by_environment": self._group_by_environment(all_deployments),
            "daily_stats": self._daily_deployment_stats(all_deployments, days),
        }
    
    async def _get_repositories(self) -> List:
        """Get list of repositories to collect from."""
        repos = []
        
        if self.repositories:
            for repo_name in self.repositories:
                try:
                    if "/" in repo_name:
                        repo = self.github.get_repo(repo_name)
                    elif self.organization:
                        repo = self.github.get_repo(f"{self.organization}/{repo_name}")
                    else:
                        continue
                    repos.append(repo)
                except Exception as e:
                    self.logger.error(f"Error getting repository {repo_name}: {e}")
        
        elif self.organization:
            try:
                org = self.github.get_organization(self.organization)
                repos = list(org.get_repos(type="all"))
            except Exception as e:
                self.logger.error(f"Error getting organization repos: {e}")
        
        return repos
    
    async def _collect_repo_deployments(self, repo, since: datetime) -> List[Dict[str, Any]]:
        """Collect deployments from a single repository."""
        deployments = []
        
        try:
            for deployment in repo.get_deployments():
                if deployment.created_at < since:
                    break
                
                # Get deployment status
                statuses = list(deployment.get_statuses())
                latest_status = statuses[0] if statuses else None
                
                is_production = deployment.environment.lower() in [
                    e.lower() for e in self.production_environments
                ]
                
                deployment_data = {
                    "id": deployment.id,
                    "sha": deployment.sha,
                    "ref": deployment.ref,
                    "environment": deployment.environment,
                    "is_production": is_production,
                    "creator": deployment.creator.login if deployment.creator else None,
                    "created_at": deployment.created_at.isoformat() if deployment.created_at else None,
                    "updated_at": deployment.updated_at.isoformat() if deployment.updated_at else None,
                    "state": latest_status.state if latest_status else "pending",
                    "state_description": latest_status.description if latest_status else None,
                    "repository": repo.full_name,
                    "description": deployment.description,
                }
                
                # Calculate deployment duration if we have status times
                if latest_status and deployment.created_at:
                    if hasattr(latest_status, 'created_at') and latest_status.created_at:
                        duration = (latest_status.created_at - deployment.created_at).total_seconds()
                        deployment_data["duration_seconds"] = duration
                
                deployments.append(deployment_data)
        except Exception as e:
            self.logger.error(f"Error iterating deployments: {e}")
        
        return deployments
    
    def _group_by_environment(self, deployments: List[Dict]) -> Dict[str, Dict]:
        """Group deployments by environment."""
        by_env = {}
        
        for dep in deployments:
            env = dep.get("environment", "unknown")
            if env not in by_env:
                by_env[env] = {
                    "total": 0,
                    "success": 0,
                    "failure": 0,
                    "pending": 0,
                }
            by_env[env]["total"] += 1
            state = dep.get("state", "pending")
            if state in by_env[env]:
                by_env[env][state] += 1
        
        return by_env
    
    def _daily_deployment_stats(self, deployments: List[Dict], days: int) -> Dict[str, Any]:
        """Calculate daily deployment statistics."""
        daily = {}
        
        for dep in deployments:
            if dep.get("created_at"):
                date_str = dep["created_at"][:10]
                if date_str not in daily:
                    daily[date_str] = {"total": 0, "production": 0, "success": 0, "failure": 0}
                daily[date_str]["total"] += 1
                if dep.get("is_production"):
                    daily[date_str]["production"] += 1
                if dep.get("state") == "success":
                    daily[date_str]["success"] += 1
                elif dep.get("state") == "failure":
                    daily[date_str]["failure"] += 1
        
        return {
            "by_date": daily,
            "days_with_deployments": len(daily),
            "days_without_deployments": days - len(daily),
            "avg_deployments_per_day": len(deployments) / max(days, 1),
        }
