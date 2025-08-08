"""
Tests for the on-chain state reader module.

This module contains unit tests for the PingReceiverReader class and its
functionality for interacting with the PingReceiver contract.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from web3 import Web3
from eth_utils import to_checksum_address

from rofl_relayer.onchain.state_reader import (
    PingReceiverReader,
    ProcessedPing,
    PingReceivedEvent,
    RPCError,
    create_ping_receiver_reader,
    get_ping_receiver_abi,
    async_retry
)


class TestPingReceiverReader:
    """Test cases for PingReceiverReader class."""
    
    @pytest.fixture
    def mock_web3(self):
        """Create a mock Web3 instance."""
        web3 = Mock(spec=Web3)
        web3.is_connected.return_value = True
        web3.eth = Mock()
        web3.eth.get_block.return_value = {"number": 1000, "timestamp": 1640995200}
        return web3
    
    @pytest.fixture
    def mock_contract(self):
        """Create a mock contract instance."""
        contract = Mock()
        
        # Mock processedPings function
        processed_pings_mock = Mock()
        processed_pings_mock.call.return_value = False
        contract.functions.processedPings.return_value = processed_pings_mock
        
        # Mock lastProcessedBlock function
        last_block_mock = Mock()
        last_block_mock.call.return_value = 500
        contract.functions.lastProcessedBlock.return_value = last_block_mock
        
        # Mock events
        contract.events = Mock()
        contract.events.PingReceived = Mock()
        contract.events.PingProcessed = Mock()
        
        return contract
    
    @pytest.fixture
    def ping_receiver_reader(self, mock_web3, mock_contract):
        """Create a PingReceiverReader instance with mocked dependencies."""
        contract_address = "0x1234567890123456789012345678901234567890"
        contract_abi = get_ping_receiver_abi()
        
        with patch('rofl_relayer.onchain.state_reader.PingReceiverReader.__init__') as mock_init:
            mock_init.return_value = None
            reader = PingReceiverReader.__new__(PingReceiverReader)
            reader.web3 = mock_web3
            reader.contract_address = to_checksum_address(contract_address)
            reader.contract = mock_contract
            reader.max_batch_size = 100
            reader.default_from_block = 0
            
        return reader
    
    @pytest.mark.asyncio
    async def test_is_ping_processed_true(self, ping_receiver_reader):
        """Test checking if a ping is processed (returns True)."""
        # Setup mock to return True
        ping_receiver_reader.contract.functions.processedPings.return_value.call.return_value = True
        
        sender = "0x1111111111111111111111111111111111111111"
        block_number = 100
        
        result = await ping_receiver_reader.is_ping_processed(sender, block_number)
        
        assert result is True
        ping_receiver_reader.contract.functions.processedPings.assert_called_once_with(
            to_checksum_address(sender), block_number
        )
    
    @pytest.mark.asyncio
    async def test_is_ping_processed_false(self, ping_receiver_reader):
        """Test checking if a ping is processed (returns False)."""
        # Setup mock to return False
        ping_receiver_reader.contract.functions.processedPings.return_value.call.return_value = False
        
        sender = "0x2222222222222222222222222222222222222222"
        block_number = 200
        
        result = await ping_receiver_reader.is_ping_processed(sender, block_number)
        
        assert result is False
        ping_receiver_reader.contract.functions.processedPings.assert_called_once_with(
            to_checksum_address(sender), block_number
        )
    
    @pytest.mark.asyncio
    async def test_get_latest_processed_block(self, ping_receiver_reader):
        """Test getting the latest processed block number."""
        # Setup mock to return block number
        ping_receiver_reader.contract.functions.lastProcessedBlock.return_value.call.return_value = 42
        
        result = await ping_receiver_reader.get_latest_processed_block()
        
        assert result == 42
        ping_receiver_reader.contract.functions.lastProcessedBlock.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_batch_check_processed(self, ping_receiver_reader):
        """Test batch checking of processed pings."""
        # Setup mock responses
        def mock_call(sender, block):
            if sender == to_checksum_address("0x1111111111111111111111111111111111111111"):
                return True
            return False
        
        ping_receiver_reader.contract.functions.processedPings.side_effect = lambda s, b: Mock(
            call=Mock(return_value=mock_call(s, b))
        )
        
        ping_checks = [
            ("0x1111111111111111111111111111111111111111", 100),
            ("0x2222222222222222222222222222222222222222", 200),
        ]
        
        with patch.object(ping_receiver_reader, 'is_ping_processed') as mock_check:
            mock_check.side_effect = [True, False]
            
            results = await ping_receiver_reader.batch_check_processed(ping_checks)
        
        expected_key1 = (to_checksum_address("0x1111111111111111111111111111111111111111"), 100)
        expected_key2 = (to_checksum_address("0x2222222222222222222222222222222222222222"), 200)
        
        assert results[expected_key1] is True
        assert results[expected_key2] is False
        assert len(results) == 2
    
    @pytest.mark.asyncio
    async def test_get_ping_received_events(self, ping_receiver_reader):
        """Test fetching PingReceived events."""
        # Mock event data
        mock_events = [
            {
                "args": {
                    "sender": "0x1111111111111111111111111111111111111111",
                },
                "blockNumber": 100,
                "transactionHash": Mock(hex="0xabcd1234"),
                "logIndex": 0,
                "data": b"test_data"
            }
        ]
        
        # Setup mock event filter
        mock_filter = Mock()
        mock_filter.get_all_entries.return_value = mock_events
        ping_receiver_reader.contract.events.PingReceived.create_filter.return_value = mock_filter
        
        # Mock latest block call
        with patch('asyncio.get_event_loop') as mock_loop:
            mock_executor = Mock()
            mock_loop.return_value.run_in_executor = mock_executor
            mock_executor.side_effect = [1000]  # Mock latest block call
            
            events = await ping_receiver_reader.get_ping_received_events(50, 100)
        
        assert len(events) == 1
        assert events[0].sender == to_checksum_address("0x1111111111111111111111111111111111111111")
        assert events[0].block_number == 100
        assert events[0].tx_hash == "0xabcd1234"
        assert events[0].log_index == 0
    
    @pytest.mark.asyncio
    async def test_get_contract_info(self, ping_receiver_reader):
        """Test getting contract information."""
        # Mock latest block
        with patch('asyncio.get_event_loop') as mock_loop:
            mock_executor = Mock()
            mock_loop.return_value.run_in_executor = mock_executor
            mock_executor.return_value = 1000
            
            with patch.object(ping_receiver_reader, 'get_latest_processed_block', return_value=500):
                info = await ping_receiver_reader.get_contract_info()
        
        assert info["address"] == ping_receiver_reader.contract_address
        assert info["latest_block"] == 1000
        assert info["latest_processed_block"] == 500
        assert info["web3_connected"] is True


class TestAsyncRetryDecorator:
    """Test cases for the async retry decorator."""
    
    @pytest.mark.asyncio
    async def test_retry_success_on_first_attempt(self):
        """Test that retry decorator doesn't retry on successful calls."""
        call_count = 0
        
        @async_retry(max_retries=3, base_delay=0.1)
        async def test_func():
            nonlocal call_count
            call_count += 1
            return "success"
        
        result = await test_func()
        
        assert result == "success"
        assert call_count == 1
    
    @pytest.mark.asyncio
    async def test_retry_success_after_failures(self):
        """Test that retry decorator retries on failure and succeeds eventually."""
        call_count = 0
        
        @async_retry(max_retries=3, base_delay=0.01)
        async def test_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Connection failed")
            return "success"
        
        result = await test_func()
        
        assert result == "success"
        assert call_count == 3
    
    @pytest.mark.asyncio
    async def test_retry_max_retries_exceeded(self):
        """Test that retry decorator raises exception after max retries."""
        call_count = 0
        
        @async_retry(max_retries=2, base_delay=0.01)
        async def test_func():
            nonlocal call_count
            call_count += 1
            raise ConnectionError("Connection failed")
        
        with pytest.raises(ConnectionError):
            await test_func()
        
        assert call_count == 3  # Initial call + 2 retries


