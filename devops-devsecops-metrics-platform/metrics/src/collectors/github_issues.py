"""
GitHub Issues Collector
Collects issue data from GitHub for incident and bug tracking metrics.
"""

import os
from datetime import datetime, timedelta
from typing import Any, Dict, List

from github import Github

from .base import BaseCollector


class GitHubIssuesCollector(BaseCollector):
    """Collector for GitHub issue data."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.token = os.environ.get(config.get("token_env_var", "GITHUB_TOKEN"))
        self.organization = config.get("organization", "")
        self.repositories = config.get("repositories", [])
        
        # Labels that indicate incidents/bugs for MTTR calculation
        self.incident_labels = config.get("incident_labels", ["incident", "outage", "production-issue"])
        self.bug_labels = config.get("bug_labels", ["bug", "defect"])
        
        if self.token:
            self.github = Github(self.token)
        else:
            self.github = None
    
    async def collect(self, days: int = 30, **kwargs) -> Dict[str, Any]:
        """Collect issue data."""
        if not self.github:
            return {"error": "No GitHub token configured", "issues": []}
        
        since = datetime.utcnow() - timedelta(days=days)
        all_issues = []
        repo_stats = {}
        
        repos = await self._get_repositories()
        
        for repo in repos:
            try:
                issues = await self._collect_repo_issues(repo, since)
                all_issues.extend(issues)
                
                incidents = [i for i in issues if i.get("is_incident")]
                bugs = [i for i in issues if i.get("is_bug")]
                
                repo_stats[repo.full_name] = {
                    "total_issues": len(issues),
                    "incidents": len(incidents),
                    "bugs": len(bugs),
                    "open_issues": len([i for i in issues if i.get("state") == "open"]),
                    "closed_issues": len([i for i in issues if i.get("state") == "closed"]),
                    "avg_time_to_close_hours": self._avg_time_to_close(issues),
                }
            except Exception as e:
                self.logger.error(f"Error collecting issues from {repo.full_name}: {e}")
                repo_stats[repo.full_name] = {"error": str(e)}
        
        incidents = [i for i in all_issues if i.get("is_incident")]
        bugs = [i for i in all_issues if i.get("is_bug")]
        closed_incidents = [i for i in incidents if i.get("state") == "closed"]
        
        return {
            "collected_at": datetime.utcnow().isoformat(),
            "period_days": days,
            "total_issues": len(all_issues),
            "open_issues": len([i for i in all_issues if i.get("state") == "open"]),
            "closed_issues": len([i for i in all_issues if i.get("state") == "closed"]),
            "incidents": {
                "total": len(incidents),
                "open": len([i for i in incidents if i.get("state") == "open"]),
                "closed": len(closed_incidents),
                "mttr_hours": self._avg_time_to_close(closed_incidents),
            },
            "bugs": {
                "total": len(bugs),
                "open": len([i for i in bugs if i.get("state") == "open"]),
                "closed": len([i for i in bugs if i.get("state") == "closed"]),
            },
            "avg_time_to_close_hours": self._avg_time_to_close(all_issues),
            "repositories": repo_stats,
            "issues": all_issues,
            "by_priority": self._group_by_priority(all_issues),
            "daily_stats": self._daily_issue_stats(all_issues, days),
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
    
    async def _collect_repo_issues(self, repo, since: datetime) -> List[Dict[str, Any]]:
        """Collect issues from a single repository."""
        issues = []
        
        try:
            for issue in repo.get_issues(state="all", since=since):
                # Skip pull requests (they appear in issues API too)
                if issue.pull_request:
                    continue
                
                labels = [l.name.lower() for l in issue.labels]
                is_incident = any(il in labels for il in [l.lower() for l in self.incident_labels])
                is_bug = any(bl in labels for bl in [l.lower() for l in self.bug_labels])
                
                time_to_close = None
                if issue.closed_at and issue.created_at:
                    time_to_close = (issue.closed_at - issue.created_at).total_seconds() / 3600
                
                issue_data = {
                    "number": issue.number,
                    "title": issue.title,
                    "state": issue.state,
                    "author": issue.user.login if issue.user else None,
                    "assignees": [a.login for a in issue.assignees] if issue.assignees else [],
                    "labels": [l.name for l in issue.labels],
                    "created_at": issue.created_at.isoformat() if issue.created_at else None,
                    "updated_at": issue.updated_at.isoformat() if issue.updated_at else None,
                    "closed_at": issue.closed_at.isoformat() if issue.closed_at else None,
                    "time_to_close_hours": time_to_close,
                    "comments": issue.comments,
                    "repository": repo.full_name,
                    "is_incident": is_incident,
                    "is_bug": is_bug,
                    "priority": self._extract_priority(labels),
                }
                issues.append(issue_data)
        except Exception as e:
            self.logger.error(f"Error iterating issues: {e}")
        
        return issues
    
    def _extract_priority(self, labels: List[str]) -> str:
        """Extract priority from labels."""
        priority_map = {
            "critical": "critical",
            "p0": "critical",
            "high": "high",
            "p1": "high",
            "medium": "medium",
            "p2": "medium",
            "low": "low",
            "p3": "low",
        }
        
        for label in labels:
            if label.lower() in priority_map:
                return priority_map[label.lower()]
        
        return "unknown"
    
    def _avg_time_to_close(self, issues: List[Dict]) -> float:
        """Calculate average time to close in hours."""
        close_times = [i.get("time_to_close_hours") for i in issues if i.get("time_to_close_hours")]
        return sum(close_times) / len(close_times) if close_times else 0
    
    def _group_by_priority(self, issues: List[Dict]) -> Dict[str, Dict]:
        """Group issues by priority."""
        by_priority = {}
        
        for issue in issues:
            priority = issue.get("priority", "unknown")
            if priority not in by_priority:
                by_priority[priority] = {"total": 0, "open": 0, "closed": 0}
            by_priority[priority]["total"] += 1
            if issue.get("state") == "open":
                by_priority[priority]["open"] += 1
            else:
                by_priority[priority]["closed"] += 1
        
        return by_priority
    
    def _daily_issue_stats(self, issues: List[Dict], days: int) -> Dict[str, Any]:
        """Calculate daily issue statistics."""
        created_daily = {}
        closed_daily = {}
        
        for issue in issues:
            if issue.get("created_at"):
                date_str = issue["created_at"][:10]
                created_daily[date_str] = created_daily.get(date_str, 0) + 1
            
            if issue.get("closed_at"):
                date_str = issue["closed_at"][:10]
                closed_daily[date_str] = closed_daily.get(date_str, 0) + 1
        
        return {
            "created_by_date": created_daily,
            "closed_by_date": closed_daily,
            "avg_created_per_day": len(issues) / max(days, 1),
        }
