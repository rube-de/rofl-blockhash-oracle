"""Main orchestrator for the ROFL Relayer Service."""

import asyncio
from typing import Optional

import structlog

from rofl_relayer.config.settings import Settings
from rofl_relayer.connections.web3_manager import Web3ConnectionManager, create_default_manager
from rofl_relayer.onchain.state_reader import PingReceiverReader, create_ping_receiver_reader, get_ping_receiver_abi

logger = structlog.get_logger(__name__)


class RelayerOrchestrator:
    """
    Main orchestrator that coordinates all relayer components.

    Implements the flow:
    Monitor Events → Pending Queue → Wait for Header → Build Proof → Submit
    """

    def __init__(self, settings: Settings):
        """Initialize the orchestrator."""
        self.settings = settings
        self.running = False
        self.tasks: list[asyncio.Task] = []

        # Web3 connection manager
        self.web3_manager: Optional[Web3ConnectionManager] = None
        
        # Components will be initialized in initialize()
        self.event_monitor = None
        self.state_reader_eth: Optional[PingReceiverReader] = None
        self.state_reader_sapphire: Optional[PingReceiverReader] = None
        self.proof_builder = None
        self.tx_submitter = None
        self.cache_manager = None

        # Queues
        self.pending_queue: asyncio.Queue = asyncio.Queue(
            maxsize=settings.relayer.pending_queue_size
        )
        self.processing_queue: asyncio.Queue = asyncio.Queue()

    async def initialize(self) -> None:
        """Initialize all components."""
        logger.info("Initializing relayer components")

        # Validate configuration
        self.settings.validate_config()

        # Initialize Web3 connection manager
        logger.info("Setting up Web3 connections")
        self.web3_manager = await create_default_manager()
        
        # Add custom RPC endpoints from settings
        for i, rpc_url in enumerate(self.settings.ethereum.rpc_urls):
            self.web3_manager.add_endpoint(
                "ethereum",
                rpc_url,
                priority=i + 1  # Priority based on order in config
            )
            logger.info(f"Added Ethereum RPC endpoint: {rpc_url}")
        
        for i, rpc_url in enumerate(self.settings.sapphire.rpc_urls):
            self.web3_manager.add_endpoint(
                "sapphire",
                rpc_url,
                priority=i + 1
            )
            logger.info(f"Added Sapphire RPC endpoint: {rpc_url}")
        
        # Get Web3 instances
        web3_eth = self.web3_manager.get_connection("ethereum")
        web3_sapphire = self.web3_manager.get_connection("sapphire")
        
        # Initialize state readers
        logger.info("Initializing state readers")
        
        # Ethereum state reader (for monitoring Ping events from PingSender)
        if self.settings.contracts.ping_sender:
            self.state_reader_eth = await create_ping_receiver_reader(
                web3=web3_eth,
                contract_address=self.settings.contracts.ping_sender,
                contract_abi=get_ping_receiver_abi()  # Will need PingSender ABI later
            )
            logger.info(f"Initialized Ethereum state reader for PingSender at {self.settings.contracts.ping_sender}")
        
        # Sapphire state reader (for checking processed state on PingReceiver)
        if self.settings.contracts.ping_receiver:
            self.state_reader_sapphire = await create_ping_receiver_reader(
                web3=web3_sapphire,
                contract_address=self.settings.contracts.ping_receiver,
                contract_abi=get_ping_receiver_abi()
            )
            logger.info(f"Initialized Sapphire state reader for PingReceiver at {self.settings.contracts.ping_receiver}")

        # TODO: Initialize remaining components (will be implemented in subsequent tasks)
        # self.event_monitor = EventMonitor(self.settings, web3_eth, self.state_reader_eth)
        # self.proof_builder = ProofBuilder(self.settings)
        # self.tx_submitter = TransactionSubmitter(self.settings, web3_sapphire)
        # self.cache_manager = CacheManager(self.settings)

        # Start health monitoring for Web3 connections
        asyncio.create_task(self.web3_manager.start_health_monitoring())

        # Perform startup recovery
        await self._startup_recovery()

        logger.info("Relayer components initialized successfully")

    async def _startup_recovery(self) -> None:
        """
        Rebuild state from on-chain data on startup.

        Scans recent events, checks processed state, and rebuilds pending queue.
        """
        logger.info("Performing startup recovery")

        # TODO: Implement startup recovery logic
        # 1. Query recent Ping events from Ethereum
        # 2. Check processedPings mapping on PingReceiver
        # 3. Add unprocessed events to pending queue
        # 4. Check header availability for pending events

        logger.info("Startup recovery completed")

    async def run(self) -> None:
        """Run the main orchestrator loop."""
        self.running = True
        logger.info("Starting orchestrator main loop")

        try:
            # Start background tasks
            self.tasks = [
                asyncio.create_task(self._monitor_events()),
                asyncio.create_task(self._check_headers_periodically()),
                asyncio.create_task(self._process_ready_events()),
                asyncio.create_task(self._health_check_server()),
                asyncio.create_task(self._metrics_server()),
            ]

            # Wait for all tasks
            await asyncio.gather(*self.tasks)

        except Exception as e:
            logger.error("Orchestrator error", error=str(e), exc_info=True)
            raise
        finally:
            self.running = False

    async def _monitor_events(self) -> None:
        """Monitor Ethereum for Ping events and add to pending queue."""
        logger.info("Starting event monitor")

        while self.running:
            try:
                # TODO: Implement event monitoring
                # 1. Poll for new blocks
                # 2. Filter for Ping events
                # 3. Validate events
                # 4. Check if already processed
                # 5. Add to pending queue

                await asyncio.sleep(10)  # Poll interval

            except Exception as e:
                logger.error("Event monitoring error", error=str(e))
                await asyncio.sleep(5)  # Error backoff

    async def _check_headers_periodically(self) -> None:
        """Periodically check header availability for pending events."""
        logger.info("Starting header checker")

        check_interval = self.settings.relayer.header_check_interval

        while self.running:
            try:
                # TODO: Implement header checking
                # 1. Get all events from pending queue
                # 2. Batch check header availability on RoflAdapter
                # 3. Move ready events to processing queue
                # 4. Keep unready events in pending queue

                await asyncio.sleep(check_interval)

            except Exception as e:
                logger.error("Header checking error", error=str(e))
                await asyncio.sleep(5)  # Error backoff

    async def _process_ready_events(self) -> None:
        """Process events that have headers available."""
        logger.info("Starting event processor")

        while self.running:
            try:
                # Get event from processing queue
                # event = await self.processing_queue.get()

                # TODO: Implement event processing
                # 1. Build MPT proof
                # 2. Submit proof to PingReceiver
                # 3. Monitor transaction
                # 4. Update cache

                await asyncio.sleep(1)  # Temporary placeholder

            except Exception as e:
                logger.error("Event processing error", error=str(e))
                await asyncio.sleep(5)  # Error backoff

    async def _health_check_server(self) -> None:
        """Run health check HTTP server."""
        if not self.settings.monitoring.health_check_enabled:
            return

        logger.info("Starting health check server", port=self.settings.monitoring.health_check_port)

        # TODO: Implement health check server
        while self.running:
            await asyncio.sleep(60)

    async def _metrics_server(self) -> None:
        """Run Prometheus metrics server."""
        if not self.settings.monitoring.metrics_enabled:
            return

        logger.info("Starting metrics server", port=self.settings.monitoring.metrics_port)

        # TODO: Implement metrics server
        while self.running:
            await asyncio.sleep(60)

    async def shutdown(self) -> None:
        """Shutdown the orchestrator gracefully."""
        logger.info("Shutting down orchestrator")
        self.running = False

        # Cancel all tasks
        for task in self.tasks:
            task.cancel()

        # Wait for tasks to complete
        await asyncio.gather(*self.tasks, return_exceptions=True)

        # Cleanup components
        if self.web3_manager:
            await self.web3_manager.close()
            logger.info("Web3 connections closed")

        logger.info("Orchestrator shutdown complete")
