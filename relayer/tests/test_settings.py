"""Tests for configuration settings."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from rofl_relayer.config.settings import ChainConfig, ContractConfig, RelayerConfig, Settings


def test_chain_config_defaults():
    """Test ChainConfig default values."""
    config = ChainConfig(chain_id=1)
    assert config.chain_id == 1
    assert config.confirmations == 1
    assert config.max_retries == 3
    assert config.retry_delay == 1.0
    assert config.timeout == 30.0


def test_relayer_config_validation():
    """Test RelayerConfig validation."""
    # Test with private key
    config = RelayerConfig(private_key="0xabcd1234")
    assert config.private_key == "0xabcd1234"
    
    # Test with mnemonic
    config = RelayerConfig(mnemonic="test test test test test test test test test test test junk")
    assert config.mnemonic == "test test test test test test test test test test test junk"
    
    # Test default values
    assert config.account_index == 0
    assert config.gas_limit == 350000
    assert config.cache_size == 1000


def test_settings_validation():
    """Test Settings validation."""
    settings = Settings(
        ethereum=ChainConfig(chain_id=1, rpc_urls=["http://localhost:8545"]),
        sapphire=ChainConfig(chain_id=23295, rpc_urls=["http://localhost:8546"]),
        contracts=ContractConfig(
            ping_sender="0x1234",
            ping_receiver="0x5678",
            rofl_adapter="0x9abc",
            hashi_prover="0xdef0"
        ),
        relayer=RelayerConfig(private_key="0xtest")
    )
    
    # Should not raise
    settings.validate_config()


def test_settings_validation_missing_credentials():
    """Test Settings validation with missing credentials."""
    settings = Settings(
        ethereum=ChainConfig(chain_id=1, rpc_urls=["http://localhost:8545"]),
        sapphire=ChainConfig(chain_id=23295, rpc_urls=["http://localhost:8546"]),
        contracts=ContractConfig(
            ping_sender="0x1234",
            ping_receiver="0x5678",
            rofl_adapter="0x9abc",
            hashi_prover="0xdef0"
        ),
        relayer=RelayerConfig()  # No credentials
    )
    
    with pytest.raises(ValueError, match="private_key or mnemonic"):
        settings.validate_config()


def test_settings_from_yaml(tmp_path):
    """Test loading settings from YAML."""
    config_data = {
        "environment": "test",
        "ethereum": {
            "chain_id": 1,
            "rpc_urls": ["http://localhost:8545"]
        },
        "sapphire": {
            "chain_id": 23295,
            "rpc_urls": ["http://localhost:8546"]
        },
        "contracts": {
            "ping_sender": "0x1234",
            "ping_receiver": "0x5678",
            "rofl_adapter": "0x9abc",
            "hashi_prover": "0xdef0"
        },
        "relayer": {
            "private_key": "0xtest"
        }
    }
    
    config_file = tmp_path / "config.yaml"
    with open(config_file, "w") as f:
        yaml.dump(config_data, f)
    
    settings = Settings.from_yaml(config_file)
    assert settings.environment == "test"
    assert settings.ethereum.chain_id == 1
    assert settings.contracts.ping_sender == "0x1234"


def test_settings_env_override():
    """Test environment variable override."""
    env_vars = {
        "ENVIRONMENT": "production",
        "ETHEREUM__CHAIN_ID": "5",
        "RELAYER__GAS_LIMIT": "500000"
    }
    
    with patch.dict(os.environ, env_vars):
        settings = Settings()
        assert settings.environment == "production"
        # Note: env parsing for nested objects requires proper setup