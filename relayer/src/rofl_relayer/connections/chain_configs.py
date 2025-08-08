"""
Pre-configured chain configurations for common networks.

This module provides ready-to-use chain configurations for popular
blockchain networks including Ethereum and Oasis Sapphire.
"""

from .models import ChainConfig
from .connection_pool import Web3ConnectionManager


# Pre-configured chain configurations for common networks
ETHEREUM_MAINNET = ChainConfig(
    chain_id=1,
    name="Ethereum Mainnet",
    network_type="mainnet",
    block_time=12.0,
    confirmation_blocks=12,
    max_gas_price=100_000_000_000,  # 100 gwei
    native_token="ETH",
)

ETHEREUM_SEPOLIA = ChainConfig(
    chain_id=11155111,
    name="Ethereum Sepolia",
    network_type="testnet",
    block_time=12.0,
    confirmation_blocks=3,
    max_gas_price=20_000_000_000,  # 20 gwei
    native_token="ETH",
)

OASIS_SAPPHIRE_MAINNET = ChainConfig(
    chain_id=23294,
    name="Oasis Sapphire Mainnet",
    network_type="mainnet",
    block_time=6.0,
    confirmation_blocks=12,
    max_gas_price=100_000_000_000,  # 100 gwei
    native_token="ROSE",
    runtime_id="000000000000000000000000000000000000000000000000f80306c9858e7279",
    confidential=True,
)

OASIS_SAPPHIRE_TESTNET = ChainConfig(
    chain_id=23295,
    name="Oasis Sapphire Testnet",
    network_type="testnet",
    block_time=6.0,
    confirmation_blocks=6,
    max_gas_price=20_000_000_000,  # 20 gwei
    native_token="TEST",
    runtime_id="000000000000000000000000000000000000000000000000a6d1e3ebf60dff6c",
    confidential=True,
)


async def create_default_manager() -> Web3ConnectionManager:
    """
    Create a Web3ConnectionManager with default configurations for common networks.
    
    Returns:
        Configured Web3ConnectionManager instance
    """
    manager = Web3ConnectionManager()
    
    # Add common chain configurations
    manager.add_chain_config("ethereum", ETHEREUM_MAINNET)
    manager.add_chain_config("ethereum-sepolia", ETHEREUM_SEPOLIA)
    manager.add_chain_config("oasis-sapphire", OASIS_SAPPHIRE_MAINNET)
    manager.add_chain_config("oasis-sapphire-testnet", OASIS_SAPPHIRE_TESTNET)
    
    return manager