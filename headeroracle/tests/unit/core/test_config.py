"""Unit tests for configuration management."""

import os
import pytest
from headeroracle.core.config import ServiceConfig, EthereumConfig, SapphireConfig


class TestServiceConfig:
    """Test service configuration."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = ServiceConfig()
        
        assert config.name == "header-oracle"
        assert config.version == "1.0.0"
        assert config.debug is False
        assert config.log_level == "INFO"
        assert config.host == "0.0.0.0"
        assert config.port == 8000
    
    def test_env_override(self, monkeypatch):
        """Test environment variable override."""
        monkeypatch.setenv("SERVICE_DEBUG", "true")
        monkeypatch.setenv("SERVICE_LOG_LEVEL", "DEBUG")
        monkeypatch.setenv("SERVICE_PORT", "9000")
        
        config = ServiceConfig()
        
        assert config.debug is True
        assert config.log_level == "DEBUG"
        assert config.port == 9000


class TestEthereumConfig:
    """Test Ethereum configuration."""
    
    def test_default_ethereum_config(self):
        """Test default Ethereum configuration."""
        config = EthereumConfig()
        
        assert len(config.rpc_urls) == 1
        assert config.chain_id == 1
        assert config.confirmation_blocks == 12
        assert config.max_retries == 3


class TestSapphireConfig:
    """Test Sapphire configuration."""
    
    def test_default_sapphire_config(self):
        """Test default Sapphire configuration."""
        config = SapphireConfig()
        
        assert config.rpc_url == "https://sapphire.oasis.io"
        assert config.chain_id == 23294
        assert config.gas_limit == 500000