"""
GitHub Commits Collector
Collects commit data from GitHub repositories for DORA metrics calculation.
"""

import asyncio
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx
from github import Github

from .base import BaseCollector


class GitHubCommitsCollector(BaseCollector):
    """Collector for GitHub commit data."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_url = config.get("api_url", "https://api.github.com")
        self.token = os.environ.get(config.get("token_env_var", "GITHUB_TOKEN"))
        self.organization = config.get("organization", "")
        self.repositories = config.get("repositories", [])
        self.retry_attempts = config.get("retry_attempts", 3)
        self.retry_delay = config.get("retry_delay_seconds", 5)
        
        if self.token:
            self.github = Github(self.token)
        else:
            self.github = None
            self.logger.warning("No GitHub token configured")
    
    async def collect(self, days: int = 30, **kwargs) -> Dict[str, Any]:
        """
        Collect commit data from configured repositories.
        
        Args:
            days: Number of days to look back
            
        Returns:
            Dictionary containing commit metrics
        """
        if not self.github:
            return self._empty_result("No GitHub token configured")
        
        since = datetime.utcnow() - timedelta(days=days)
        all_commits = []
        repo_stats = {}
        
        repos = await self._get_repositories()
        
        for repo in repos:
            try:
                commits = await self._collect_repo_commits(repo, since)
                all_commits.extend(commits)
                repo_stats[repo.full_name] = {
                    "commit_count": len(commits),
                    "contributors": len(set(c.get("author") for c in commits if c.get("author"))),
                    "first_commit": min((c["date"] for c in commits), default=None),
                    "last_commit": max((c["date"] for c in commits), default=None),
                }
            except Exception as e:
                self.logger.error(f"Error collecting commits from {repo.full_name}: {e}")
                repo_stats[repo.full_name] = {"error": str(e)}
        
        return {
            "collected_at": datetime.utcnow().isoformat(),
            "period_days": days,
            "total_commits": len(all_commits),
            "unique_contributors": len(set(c.get("author") for c in all_commits if c.get("author"))),
            "repositories": repo_stats,
            "commits": all_commits,
            "daily_stats": self._calculate_daily_stats(all_commits, days),
        }
    
    async def _get_repositories(self) -> List:
        """Get list of repositories to collect from."""
        repos = []
        
        if self.repositories:
            # Specific repositories configured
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
            # All repositories in organization
            try:
                org = self.github.get_organization(self.organization)
                repos = list(org.get_repos(type="all"))
            except Exception as e:
                self.logger.error(f"Error getting organization repos: {e}")
        
        return repos
    
    async def _collect_repo_commits(self, repo, since: datetime) -> List[Dict[str, Any]]:
        """Collect commits from a single repository."""
        commits = []
        
        try:
            for commit in repo.get_commits(since=since):
                commit_data = {
                    "sha": commit.sha,
                    "message": commit.commit.message,
                    "author": commit.commit.author.name if commit.commit.author else None,
                    "author_email": commit.commit.author.email if commit.commit.author else None,
                    "date": commit.commit.author.date.isoformat() if commit.commit.author else None,
                    "repository": repo.full_name,
                    "additions": commit.stats.additions if commit.stats else 0,
                    "deletions": commit.stats.deletions if commit.stats else 0,
                    "files_changed": len(commit.files) if commit.files else 0,
                    "parents": len(commit.parents),
                    "is_merge": len(commit.parents) > 1,
                }
                commits.append(commit_data)
        except Exception as e:
            self.logger.error(f"Error iterating commits: {e}")
        
        return commits
    
    def _calculate_daily_stats(self, commits: List[Dict], days: int) -> Dict[str, Any]:
        """Calculate daily commit statistics."""
        daily = {}
        
        for commit in commits:
            if commit.get("date"):
                date_str = commit["date"][:10]  # YYYY-MM-DD
                if date_str not in daily:
                    daily[date_str] = {
                        "count": 0,
                        "contributors": set(),
                        "additions": 0,
                        "deletions": 0,
                    }
                daily[date_str]["count"] += 1
                if commit.get("author"):
                    daily[date_str]["contributors"].add(commit["author"])
                daily[date_str]["additions"] += commit.get("additions", 0)
                daily[date_str]["deletions"] += commit.get("deletions", 0)
        
        # Convert sets to counts for JSON serialization
        for date_str in daily:
            daily[date_str]["contributors"] = len(daily[date_str]["contributors"])
        
        return {
            "by_date": daily,
            "average_per_day": len(commits) / max(days, 1),
            "active_days": len(daily),
            "inactive_days": days - len(daily),
        }
    
    def _empty_result(self, reason: str) -> Dict[str, Any]:
        """Return empty result with reason."""
        return {
            "collected_at": datetime.utcnow().isoformat(),
            "total_commits": 0,
            "error": reason,
        }
