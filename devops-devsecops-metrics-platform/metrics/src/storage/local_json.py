"""
Local JSON Storage
Stores metrics data in local JSON files with history management.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class LocalJSONStorage:
    """Manages local JSON storage for metrics with history."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.storage_dir = Path(config.get("storage_dir", "./data"))
        self.history_dir = self.storage_dir / "history"
        self.latest_dir = self.storage_dir / "latest"
        
        # History retention
        self.max_history_days = config.get("max_history_days", 90)
        self.max_history_entries = config.get("max_history_entries", 1000)
        
        # Ensure directories exist
        self._ensure_directories()
    
    def _ensure_directories(self):
        """Ensure storage directories exist."""
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.history_dir.mkdir(parents=True, exist_ok=True)
        self.latest_dir.mkdir(parents=True, exist_ok=True)
    
    def store(self, metrics: Dict[str, Any], snapshot_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Store metrics snapshot.
        
        Args:
            metrics: Metrics data to store
            snapshot_name: Optional name for the snapshot
            
        Returns:
            Storage result
        """
        try:
            timestamp = datetime.utcnow()
            snapshot_id = snapshot_name or timestamp.strftime("%Y%m%d_%H%M%S")
            
            # Prepare data with metadata
            data = {
                "snapshot_id": snapshot_id,
                "timestamp": timestamp.isoformat(),
                "metrics": metrics,
            }
            
            # Store as latest
            latest_result = self._store_latest(data)
            
            # Store in history
            history_result = self._store_history(data, snapshot_id)
            
            # Clean old history
            self._cleanup_history()
            
            logger.info(f"Stored metrics snapshot: {snapshot_id}")
            
            return {
                "success": True,
                "snapshot_id": snapshot_id,
                "timestamp": timestamp.isoformat(),
                "latest": latest_result,
                "history": history_result,
            }
            
        except Exception as e:
            logger.error(f"Error storing metrics: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _store_latest(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Store latest metrics snapshot."""
        file_path = self.latest_dir / "metrics.json"
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
        
        return {
            "file_path": str(file_path),
            "size_bytes": file_path.stat().st_size,
        }
    
    def _store_history(self, data: Dict[str, Any], snapshot_id: str) -> Dict[str, Any]:
        """Store metrics in history."""
        # Daily directory structure
        date_str = datetime.utcnow().strftime("%Y/%m/%d")
        date_dir = self.history_dir / date_str
        date_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = date_dir / f"{snapshot_id}.json"
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
        
        return {
            "file_path": str(file_path),
            "size_bytes": file_path.stat().st_size,
        }
    
    def _cleanup_history(self):
        """Clean up old history entries."""
        cutoff_date = datetime.utcnow() - timedelta(days=self.max_history_days)
        
        # Walk through history directory
        for year_dir in self.history_dir.iterdir():
            if not year_dir.is_dir():
                continue
            
            for month_dir in year_dir.iterdir():
                if not month_dir.is_dir():
                    continue
                
                for day_dir in month_dir.iterdir():
                    if not day_dir.is_dir():
                        continue
                    
                    try:
                        dir_date = datetime.strptime(
                            f"{year_dir.name}/{month_dir.name}/{day_dir.name}",
                            "%Y/%m/%d"
                        )
                        
                        if dir_date < cutoff_date:
                            # Remove old directory
                            for file in day_dir.iterdir():
                                file.unlink()
                            day_dir.rmdir()
                            logger.debug(f"Cleaned up history: {day_dir}")
                    except ValueError:
                        continue
    
    def get_latest(self) -> Optional[Dict[str, Any]]:
        """Get the latest metrics snapshot."""
        file_path = self.latest_dir / "metrics.json"
        
        if not file_path.exists():
            return None
        
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error reading latest metrics: {e}")
            return None
    
    def get_history(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get historical metrics.
        
        Args:
            start_date: Start of date range
            end_date: End of date range
            limit: Maximum number of entries to return
            
        Returns:
            List of metric snapshots
        """
        if end_date is None:
            end_date = datetime.utcnow()
        if start_date is None:
            start_date = end_date - timedelta(days=30)
        
        snapshots = []
        
        # Iterate through date range
        current_date = start_date
        while current_date <= end_date:
            date_str = current_date.strftime("%Y/%m/%d")
            date_dir = self.history_dir / date_str
            
            if date_dir.exists():
                for file_path in sorted(date_dir.glob("*.json")):
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            snapshot = json.load(f)
                            snapshots.append(snapshot)
                    except Exception as e:
                        logger.warning(f"Error reading history file {file_path}: {e}")
            
            current_date += timedelta(days=1)
        
        # Sort by timestamp (newest first)
        snapshots.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        # Apply limit
        if limit:
            snapshots = snapshots[:limit]
        
        return snapshots
    
    def get_snapshot(self, snapshot_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific snapshot by ID.
        
        Args:
            snapshot_id: Snapshot identifier
            
        Returns:
            Snapshot data or None
        """
        # Try to parse date from snapshot_id
        try:
            # Assume format: YYYYMMDD_HHMMSS
            snapshot_date = datetime.strptime(snapshot_id[:8], "%Y%m%d")
            date_str = snapshot_date.strftime("%Y/%m/%d")
            file_path = self.history_dir / date_str / f"{snapshot_id}.json"
            
            if file_path.exists():
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        
        # Fall back to searching
        for file_path in self.history_dir.rglob(f"{snapshot_id}.json"):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                continue
        
        return None
    
    def get_trend_data(
        self,
        metric_path: str,
        days: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Get trend data for a specific metric.
        
        Args:
            metric_path: Dot-separated path to metric (e.g., "dora.deployment_frequency.value")
            days: Number of days to include
            
        Returns:
            List of {timestamp, value} pairs
        """
        history = self.get_history(
            start_date=datetime.utcnow() - timedelta(days=days)
        )
        
        trend_data = []
        
        for snapshot in history:
            timestamp = snapshot.get("timestamp")
            value = self._get_nested_value(snapshot.get("metrics", {}), metric_path)
            
            if value is not None:
                trend_data.append({
                    "timestamp": timestamp,
                    "value": value,
                })
        
        # Sort chronologically
        trend_data.sort(key=lambda x: x["timestamp"])
        
        return trend_data
    
    def _get_nested_value(self, data: Dict[str, Any], path: str) -> Any:
        """Get a nested value from a dictionary using dot notation."""
        keys = path.split(".")
        value = data
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        
        return value
    
    def delete_snapshot(self, snapshot_id: str) -> bool:
        """Delete a specific snapshot."""
        try:
            snapshot_date = datetime.strptime(snapshot_id[:8], "%Y%m%d")
            date_str = snapshot_date.strftime("%Y/%m/%d")
            file_path = self.history_dir / date_str / f"{snapshot_id}.json"
            
            if file_path.exists():
                file_path.unlink()
                logger.info(f"Deleted snapshot: {snapshot_id}")
                return True
        except Exception as e:
            logger.error(f"Error deleting snapshot: {e}")
        
        return False
    
    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        history_files = list(self.history_dir.rglob("*.json"))
        
        total_size = sum(f.stat().st_size for f in history_files)
        
        oldest = None
        newest = None
        
        if history_files:
            sorted_files = sorted(history_files, key=lambda f: f.stat().st_mtime)
            oldest = datetime.fromtimestamp(sorted_files[0].stat().st_mtime).isoformat()
            newest = datetime.fromtimestamp(sorted_files[-1].stat().st_mtime).isoformat()
        
        return {
            "total_snapshots": len(history_files),
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "oldest_snapshot": oldest,
            "newest_snapshot": newest,
            "retention_days": self.max_history_days,
        }
