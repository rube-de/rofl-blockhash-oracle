"""Tests for Web3 connection manager."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from web3 import Web3

from rofl_relayer.connections.web3_manager import (
    ETHEREUM_MAINNET,
    OASIS_SAPPHIRE_TESTNET,
    ChainConfig,
    HealthStatus,
    RPCEndpoint,
    Web3ConnectionManager,
    create_default_manager,
)


class TestRPCEndpoint:
    """Test RPCEndpoint model."""
    
    def test_endpoint_creation(self) -> None:
        """Test creating an RPC endpoint."""
        endpoint = RPCEndpoint(
            url="https://eth.llamarpc.com",
            priority=1,
            timeout=30.0,
            max_retries=3,
        )
        
        assert str(endpoint.url) == "https://eth.llamarpc.com/"
        assert endpoint.priority == 1
        assert endpoint.timeout == 30.0
        assert endpoint.max_retries == 3
        assert endpoint.health_status == HealthStatus.UNKNOWN
        assert endpoint.success_rate == 100.0
        assert endpoint.consecutive_failures == 0
    
    def test_endpoint_url_validation(self) -> None:
        """Test URL validation."""
        # Valid URLs
        RPCEndpoint(url="https://example.com")
        RPCEndpoint(url="http://localhost:8545")
        
        # Invalid URLs
        with pytest.raises(ValueError):
            RPCEndpoint(url="ftp://example.com")
        
        with pytest.raises(ValueError):
            RPCEndpoint(url="ws://example.com")
    
    def test_record_success(self) -> None:
        """Test recording successful requests."""
        endpoint = RPCEndpoint(url="https://example.com")
        
        # Fast response
        endpoint.record_success(500.0)
        assert endpoint.health_status == HealthStatus.HEALTHY
        assert endpoint.total_requests == 1
        assert endpoint.failed_requests == 0
        assert endpoint.consecutive_failures == 0
        assert endpoint.success_rate == 100.0
        
        # Slow response
        endpoint.record_success(3000.0)
        assert endpoint.health_status == HealthStatus.DEGRADED
        assert endpoint.total_requests == 2
        assert endpoint.success_rate == 100.0
        
        # Very slow response
        endpoint.record_success(8000.0)
        assert endpoint.health_status == HealthStatus.UNHEALTHY
        assert endpoint.total_requests == 3
        assert endpoint.success_rate == 100.0
    
    def test_record_failure(self) -> None:
        """Test recording failed requests."""
        endpoint = RPCEndpoint(url="https://example.com")
        
        # First failure
        endpoint.record_failure()
        assert endpoint.health_status == HealthStatus.HEALTHY
        assert endpoint.consecutive_failures == 1
        assert endpoint.success_rate == 0.0
        
        # Second failure
        endpoint.record_failure()
        assert endpoint.health_status == HealthStatus.DEGRADED
        assert endpoint.consecutive_failures == 2
        assert endpoint.success_rate == 0.0
        
        # Multiple failures
        for _ in range(3):
            endpoint.record_failure()
        
        assert endpoint.health_status == HealthStatus.UNHEALTHY
        assert endpoint.consecutive_failures == 5
        assert endpoint.total_requests == 5
        assert endpoint.failed_requests == 5


class TestChainConfig:
    """Test ChainConfig model."""
    
    def test_chain_config_creation(self) -> None:
        """Test creating a chain configuration."""
        config = ChainConfig(
            chain_id=1,
            name="Ethereum Mainnet",
            network_type="mainnet",
            block_time=12.0,
            confirmation_blocks=12,
        )
        
        assert config.chain_id == 1
        assert config.name == "Ethereum Mainnet"
        assert config.network_type == "mainnet"
        assert config.block_time == 12.0
        assert config.confirmation_blocks == 12
        assert config.gas_price_strategy == "medium"
        assert config.native_token == "ETH"
        assert not config.confidential
    
    def test_oasis_sapphire_config(self) -> None:
        """Test Oasis Sapphire configuration."""
        config = ChainConfig(
            chain_id=23295,
            name="Oasis Sapphire Testnet",
            network_type="testnet",
            runtime_id="000000000000000000000000000000000000000000000000a6d1e3ebf60dff6c",
            confidential=True,
            native_token="TEST",
        )
        
        assert config.chain_id == 23295
        assert config.confidential
        assert config.runtime_id is not None
        assert config.native_token == "TEST"
    
    def test_invalid_network_type(self) -> None:
        """Test validation of network type."""
        with pytest.raises(ValueError):
            ChainConfig(
                chain_id=1,
                name="Test",
                network_type="invalid",
            )
    
    def test_invalid_gas_strategy(self) -> None:
        """Test validation of gas price strategy."""
        with pytest.raises(ValueError):
            ChainConfig(
                chain_id=1,
                name="Test",
                network_type="mainnet",
                gas_price_strategy="invalid",
            )


class TestWeb3ConnectionManager:
    """Test Web3ConnectionManager class."""
    
    @pytest.fixture
    async def manager(self) -> Web3ConnectionManager:
        """Create a test connection manager."""
        manager = Web3ConnectionManager(
            health_check_interval=1.0,
            max_concurrent_connections=5,
            default_timeout=10.0,
        )
        await manager.start()
        yield manager
        await manager.stop()
    
    def test_manager_initialization(self) -> None:
        """Test manager initialization."""
        manager = Web3ConnectionManager()
        
        assert manager.health_check_interval == 60.0
        assert manager.max_concurrent_connections == 10
        assert manager.default_timeout == 30.0
        assert len(manager._chain_configs) == 0
        assert len(manager._endpoints) == 0
    
    async def test_add_chain_config(self, manager: Web3ConnectionManager) -> None:
        """Test adding chain configuration."""
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        
        assert "test-chain" in manager._chain_configs
        assert manager._chain_configs["test-chain"] == ETHEREUM_MAINNET
        assert "test-chain" in manager._endpoints
        assert "test-chain" in manager._connection_semaphores
    
    async def test_add_endpoint(self, manager: Web3ConnectionManager) -> None:
        """Test adding RPC endpoints."""
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        
        # Add first endpoint
        manager.add_endpoint("test-chain", "https://eth.llamarpc.com", priority=1)
        
        endpoints = manager._endpoints["test-chain"]
        assert len(endpoints) == 1
        assert str(endpoints[0].url) == "https://eth.llamarpc.com/"
        assert endpoints[0].priority == 1
        
        # Add second endpoint with higher priority (lower number)
        manager.add_endpoint("test-chain", "https://rpc.ankr.com/eth", priority=0)
        
        endpoints = manager._endpoints["test-chain"]
        assert len(endpoints) == 2
        # Should be sorted by priority
        assert endpoints[0].priority == 0
        assert endpoints[1].priority == 1
    
    async def test_get_connection_without_config(self, manager: Web3ConnectionManager) -> None:
        """Test getting connection for unconfigured chain."""
        with pytest.raises(ValueError, match="Chain test-chain not configured"):
            manager.get_connection("test-chain")
    
    async def test_get_connection_without_endpoints(self, manager: Web3ConnectionManager) -> None:
        """Test getting connection without endpoints."""
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        
        with pytest.raises(ValueError, match="No endpoints configured"):
            manager.get_connection("test-chain")
    
    @patch("rofl_relayer.connections.web3_manager.Web3")
    async def test_get_connection_success(self, mock_web3: MagicMock, manager: Web3ConnectionManager) -> None:
        """Test successful connection creation."""
        # Setup
        mock_connection = MagicMock()
        mock_connection.is_connected.return_value = True
        mock_web3.return_value = mock_connection
        
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        manager.add_endpoint("test-chain", "https://eth.llamarpc.com")
        
        # Test
        connection = manager.get_connection("test-chain")
        
        # Verify
        assert connection == mock_connection
        assert "test-chain" in manager._connections
        mock_web3.assert_called_once()
    
    async def test_get_async_connection(self, manager: Web3ConnectionManager) -> None:
        """Test async connection context manager."""
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        
        with pytest.raises(ValueError, match="No endpoints configured"):
            async with manager.get_async_connection("test-chain"):
                pass
    
    async def test_rotate_endpoint(self, manager: Web3ConnectionManager) -> None:
        """Test endpoint rotation."""
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        manager.add_endpoint("test-chain", "https://eth.llamarpc.com", priority=1)
        manager.add_endpoint("test-chain", "https://rpc.ankr.com/eth", priority=2)
        
        # Set second endpoint as healthy
        endpoints = manager._endpoints["test-chain"]
        endpoints[1].health_status = HealthStatus.HEALTHY
        
        # Initially should use first endpoint (priority 1)
        assert manager._active_endpoints.get("test-chain", 0) == 0
        
        # Rotate
        manager.rotate_endpoint("test-chain")
        
        # Should switch to healthy endpoint
        assert manager._active_endpoints["test-chain"] == 1
    
    async def test_rotate_endpoint_single(self, manager: Web3ConnectionManager) -> None:
        """Test endpoint rotation with single endpoint."""
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        manager.add_endpoint("test-chain", "https://eth.llamarpc.com")
        
        # Should not change anything
        original_idx = manager._active_endpoints.get("test-chain", 0)
        manager.rotate_endpoint("test-chain")
        
        assert manager._active_endpoints.get("test-chain", 0) == original_idx
    
    @patch("aiohttp.ClientSession.post")
    async def test_check_endpoint_health_success(self, mock_post: AsyncMock, manager: Web3ConnectionManager) -> None:
        """Test successful health check."""
        # Setup mock response
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json.return_value = {"result": "0x123456"}
        mock_post.return_value.__aenter__.return_value = mock_response
        
        endpoint = RPCEndpoint(url="https://eth.llamarpc.com")
        
        # Test
        status = await manager._check_endpoint_health(endpoint)
        
        # Verify
        assert status == HealthStatus.HEALTHY
        assert endpoint.total_requests == 1
        assert endpoint.failed_requests == 0
        assert endpoint.last_health_check is not None
    
    @patch("aiohttp.ClientSession.post")
    async def test_check_endpoint_health_failure(self, mock_post: AsyncMock, manager: Web3ConnectionManager) -> None:
        """Test failed health check."""
        # Setup mock to raise exception
        mock_post.side_effect = Exception("Connection failed")
        
        endpoint = RPCEndpoint(url="https://eth.llamarpc.com")
        
        # Test
        status = await manager._check_endpoint_health(endpoint)
        
        # Verify
        assert status == HealthStatus.UNHEALTHY
        assert endpoint.total_requests == 1
        assert endpoint.failed_requests == 1
        assert endpoint.last_health_check is not None
    
    async def test_check_health(self, manager: Web3ConnectionManager) -> None:
        """Test health check for all endpoints."""
        manager.add_chain_config("test-chain", ETHEREUM_MAINNET)
        manager.add_endpoint("test-chain", "https://eth.llamarpc.com", priority=1)
        manager.add_endpoint("test-chain", "https://rpc.ankr.com/eth", priority=2)
        
        with patch.object(manager, "_check_endpoint_health", return_value=HealthStatus.HEALTHY) as mock_check:
            health_status = await manager.check_health()
        
        assert "test-chain" in health_status
        chain_health = health_status["test-chain"]
        assert len(chain_health["endpoints"]) == 2
        assert chain_health["active_endpoint"] == 0
        assert mock_check.call_count == 2
    
    async def test_context_manager(self) -> None:
        """Test async context manager functionality."""
        async with Web3ConnectionManager() as manager:
            assert manager._health_monitor_task is not None
            assert manager._health_check_session is not None
        
        # Should be cleaned up
        assert manager._health_monitor_task is None
        assert manager._health_check_session is None


class TestPreConfiguredChains:
    """Test pre-configured chain configurations."""
    
    def test_ethereum_mainnet(self) -> None:
        """Test Ethereum mainnet configuration."""
        config = ETHEREUM_MAINNET
        
        assert config.chain_id == 1
        assert config.name == "Ethereum Mainnet"
        assert config.network_type == "mainnet"
        assert config.block_time == 12.0
        assert config.native_token == "ETH"
        assert not config.confidential
    
    def test_oasis_sapphire_testnet(self) -> None:
        """Test Oasis Sapphire testnet configuration."""
        config = OASIS_SAPPHIRE_TESTNET
        
        assert config.chain_id == 23295
        assert config.name == "Oasis Sapphire Testnet"
        assert config.network_type == "testnet"
        assert config.block_time == 6.0
        assert config.native_token == "TEST"
        assert config.confidential
        assert config.runtime_id is not None


class TestDefaultManager:
    """Test default manager creation."""
    
    async def test_create_default_manager(self) -> None:
        """Test creating manager with default configurations."""
        manager = await create_default_manager()
        
        # Should have common chains configured
        assert "ethereum" in manager._chain_configs
        assert "ethereum-sepolia" in manager._chain_configs
        assert "oasis-sapphire" in manager._chain_configs
        assert "oasis-sapphire-testnet" in manager._chain_configs
        
        # Verify configurations
        eth_config = manager._chain_configs["ethereum"]
        assert eth_config.chain_id == 1
        assert eth_config.name == "Ethereum Mainnet"
        
        sapphire_config = manager._chain_configs["oasis-sapphire-testnet"]
        assert sapphire_config.chain_id == 23295
        assert sapphire_config.confidential
        
        await manager.stop()