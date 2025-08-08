#!/usr/bin/env python3
"""Main entry point for the ROFL Relayer Service."""

import asyncio
import signal
import sys
from typing import Optional

import structlog

from rofl_relayer.config.settings import Settings
from rofl_relayer.core.orchestrator import RelayerOrchestrator
from rofl_relayer.utils.logging import setup_logging

logger = structlog.get_logger(__name__)


class RelayerService:
    """Main relayer service class."""

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize the relayer service."""
        self.settings = settings or Settings()
        self.orchestrator: Optional[RelayerOrchestrator] = None
        self.shutdown_event = asyncio.Event()

    async def start(self) -> None:
        """Start the relayer service."""
        logger.info("Starting ROFL Relayer Service", version="1.0.0")

        try:
            # Initialize the orchestrator
            self.orchestrator = RelayerOrchestrator(self.settings)
            await self.orchestrator.initialize()

            # Start the main service loop
            logger.info("Relayer service initialized successfully")
            await self.orchestrator.run()

        except Exception as e:
            logger.error("Failed to start relayer service", error=str(e))
            raise

    async def stop(self) -> None:
        """Stop the relayer service gracefully."""
        logger.info("Stopping ROFL Relayer Service")

        if self.orchestrator:
            await self.orchestrator.shutdown()

        self.shutdown_event.set()
        logger.info("Relayer service stopped")

    def setup_signal_handlers(self) -> None:
        """Set up signal handlers for graceful shutdown."""

        def signal_handler(sig, frame):
            logger.info("Received shutdown signal", signal=sig)
            asyncio.create_task(self.stop())

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)


async def main():
    """Main async entry point."""
    # Set up logging
    setup_logging()

    # Create and start the service
    service = RelayerService()
    service.setup_signal_handlers()

    try:
        await service.start()
        # Wait for shutdown signal
        await service.shutdown_event.wait()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error("Service error", error=str(e), exc_info=True)
        sys.exit(1)
    finally:
        await service.stop()


if __name__ == "__main__":
    asyncio.run(main())