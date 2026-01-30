"""
Base Collector Class
Abstract base class for all data collectors.
"""

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, Optional


class BaseCollector(ABC):
    """Abstract base class for data collectors."""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the collector with configuration.
        
        Args:
            config: Configuration dictionary for the collector
        """
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        self._last_collection: Optional[datetime] = None
        self._cached_data: Optional[Dict[str, Any]] = None
        self._cache_ttl_minutes: int = config.get("cache_ttl_minutes", 15)
    
    @abstractmethod
    async def collect(self, **kwargs) -> Dict[str, Any]:
        """
        Collect data from the source.
        
        Returns:
            Dictionary containing collected data
        """
        pass
    
    def _is_cache_valid(self) -> bool:
        """Check if cached data is still valid."""
        if not self._last_collection or not self._cached_data:
            return False
        
        from datetime import timedelta
        cache_age = datetime.utcnow() - self._last_collection
        return cache_age < timedelta(minutes=self._cache_ttl_minutes)
    
    def _update_cache(self, data: Dict[str, Any]) -> None:
        """Update the cache with new data."""
        self._cached_data = data
        self._last_collection = datetime.utcnow()
    
    def get_cached_data(self) -> Optional[Dict[str, Any]]:
        """Get cached data if valid."""
        if self._is_cache_valid():
            return self._cached_data
        return None
    
    async def collect_with_cache(self, **kwargs) -> Dict[str, Any]:
        """Collect data, using cache if available and valid."""
        cached = self.get_cached_data()
        if cached:
            self.logger.debug("Returning cached data")
            return cached
        
        data = await self.collect(**kwargs)
        self._update_cache(data)
        return data
    
    def health_check(self) -> Dict[str, Any]:
        """
        Check the health of the collector.
        
        Returns:
            Health status dictionary
        """
        return {
            "collector": self.__class__.__name__,
            "healthy": True,
            "last_collection": self._last_collection.isoformat() if self._last_collection else None,
            "cache_valid": self._is_cache_valid(),
        }
