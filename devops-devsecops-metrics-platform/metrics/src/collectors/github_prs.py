"""
GitHub Pull Requests Collector
Collects PR data from GitHub repositories for lead time and flow metrics.
"""

import os
from datetime import datetime, timedelta
from typing import Any, Dict, List

from github import Github

from .base import BaseCollector


class GitHubPRsCollector(BaseCollector):
    """Collector for GitHub pull request data."""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.token = os.environ.get(config.get("token_env_var", "GITHUB_TOKEN"))
        self.organization = config.get("organization", "")
        self.repositories = config.get("repositories", [])
        
        if self.token:
            self.github = Github(self.token)
        else:
            self.github = None
    
    async def collect(self, days: int = 30, **kwargs) -> Dict[str, Any]:
        """Collect pull request data."""
        if not self.github:
            return {"error": "No GitHub token configured", "pull_requests": []}
        
        since = datetime.utcnow() - timedelta(days=days)
        all_prs = []
        repo_stats = {}
        
        repos = await self._get_repositories()
        
        for repo in repos:
            try:
                prs = await self._collect_repo_prs(repo, since)
                all_prs.extend(prs)
                
                merged_prs = [p for p in prs if p.get("merged")]
                repo_stats[repo.full_name] = {
                    "total_prs": len(prs),
                    "merged_prs": len(merged_prs),
                    "open_prs": len([p for p in prs if p.get("state") == "open"]),
                    "avg_time_to_merge_hours": self._avg_time_to_merge(merged_prs),
                    "avg_review_comments": sum(p.get("review_comments", 0) for p in prs) / max(len(prs), 1),
                }
            except Exception as e:
                self.logger.error(f"Error collecting PRs from {repo.full_name}: {e}")
                repo_stats[repo.full_name] = {"error": str(e)}
        
        merged_prs = [p for p in all_prs if p.get("merged")]
        
        return {
            "collected_at": datetime.utcnow().isoformat(),
            "period_days": days,
            "total_prs": len(all_prs),
            "merged_prs": len(merged_prs),
            "open_prs": len([p for p in all_prs if p.get("state") == "open"]),
            "closed_without_merge": len([p for p in all_prs if p.get("state") == "closed" and not p.get("merged")]),
            "avg_time_to_merge_hours": self._avg_time_to_merge(merged_prs),
            "avg_time_to_first_review_hours": self._avg_time_to_first_review(all_prs),
            "repositories": repo_stats,
            "pull_requests": all_prs,
            "size_distribution": self._size_distribution(all_prs),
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
    
    async def _collect_repo_prs(self, repo, since: datetime) -> List[Dict[str, Any]]:
        """Collect pull requests from a single repository."""
        prs = []
        
        try:
            for pr in repo.get_pulls(state="all", sort="updated", direction="desc"):
                # Skip PRs updated before our window
                if pr.updated_at < since:
                    break
                
                time_to_merge = None
                if pr.merged and pr.merged_at and pr.created_at:
                    time_to_merge = (pr.merged_at - pr.created_at).total_seconds() / 3600
                
                pr_data = {
                    "number": pr.number,
                    "title": pr.title,
                    "state": pr.state,
                    "author": pr.user.login if pr.user else None,
                    "created_at": pr.created_at.isoformat() if pr.created_at else None,
                    "updated_at": pr.updated_at.isoformat() if pr.updated_at else None,
                    "merged": pr.merged,
                    "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
                    "closed_at": pr.closed_at.isoformat() if pr.closed_at else None,
                    "time_to_merge_hours": time_to_merge,
                    "additions": pr.additions,
                    "deletions": pr.deletions,
                    "changed_files": pr.changed_files,
                    "commits": pr.commits,
                    "review_comments": pr.review_comments,
                    "comments": pr.comments,
                    "repository": repo.full_name,
                    "base_branch": pr.base.ref,
                    "head_branch": pr.head.ref,
                    "labels": [l.name for l in pr.labels],
                    "size_category": self._categorize_size(pr.additions + pr.deletions),
                }
                prs.append(pr_data)
        except Exception as e:
            self.logger.error(f"Error iterating PRs: {e}")
        
        return prs
    
    def _categorize_size(self, changes: int) -> str:
        """Categorize PR size based on total changes."""
        if changes < 10:
            return "XS"
        elif changes < 50:
            return "S"
        elif changes < 200:
            return "M"
        elif changes < 500:
            return "L"
        else:
            return "XL"
    
    def _avg_time_to_merge(self, prs: List[Dict]) -> float:
        """Calculate average time to merge in hours."""
        merge_times = [p.get("time_to_merge_hours") for p in prs if p.get("time_to_merge_hours")]
        return sum(merge_times) / len(merge_times) if merge_times else 0
    
    def _avg_time_to_first_review(self, prs: List[Dict]) -> float:
        """Calculate average time to first review (placeholder - requires additional API calls)."""
        # This would require fetching review data for each PR
        # Returning 0 as placeholder
        return 0
    
    def _size_distribution(self, prs: List[Dict]) -> Dict[str, int]:
        """Calculate size distribution of PRs."""
        distribution = {"XS": 0, "S": 0, "M": 0, "L": 0, "XL": 0}
        for pr in prs:
            size = pr.get("size_category", "M")
            distribution[size] = distribution.get(size, 0) + 1
        return distribution
