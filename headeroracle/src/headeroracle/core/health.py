"""Health check functionality for Header Oracle service."""

import asyncio
import time
from datetime import datetime
from typing import Dict, Any, List, Optional

import structlog
from aiohttp import ClientSession, ClientTimeout

from .config import ServiceConfig


logger = structlog.get_logger(__name__)


class HealthCheck:
    """Individual health check."""
    
    def __init__(self, name: str, check_func, timeout: float = 5.0):
        self.name = name
        self.check_func = check_func
        self.timeout = timeout
        self.last_check_time: Optional[float] = None
        self.last_result: bool = False
        self.last_error: Optional[str] = None
    
    async def run(self) -> bool:
        """Run the health check."""
        try:
            self.last_check_time = time.time()
            result = await asyncio.wait_for(
                self.check_func(),
                timeout=self.timeout
            )
            self.last_result = bool(result)
            self.last_error = None
            return self.last_result
        
        except asyncio.TimeoutError:
            self.last_result = False
            self.last_error = f"Health check timed out after {self.timeout}s"
            return False
        
        except Exception as e:
            self.last_result = False
            self.last_error = str(e)
            return False


class HealthChecker:
    """Manages health checks for the service."""
    
    def __init__(self, config: ServiceConfig):
        self.config = config
        self.http_session: Optional[ClientSession] = None
        self.start_time = time.time()
        self.health_checks: List[HealthCheck] = []
        self._setup_health_checks()
    
    def _setup_health_checks(self) -> None:
        """Set up health checks."""
        # Basic service health check
        self.health_checks.append(
            HealthCheck("service", self._check_service_health)
        )
        
        # Ethereum RPC health check
        if self.config.ethereum.rpc_urls:
            self.health_checks.append(
                HealthCheck("ethereum_rpc", self._check_ethereum_rpc, timeout=10.0)
            )
        
        # Sapphire RPC health check
        if self.config.sapphire.rpc_url:
            self.health_checks.append(
                HealthCheck("sapphire_rpc", self._check_sapphire_rpc, timeout=10.0)
            )
        
        # ROFL API health check (only in ROFL mode)
        if self.config.rofl.mode == "rofl":
            self.health_checks.append(
                HealthCheck("rofl_api", self._check_rofl_api, timeout=10.0)
            )
    
    async def run(self) -> None:
        """Run periodic health checks."""
        if not self.http_session:
            timeout = ClientTimeout(total=30)
            self.http_session = ClientSession(timeout=timeout)
        
        while True:
            await self._run_all_checks()
            await asyncio.sleep(self.config.health_check_interval)
    
    async def _run_all_checks(self) -> None:
        """Run all health checks."""
        tasks = [check.run() for check in self.health_checks]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        failed_checks = []
        for i, result in enumerate(results):
            check = self.health_checks[i]
            if isinstance(result, Exception) or not result:
                failed_checks.append(check.name)
        
        if failed_checks:
            logger.warning("Health checks failed", failed_checks=failed_checks)
        else:
            logger.debug("All health checks passed")
    
    async def get_health_status(self) -> Dict[str, Any]:
        """Get comprehensive health status."""
        # Run all checks
        await self._run_all_checks()
        
        checks_status = {}
        overall_healthy = True
        
        for check in self.health_checks:
            checks_status[check.name] = {
                "healthy": check.last_result,
                "last_check": check.last_check_time,
                "error": check.last_error,
            }
            if not check.last_result:
                overall_healthy = False
        
        return {
            "healthy": overall_healthy,
            "timestamp": datetime.utcnow().isoformat(),
            "uptime_seconds": time.time() - self.start_time,
            "service": self.config.name,
            "version": self.config.version,
            "checks": checks_status,
        }
    
    async def is_ready(self) -> bool:
        """Check if service is ready to serve requests."""
        # Service is ready if basic service check passes
        service_check = next((c for c in self.health_checks if c.name == "service"), None)
        if service_check:
            await service_check.run()
            return service_check.last_result
        return True
    
    async def get_metrics(self) -> Dict[str, Any]:
        """Get basic metrics."""
        return {
            "uptime_seconds": time.time() - self.start_time,
            "timestamp": datetime.utcnow().isoformat(),
            "service": self.config.name,
            "version": self.config.version,
            "config": {
                "ethereum_rpc_count": len(self.config.ethereum.rpc_urls),
                "rofl_mode": self.config.rofl.mode,
                "debug": self.config.debug,
            }
        }
    
    async def _check_service_health(self) -> bool:
        """Basic service health check."""
        return True  # Service is running if this is called
    
    async def _check_ethereum_rpc(self) -> bool:
        """Check Ethereum RPC connectivity."""
        if not self.http_session or not self.config.ethereum.rpc_urls:
            return False
        
        # Test the first RPC URL
        rpc_url = self.config.ethereum.rpc_urls[0]
        
        payload = {
            "jsonrpc": "2.0",
            "method": "eth_chainId",
            "params": [],
            "id": 1
        }
        
        try:
            async with self.http_session.post(rpc_url, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    return "result" in data
                return False
        except Exception:
            return False
    
    async def _check_sapphire_rpc(self) -> bool:
        """Check Sapphire RPC connectivity."""
        if not self.http_session:
            return False
        
        # Use local URL if in local mode
        rpc_url = (self.config.rofl.local_sapphire_url 
                  if self.config.rofl.mode == "local" 
                  else self.config.sapphire.rpc_url)
        
        payload = {
            "jsonrpc": "2.0",
            "method": "eth_chainId",
            "params": [],
            "id": 1
        }
        
        try:
            async with self.http_session.post(rpc_url, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    return "result" in data
                return False
        except Exception:
            return False
    
    async def _check_rofl_api(self) -> bool:
        """Check ROFL API connectivity."""
        if not self.http_session:
            return False
        
        try:
            # Check ROFL API health endpoint
            health_url = f"{self.config.rofl.api_url}/health"
            async with self.http_session.get(health_url) as response:
                return response.status == 200
        except Exception:
            return False