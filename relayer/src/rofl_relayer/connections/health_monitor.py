"""
Health monitoring functionality for Web3 connections.

This module provides health check and monitoring capabilities for RPC endpoints.
"""

import asyncio
import time
from typing import Any, Dict, Optional
import aiohttp
import structlog

from .models import RPCEndpoint, HealthStatus

logger = structlog.get_logger(__name__)


class HealthMonitor:
    """
    Health monitoring for RPC endpoints.
    
    This class provides methods for checking endpoint health and
    managing background health monitoring tasks.
    """
    
    def __init__(
        self,
        health_check_interval: float = 60.0,
        session_timeout: float = 10.0
    ):
        """
        Initialize the health monitor.
        
        Args:
            health_check_interval: Interval between health checks in seconds
            session_timeout: Timeout for health check HTTP requests
        """
        self.health_check_interval = health_check_interval
        self.session_timeout = session_timeout
        self._health_check_session: Optional[aiohttp.ClientSession] = None
        self._health_monitor_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
    
    async def start(self) -> None:
        """Start the health monitoring session."""
        if self._health_check_session is not None:
            logger.warning("Health monitor already started")
            return
        
        # Create HTTP session for health checks
        connector = aiohttp.TCPConnector(limit=50, limit_per_host=10)
        timeout = aiohttp.ClientTimeout(total=self.session_timeout)
        self._health_check_session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout
        )
        
        logger.info("Health monitor started")
    
    async def stop(self) -> None:
        """Stop the health monitoring and cleanup resources."""
        self._shutdown_event.set()
        
        if self._health_monitor_task:
            self._health_monitor_task.cancel()
            try:
                await self._health_monitor_task
            except asyncio.CancelledError:
                pass
            self._health_monitor_task = None
        
        if self._health_check_session:
            await self._health_check_session.close()
            self._health_check_session = None
        
        logger.info("Health monitor stopped")
    
    async def check_endpoint_health(self, endpoint: RPCEndpoint) -> HealthStatus:
        """
        Check health of a single endpoint.
        
        Args:
            endpoint: RPC endpoint to check
            
        Returns:
            Health status of the endpoint
        """
        if not self._health_check_session:
            return HealthStatus.UNKNOWN
        
        start_time = time.time()
        
        try:
            # Simple JSON-RPC call to check connectivity
            payload = {
                "jsonrpc": "2.0",
                "method": "eth_blockNumber",
                "params": [],
                "id": 1
            }
            
            async with self._health_check_session.post(
                str(endpoint.url),
                json=payload,
                timeout=aiohttp.ClientTimeout(total=endpoint.timeout)
            ) as response:
                response_time_ms = (time.time() - start_time) * 1000
                
                if response.status == 200:
                    data = await response.json()
                    if "result" in data:
                        endpoint.record_success(response_time_ms)
                        endpoint.last_health_check = time.time()
                        return endpoint.health_status
                    else:
                        endpoint.record_failure()
                        return HealthStatus.UNHEALTHY
                else:
                    endpoint.record_failure()
                    return HealthStatus.UNHEALTHY
        
        except Exception as e:
            logger.debug(f"Health check failed for {endpoint.url}: {e}")
            endpoint.record_failure()
            endpoint.last_health_check = time.time()
            return HealthStatus.UNHEALTHY
    
    async def check_all_endpoints(
        self,
        endpoints: Dict[str, list[RPCEndpoint]]
    ) -> Dict[str, Dict[str, Any]]:
        """
        Check health of all configured endpoints.
        
        Args:
            endpoints: Dictionary mapping chain IDs to lists of endpoints
            
        Returns:
            Dictionary with health status for each chain and endpoint
        """
        health_status: Dict[str, Dict[str, Any]] = {}
        
        for chain_id, chain_endpoints in endpoints.items():
            chain_health: Dict[str, Any] = {
                "endpoints": [],
            }
            
            for endpoint in chain_endpoints:
                endpoint_health = await self.check_endpoint_health(endpoint)
                endpoint_info = {
                    "url": str(endpoint.url),
                    "priority": endpoint.priority,
                    "health_status": endpoint_health,
                    "response_time_ms": endpoint.response_time_ms,
                    "success_rate": endpoint.success_rate,
                    "consecutive_failures": endpoint.consecutive_failures,
                }
                chain_health["endpoints"].append(endpoint_info)
            
            health_status[chain_id] = chain_health
        
        return health_status
    
    async def monitor_loop(
        self,
        endpoints: Dict[str, list[RPCEndpoint]]
    ) -> None:
        """
        Background health monitoring loop.
        
        Args:
            endpoints: Dictionary mapping chain IDs to lists of endpoints
        """
        logger.info("Starting health monitor loop")
        
        while not self._shutdown_event.is_set():
            try:
                # Check health of all endpoints
                await self.check_all_endpoints(endpoints)
                
                # Wait for next check
                try:
                    await asyncio.wait_for(
                        self._shutdown_event.wait(),
                        timeout=self.health_check_interval
                    )
                except asyncio.TimeoutError:
                    continue  # Continue with next health check
                
            except Exception as e:
                logger.error(f"Error in health monitor loop: {e}")
                # Wait a bit before retrying
                try:
                    await asyncio.wait_for(
                        self._shutdown_event.wait(),
                        timeout=30.0
                    )
                except asyncio.TimeoutError:
                    continue
        
        logger.info("Health monitor loop stopped")
    
    def start_monitoring(
        self,
        endpoints: Dict[str, list[RPCEndpoint]]
    ) -> asyncio.Task:
        """
        Start background health monitoring task.
        
        Args:
            endpoints: Dictionary mapping chain IDs to lists of endpoints
            
        Returns:
            The created monitoring task
        """
        if self._health_monitor_task is not None:
            logger.warning("Health monitoring already running")
            return self._health_monitor_task
        
        self._health_monitor_task = asyncio.create_task(
            self.monitor_loop(endpoints)
        )
        
        logger.info(f"Started health monitoring with {self.health_check_interval}s interval")
        return self._health_monitor_task