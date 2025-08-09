"""Main entry point for Header Oracle service."""

import asyncio
import signal
import sys

import click
import structlog
import uvloop

from .core import HeaderOracleService, get_config, setup_logging

logger = structlog.get_logger(__name__)


class GracefulShutdown:
    """Handles graceful shutdown of the service."""

    def __init__(self):
        self.shutdown_event = asyncio.Event()
        self._service: HeaderOracleService | None = None

    def set_service(self, service: HeaderOracleService) -> None:
        """Set the service instance for shutdown."""
        self._service = service

    def signal_handler(self, signum: int, frame) -> None:
        """Handle shutdown signals."""
        logger.info("Received shutdown signal", signal=signum)
        self.shutdown_event.set()

    async def wait_for_shutdown(self) -> None:
        """Wait for shutdown signal."""
        await self.shutdown_event.wait()
        logger.info("Shutdown signal received, stopping service...")

        if self._service:
            await self._service.stop()


async def run_service() -> None:
    """Run the header oracle service."""
    config = get_config()

    # Set up graceful shutdown
    shutdown_handler = GracefulShutdown()
    signal.signal(signal.SIGINT, shutdown_handler.signal_handler)
    signal.signal(signal.SIGTERM, shutdown_handler.signal_handler)

    # Create and start service
    service = HeaderOracleService(config)
    shutdown_handler.set_service(service)

    try:
        logger.info(
            "Starting Header Oracle service", version=config.version, debug=config.debug
        )

        # Start service and wait for shutdown
        await asyncio.gather(service.start(), shutdown_handler.wait_for_shutdown())

    except Exception as e:
        logger.exception("Service failed", error=str(e))
        raise

    finally:
        logger.info("Header Oracle service stopped")


@click.command()
@click.option("--debug", is_flag=True, help="Enable debug mode")
@click.option(
    "--log-level",
    default="INFO",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"]),
    help="Set logging level",
)
@click.option(
    "--config-file", type=click.Path(exists=True), help="Configuration file path"
)
def main(debug: bool, log_level: str, config_file: str | None) -> None:
    """Header Oracle - TEE-based blockchain header oracle service."""

    # Override config with CLI options
    config = get_config()

    # TODO: Load config from file if provided
    if config_file:
        logger.debug("Config file provided", path=config_file)
        # TODO: Implement config file loading in future release

    if debug:
        config.debug = debug
        config.log_level = "DEBUG"
    elif log_level:
        config.log_level = log_level

    # Set up logging
    setup_logging(config)

    # Use uvloop for better performance on Unix systems
    if sys.platform != "win32":
        uvloop.install()

    logger.info(
        "Header Oracle starting",
        version=config.version,
        debug=config.debug,
        log_level=config.log_level,
    )

    try:
        asyncio.run(run_service())
    except KeyboardInterrupt:
        logger.info("Service interrupted by user")
    except Exception as e:
        logger.exception("Service failed to start", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
