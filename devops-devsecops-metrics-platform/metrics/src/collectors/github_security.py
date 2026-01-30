"""
GitHub Security Collector
Collects security alerts and vulnerability data from GitHub.
"""

import os
from datetime import datetime, timedelta
from typing import Any, Dict, List

import httpx
from github import Github

from .base import BaseCollector


class GitHubSecurityCollector(BaseCollector):
    """Collector for GitHub security data (Dependabot, Code Scanning, Secret Scanning)."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.token = os.environ.get(config.get("token_env_var", "GITHUB_TOKEN"))
        self.api_url = config.get("api_url", "https://api.github.com")
        self.organization = config.get("organization", "")
        self.repositories = config.get("repositories", [])
        
        if self.token:
            self.github = Github(self.token)
            self.headers = {
                "Authorization": f"token {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        else:
            self.github = None
            self.headers = {}
    
    async def collect(self, days: int = 30, **kwargs) -> Dict[str, Any]:
        """Collect security data."""
        if not self.github:
            return {"error": "No GitHub token configured"}
        
        since = datetime.utcnow() - timedelta(days=days)
        all_alerts = {
            "dependabot": [],
            "code_scanning": [],
            "secret_scanning": [],
        }
        repo_stats = {}
        
        repos = await self._get_repositories()
        
        async with httpx.AsyncClient(headers=self.headers, timeout=30) as client:
            for repo in repos:
                try:
                    repo_alerts = await self._collect_repo_security(client, repo, since)
                    
                    for alert_type in all_alerts:
                        all_alerts[alert_type].extend(repo_alerts.get(alert_type, []))
                    
                    repo_stats[repo.full_name] = {
                        "dependabot_alerts": len(repo_alerts.get("dependabot", [])),
                        "code_scanning_alerts": len(repo_alerts.get("code_scanning", [])),
                        "secret_scanning_alerts": len(repo_alerts.get("secret_scanning", [])),
                        "critical_vulnerabilities": len([
                            a for a in repo_alerts.get("dependabot", [])
                            if a.get("severity") == "critical"
                        ]),
                    }
                except Exception as e:
                    self.logger.error(f"Error collecting security from {repo.full_name}: {e}")
                    repo_stats[repo.full_name] = {"error": str(e)}
        
        return {
            "collected_at": datetime.utcnow().isoformat(),
            "period_days": days,
            "summary": {
                "total_dependabot_alerts": len(all_alerts["dependabot"]),
                "total_code_scanning_alerts": len(all_alerts["code_scanning"]),
                "total_secret_scanning_alerts": len(all_alerts["secret_scanning"]),
                "open_critical": self._count_by_severity(all_alerts["dependabot"], "critical", "open"),
                "open_high": self._count_by_severity(all_alerts["dependabot"], "high", "open"),
                "open_medium": self._count_by_severity(all_alerts["dependabot"], "medium", "open"),
                "open_low": self._count_by_severity(all_alerts["dependabot"], "low", "open"),
            },
            "severity_distribution": self._severity_distribution(all_alerts["dependabot"]),
            "repositories": repo_stats,
            "alerts": all_alerts,
            "mttr_by_severity": self._mttr_by_severity(all_alerts["dependabot"]),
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
    
    async def _collect_repo_security(self, client: httpx.AsyncClient, repo, since: datetime) -> Dict[str, List]:
        """Collect security alerts from a single repository."""
        alerts = {
            "dependabot": [],
            "code_scanning": [],
            "secret_scanning": [],
        }
        
        # Collect Dependabot alerts
        try:
            url = f"{self.api_url}/repos/{repo.full_name}/dependabot/alerts"
            response = await client.get(url, params={"state": "all", "per_page": 100})
            if response.status_code == 200:
                for alert in response.json():
                    created_at = datetime.fromisoformat(alert.get("created_at", "").replace("Z", "+00:00"))
                    if created_at.replace(tzinfo=None) >= since:
                        alerts["dependabot"].append(self._parse_dependabot_alert(alert, repo.full_name))
        except Exception as e:
            self.logger.warning(f"Could not fetch Dependabot alerts for {repo.full_name}: {e}")
        
        # Collect Code Scanning alerts
        try:
            url = f"{self.api_url}/repos/{repo.full_name}/code-scanning/alerts"
            response = await client.get(url, params={"state": "all", "per_page": 100})
            if response.status_code == 200:
                for alert in response.json():
                    created_at = datetime.fromisoformat(alert.get("created_at", "").replace("Z", "+00:00"))
                    if created_at.replace(tzinfo=None) >= since:
                        alerts["code_scanning"].append(self._parse_code_scanning_alert(alert, repo.full_name))
        except Exception as e:
            self.logger.warning(f"Could not fetch code scanning alerts for {repo.full_name}: {e}")
        
        # Collect Secret Scanning alerts
        try:
            url = f"{self.api_url}/repos/{repo.full_name}/secret-scanning/alerts"
            response = await client.get(url, params={"state": "all", "per_page": 100})
            if response.status_code == 200:
                for alert in response.json():
                    created_at = datetime.fromisoformat(alert.get("created_at", "").replace("Z", "+00:00"))
                    if created_at.replace(tzinfo=None) >= since:
                        alerts["secret_scanning"].append(self._parse_secret_scanning_alert(alert, repo.full_name))
        except Exception as e:
            self.logger.warning(f"Could not fetch secret scanning alerts for {repo.full_name}: {e}")
        
        return alerts
    
    def _parse_dependabot_alert(self, alert: Dict, repo_name: str) -> Dict[str, Any]:
        """Parse Dependabot alert data."""
        vulnerability = alert.get("security_vulnerability", {})
        
        time_to_fix = None
        if alert.get("fixed_at") and alert.get("created_at"):
            created = datetime.fromisoformat(alert["created_at"].replace("Z", "+00:00"))
            fixed = datetime.fromisoformat(alert["fixed_at"].replace("Z", "+00:00"))
            time_to_fix = (fixed - created).total_seconds() / 3600
        
        return {
            "number": alert.get("number"),
            "state": alert.get("state"),
            "severity": vulnerability.get("severity", "unknown"),
            "package": alert.get("dependency", {}).get("package", {}).get("name"),
            "ecosystem": alert.get("dependency", {}).get("package", {}).get("ecosystem"),
            "manifest_path": alert.get("dependency", {}).get("manifest_path"),
            "created_at": alert.get("created_at"),
            "fixed_at": alert.get("fixed_at"),
            "dismissed_at": alert.get("dismissed_at"),
            "time_to_fix_hours": time_to_fix,
            "repository": repo_name,
            "cve_id": vulnerability.get("cve_id"),
            "ghsa_id": alert.get("security_advisory", {}).get("ghsa_id"),
        }
    
    def _parse_code_scanning_alert(self, alert: Dict, repo_name: str) -> Dict[str, Any]:
        """Parse Code Scanning alert data."""
        rule = alert.get("rule", {})
        
        time_to_fix = None
        if alert.get("fixed_at") and alert.get("created_at"):
            created = datetime.fromisoformat(alert["created_at"].replace("Z", "+00:00"))
            fixed = datetime.fromisoformat(alert["fixed_at"].replace("Z", "+00:00"))
            time_to_fix = (fixed - created).total_seconds() / 3600
        
        return {
            "number": alert.get("number"),
            "state": alert.get("state"),
            "severity": rule.get("severity", "unknown"),
            "rule_id": rule.get("id"),
            "rule_description": rule.get("description"),
            "tool": alert.get("tool", {}).get("name"),
            "created_at": alert.get("created_at"),
            "fixed_at": alert.get("fixed_at"),
            "dismissed_at": alert.get("dismissed_at"),
            "time_to_fix_hours": time_to_fix,
            "repository": repo_name,
            "location": alert.get("most_recent_instance", {}).get("location", {}),
        }
    
    def _parse_secret_scanning_alert(self, alert: Dict, repo_name: str) -> Dict[str, Any]:
        """Parse Secret Scanning alert data."""
        time_to_resolve = None
        if alert.get("resolved_at") and alert.get("created_at"):
            created = datetime.fromisoformat(alert["created_at"].replace("Z", "+00:00"))
            resolved = datetime.fromisoformat(alert["resolved_at"].replace("Z", "+00:00"))
            time_to_resolve = (resolved - created).total_seconds() / 3600
        
        return {
            "number": alert.get("number"),
            "state": alert.get("state"),
            "secret_type": alert.get("secret_type"),
            "secret_type_display_name": alert.get("secret_type_display_name"),
            "created_at": alert.get("created_at"),
            "resolved_at": alert.get("resolved_at"),
            "resolution": alert.get("resolution"),
            "time_to_resolve_hours": time_to_resolve,
            "repository": repo_name,
        }
    
    def _count_by_severity(self, alerts: List[Dict], severity: str, state: str) -> int:
        """Count alerts by severity and state."""
        return len([
            a for a in alerts
            if a.get("severity") == severity and a.get("state") == state
        ])
    
    def _severity_distribution(self, alerts: List[Dict]) -> Dict[str, Dict[str, int]]:
        """Calculate severity distribution."""
        distribution = {
            "critical": {"open": 0, "fixed": 0, "dismissed": 0},
            "high": {"open": 0, "fixed": 0, "dismissed": 0},
            "medium": {"open": 0, "fixed": 0, "dismissed": 0},
            "low": {"open": 0, "fixed": 0, "dismissed": 0},
        }
        
        for alert in alerts:
            severity = alert.get("severity", "low")
            state = alert.get("state", "open")
            if severity in distribution and state in distribution[severity]:
                distribution[severity][state] += 1
        
        return distribution
    
    def _mttr_by_severity(self, alerts: List[Dict]) -> Dict[str, float]:
        """Calculate mean time to remediate by severity."""
        mttr = {}
        
        for severity in ["critical", "high", "medium", "low"]:
            fix_times = [
                a.get("time_to_fix_hours")
                for a in alerts
                if a.get("severity") == severity and a.get("time_to_fix_hours")
            ]
            mttr[severity] = sum(fix_times) / len(fix_times) if fix_times else 0
        
        return mttr