class TestUtilityFunctions:
    """Test cases for utility functions."""
    
    @pytest.mark.asyncio
    async def test_create_ping_receiver_reader_success(self):
        """Test successful creation of PingReceiverReader."""
        mock_web3 = Mock(spec=Web3)
        mock_web3.is_connected.return_value = True
        contract_address = "0x1234567890123456789012345678901234567890"
        contract_abi = get_ping_receiver_abi()
        
        with patch('rofl_relayer.onchain.state_reader.PingReceiverReader') as mock_reader_class:
            mock_reader = Mock()
            mock_reader.get_contract_info = AsyncMock(return_value={"status": "ok"})
            mock_reader_class.return_value = mock_reader
            
            reader = await create_ping_receiver_reader(mock_web3, contract_address, contract_abi)
            
            assert reader == mock_reader
            mock_reader_class.assert_called_once_with(
                web3=mock_web3,
                contract_address=contract_address,
                contract_abi=contract_abi
            )
    
    def test_get_ping_receiver_abi(self):
        """Test that ABI is returned correctly."""
        abi = get_ping_receiver_abi()
        
        assert isinstance(abi, list)
        assert len(abi) > 0
        
        # Check for required function signatures
        function_names = [item.get("name") for item in abi if item.get("type") == "function"]
        assert "processedPings" in function_names
        assert "lastProcessedBlock" in function_names
        
        # Check for required events
        event_names = [item.get("name") for item in abi if item.get("type") == "event"]
        assert "PingReceived" in event_names
        assert "PingProcessed" in event_names


class TestDataModels:
    """Test cases for Pydantic data models."""
    
    def test_processed_ping_model(self):
        """Test ProcessedPing model validation."""
        ping = ProcessedPing(
            sender="0x1234567890123456789012345678901234567890",
            block_number=100,
            timestamp=1640995200,
            tx_hash="0xabcd1234567890"
        )
        
        assert ping.sender == "0x1234567890123456789012345678901234567890"
        assert ping.block_number == 100
        assert ping.timestamp == 1640995200
        assert ping.tx_hash == "0xabcd1234567890"
    
    def test_ping_received_event_model(self):
        """Test PingReceivedEvent model validation."""
        event = PingReceivedEvent(
            sender="0x1234567890123456789012345678901234567890",
            block_number=100,
            tx_hash="0xabcd1234567890",
            log_index=0,
            timestamp=1640995200,
            data=b"test_data"
        )
        
        assert event.sender == "0x1234567890123456789012345678901234567890"
        assert event.block_number == 100
        assert event.tx_hash == "0xabcd1234567890"
        assert event.log_index == 0
        assert event.timestamp == 1640995200
        assert event.data == b"test_data"
    
    def test_ping_received_event_optional_fields(self):
        """Test PingReceivedEvent with optional fields."""
        event = PingReceivedEvent(
            sender="0x1234567890123456789012345678901234567890",
            block_number=100,
            tx_hash="0xabcd1234567890",
            log_index=0
        )
        
        assert event.timestamp is None
        assert event.data is None


if __name__ == "__main__":
    # Run tests if executed directly
    pytest.main([__file__])