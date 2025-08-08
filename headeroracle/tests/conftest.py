"""Pytest configuration and fixtures."""

import asyncio
import pytest
from unittest.mock import Mock, AsyncMock
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_config():
    """Mock service configuration."""
    from headeroracle.core.config import ServiceConfig
    
    config = ServiceConfig()
    config.debug = True
    config.log_level = "DEBUG"
    return config


@pytest.fixture
def mock_ethereum_client():
    """Mock Ethereum client."""
    client = AsyncMock()
    client.connect = AsyncMock()
    client.disconnect = AsyncMock()
    return client


@pytest.fixture
def mock_sapphire_client():
    """Mock Sapphire client."""
    client = AsyncMock()
    client.connect = AsyncMock()
    client.send_transaction = AsyncMock(return_value="0x123...")
    return client


@pytest.fixture
def sample_block_event():
    """Sample BlockDispatched event."""
    return {
        "blockNumber": 12345678,
        "blockHash": "0xabc123...",
        "transactionHash": "0xdef456...",
        "logIndex": 0,
        "removed": False
    }


@pytest.fixture
def sample_block_header():
    """Sample block header data."""
    return {
        "number": 12345678,
        "hash": "0xabc123...",
        "parentHash": "0x999888...",
        "timestamp": 1700000000,
        "receiptsRoot": "0x111222...",
        "transactionsRoot": "0x333444...",
        "stateRoot": "0x555666..."
    }