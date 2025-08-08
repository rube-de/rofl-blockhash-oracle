"""
Connection pool management for Web3 connections.

This module provides the core Web3ConnectionManager with connection pooling,
failover, and endpoint management capabilities.
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict, List, Optional, Union
import structlog
from web3 import Web3
from web3.providers import HTTPProvider
from eth_typing import ChecksumAddress

from .models import RPCEndpoint, ChainConfig, HealthStatus
from .health_monitor import HealthMonitor

logger = structlog.get_logger(__name__)


class Web3ConnectionManager:
    """
    Manages Web3 connections with failover and health monitoring.
    
    Features:
    - Multi-endpoint RPC client with automatic failover
    - Connection pooling and retry logic
    - Health checks for RPC endpoints
    - Chain-specific configuration support
    - Background health monitoring
    """
    
    def __init__(
        self,
        health_check_interval: float = 60.0,
        max_concurrent_connections: int = 10,
        default_timeout: float = 30.0,
    ) -> None:
        """
        Initialize the Web3 connection manager.
        
        Args:
            health_check_interval: Interval between health checks in seconds
            max_concurrent_connections: Maximum concurrent connections per chain
            default_timeout: Default timeout for requests in seconds
        """
        self.health_check_interval = health_check_interval
        self.max_concurrent_connections = max_concurrent_connections
        self.default_timeout = default_timeout
        
        # Chain configurations
        self._chain_configs: Dict[str, ChainConfig] = {}
        self._endpoints: Dict[str, List[RPCEndpoint]] = {}
        self._active_endpoints: Dict[str, int] = {}  # Chain -> active endpoint index
        
        # Connection pools
        self._connections: Dict[str, Web3] = {}
        self._connection_semaphores: Dict[str, asyncio.Semaphore] = {}
        
        # Health monitoring
        self._health_monitor = HealthMonitor(
            health_check_interval=health_check_interval
        )
        
        logger.info("Web3ConnectionManager initialized")
    
    async def __aenter__(self) -> "Web3ConnectionManager":
        """Async context manager entry."""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.stop()
    
    async def start(self) -> None:
        """Start the connection manager and health monitoring."""
        await self._health_monitor.start()
        
        # Start background health monitoring if we have endpoints
        if self._endpoints:
            self._health_monitor.start_monitoring(self._endpoints)
        
        logger.info("Web3ConnectionManager started")
    
    async def stop(self) -> None:
        """Stop the connection manager and cleanup resources."""
        await self._health_monitor.stop()
        
        # Clear connections
        self._connections.clear()
        self._connection_semaphores.clear()
        
        logger.info("Web3ConnectionManager stopped")
    
    def add_chain_config(self, chain_id: str, config: ChainConfig) -> None:
        """
        Add chain configuration.
        
        Args:
            chain_id: Unique chain identifier
            config: Chain configuration
        """
        self._chain_configs[chain_id] = config
        if chain_id not in self._endpoints:
            self._endpoints[chain_id] = []
        if chain_id not in self._connection_semaphores:
            self._connection_semaphores[chain_id] = asyncio.Semaphore(
                self.max_concurrent_connections
            )
        
        logger.info(f"Added chain config for {chain_id}: {config.name}")
    
    def add_endpoint(
        self,
        chain_id: str,
        endpoint_url: str,
        priority: int = 100,
        timeout: Optional[float] = None,
        max_retries: int = 3,
    ) -> None:
        """
        Add RPC endpoint for a chain.
        
        Args:
            chain_id: Chain identifier
            endpoint_url: RPC endpoint URL
            priority: Endpoint priority (lower = higher priority)
            timeout: Request timeout (uses default if None)
            max_retries: Maximum retry attempts
        """
        if chain_id not in self._endpoints:
            self._endpoints[chain_id] = []
        
        endpoint = RPCEndpoint(
            url=endpoint_url,
            priority=priority,
            timeout=timeout or self.default_timeout,
            max_retries=max_retries,
        )
        
        self._endpoints[chain_id].append(endpoint)
        
        # Sort endpoints by priority (lower = higher priority)
        self._endpoints[chain_id].sort(key=lambda x: x.priority)
        
        # Reset active endpoint to highest priority
        self._active_endpoints[chain_id] = 0
        
        logger.info(f"Added endpoint for {chain_id}: {endpoint_url} (priority: {priority})")
    
    def get_connection(self, chain_id: str) -> Web3:
        """
        Get Web3 connection for a chain.
        
        Args:
            chain_id: Chain identifier
            
        Returns:
            Web3 connection instance
            
        Raises:
            ValueError: If chain not configured or no healthy endpoints
        """
        if chain_id not in self._chain_configs:
            raise ValueError(f"Chain {chain_id} not configured")
        
        if chain_id not in self._endpoints or not self._endpoints[chain_id]:
            raise ValueError(f"No endpoints configured for chain {chain_id}")
        
        # Check if we have a cached connection
        if chain_id in self._connections:
            connection = self._connections[chain_id]
            if connection.is_connected():
                return connection
            else:
                # Connection lost, remove from cache
                del self._connections[chain_id]
        
        # Find healthy endpoint
        healthy_endpoint = self._get_healthy_endpoint(chain_id)
        if not healthy_endpoint:
            raise ValueError(f"No healthy endpoints available for chain {chain_id}")
        
        # Create new connection
        provider = HTTPProvider(str(healthy_endpoint.url))
        connection = Web3(provider)
        
        # Cache the connection
        self._connections[chain_id] = connection
        
        logger.info(f"Created Web3 connection for {chain_id} using {healthy_endpoint.url}")
        return connection
    
    @asynccontextmanager
    async def get_async_connection(self, chain_id: str) -> AsyncGenerator[Web3, None]:
        """
        Get async Web3 connection with connection pooling.
        
        Args:
            chain_id: Chain identifier
            
        Yields:
            Web3 connection instance
        """
        if chain_id not in self._connection_semaphores:
            raise ValueError(f"Chain {chain_id} not configured")
        
        async with self._connection_semaphores[chain_id]:
            connection = self.get_connection(chain_id)
            try:
                yield connection
            finally:
                pass  # Connection will be reused from cache
    
    def rotate_endpoint(self, chain_id: str) -> None:
        """
        Switch to next healthy endpoint for a chain.
        
        Args:
            chain_id: Chain identifier
        """
        if chain_id not in self._endpoints:
            logger.warning(f"No endpoints configured for chain {chain_id}")
            return
        
        endpoints = self._endpoints[chain_id]
        if len(endpoints) <= 1:
            logger.warning(f"Only one endpoint configured for chain {chain_id}")
            return
        
        current_idx = self._active_endpoints.get(chain_id, 0)
        
        # Try to find next healthy endpoint
        for i in range(1, len(endpoints)):
            next_idx = (current_idx + i) % len(endpoints)
            endpoint = endpoints[next_idx]
            
            if endpoint.health_status in (HealthStatus.HEALTHY, HealthStatus.DEGRADED):
                self._active_endpoints[chain_id] = next_idx
                # Clear cached connection to force new connection
                if chain_id in self._connections:
                    del self._connections[chain_id]
                
                logger.info(
                    f"Rotated endpoint for {chain_id} to {endpoint.url} "
                    f"(health: {endpoint.health_status})"
                )
                return
        
        logger.warning(f"No healthy endpoints available for rotation on chain {chain_id}")
    
    async def check_health(self) -> Dict[str, Dict[str, Any]]:
        """
        Check health of all configured endpoints.
        
        Returns:
            Dictionary with health status for each chain and endpoint
        """
        health_status = await self._health_monitor.check_all_endpoints(self._endpoints)
        
        # Add chain names and active endpoint info
        for chain_id in health_status:
            chain_config = self._chain_configs.get(chain_id)
            if chain_config:
                health_status[chain_id]["chain_name"] = chain_config.name
            health_status[chain_id]["active_endpoint"] = self._active_endpoints.get(chain_id, 0)
        
        return health_status
    
    def _get_healthy_endpoint(self, chain_id: str) -> Optional[RPCEndpoint]:
        """
        Get the best available healthy endpoint for a chain.
        
        Args:
            chain_id: Chain identifier
            
        Returns:
            Healthy endpoint or None if no healthy endpoints available
        """
        if chain_id not in self._endpoints:
            return None
        
        endpoints = self._endpoints[chain_id]
        if not endpoints:
            return None
        
        # Try active endpoint first
        active_idx = self._active_endpoints.get(chain_id, 0)
        if active_idx < len(endpoints):
            active_endpoint = endpoints[active_idx]
            if active_endpoint.health_status in (HealthStatus.HEALTHY, HealthStatus.DEGRADED):
                return active_endpoint
        
        # Find best healthy endpoint by priority
        for endpoint in endpoints:
            if endpoint.health_status in (HealthStatus.HEALTHY, HealthStatus.DEGRADED):
                return endpoint
        
        # If no healthy endpoints, return the highest priority one
        return endpoints[0] if endpoints else None