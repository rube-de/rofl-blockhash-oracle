"""Main service class for Header Oracle."""

import asyncio
from datetime import datetime
from typing import Dict, Any, Optional

from aiohttp import web, ClientSession
import structlog

from .config import ServiceConfig
from .health import HealthChecker


logger = structlog.get_logger(__name__)


class HeaderOracleService:
    """Main Header Oracle service."""
    
    def __init__(self, config: ServiceConfig):
        self.config = config
        self.app: Optional[web.Application] = None
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
        self.health_checker = HealthChecker(config)
        self.http_session: Optional[ClientSession] = None
        self._running = False
        self._health_task: Optional[asyncio.Task] = None
    
    async def start(self) -> None:
        """Start the service."""
        if self._running:
            return
        
        logger.info("Starting Header Oracle service")
        
        try:
            # Create HTTP session
            self.http_session = ClientSession()
            
            # Set up web application
            self.app = web.Application()
            self._setup_routes()
            
            # Start web server
            self.runner = web.AppRunner(self.app)
            await self.runner.setup()
            
            self.site = web.TCPSite(
                self.runner,
                host=self.config.host,
                port=self.config.port
            )
            await self.site.start()
            
            # Start health checker
            self._health_task = asyncio.create_task(
                self.health_checker.run()
            )
            
            self._running = True
            
            logger.info("Header Oracle service started",
                       host=self.config.host,
                       port=self.config.port)
            
            # Keep service running
            while self._running:
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error("Failed to start service", error=str(e))
            await self.stop()
            raise
    
    async def stop(self) -> None:
        """Stop the service."""
        if not self._running:
            return
        
        logger.info("Stopping Header Oracle service")
        self._running = False
        
        # Stop health checker
        if self._health_task and not self._health_task.done():
            self._health_task.cancel()
            try:
                await self._health_task
            except asyncio.CancelledError:
                pass
        
        # Stop web server
        if self.site:
            await self.site.stop()
        
        if self.runner:
            await self.runner.cleanup()
        
        # Close HTTP session
        if self.http_session:
            await self.http_session.close()
        
        logger.info("Header Oracle service stopped")
    
    def _setup_routes(self) -> None:
        """Set up HTTP routes."""
        self.app.router.add_get("/health", self._health_handler)
        self.app.router.add_get("/health/ready", self._readiness_handler)
        self.app.router.add_get("/health/live", self._liveness_handler)
        self.app.router.add_get("/metrics", self._metrics_handler)
    
    async def _health_handler(self, request: web.Request) -> web.Response:
        """Health check endpoint."""
        health_status = await self.health_checker.get_health_status()
        
        status_code = 200 if health_status["healthy"] else 503
        
        return web.json_response(health_status, status=status_code)
    
    async def _readiness_handler(self, request: web.Request) -> web.Response:
        """Readiness probe endpoint."""
        ready = await self.health_checker.is_ready()
        
        response = {
            "ready": ready,
            "timestamp": datetime.utcnow().isoformat(),
            "service": self.config.name,
            "version": self.config.version,
        }
        
        status_code = 200 if ready else 503
        return web.json_response(response, status=status_code)
    
    async def _liveness_handler(self, request: web.Request) -> web.Response:
        """Liveness probe endpoint."""
        alive = self._running
        
        response = {
            "alive": alive,
            "timestamp": datetime.utcnow().isoformat(),
            "service": self.config.name,
            "version": self.config.version,
        }
        
        status_code = 200 if alive else 503
        return web.json_response(response, status=status_code)
    
    async def _metrics_handler(self, request: web.Request) -> web.Response:
        """Basic metrics endpoint."""
        metrics = await self.health_checker.get_metrics()
        
        return web.json_response(metrics)