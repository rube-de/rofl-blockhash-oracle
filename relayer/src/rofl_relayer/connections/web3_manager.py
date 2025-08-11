"""
Web3 connection manager with failover and health monitoring.

This module provides backward compatibility for the refactored connection management system.
It re-exports all the necessary classes and functions from the new modular structure.
"""

# Re-export models
# Re-export chain configurations
from .chain_configs import (
    ETHEREUM_MAINNET,
    ETHEREUM_SEPOLIA,
    OASIS_SAPPHIRE_MAINNET,
    OASIS_SAPPHIRE_TESTNET,
    create_default_manager,
)

# Re-export connection manager
from .connection_pool import Web3ConnectionManager
from .models import ChainConfig, HealthStatus, RPCEndpoint

# Make all exports available
__all__ = [
    "HealthStatus",
    "RPCEndpoint",
    "ChainConfig",
    "Web3ConnectionManager",
    "ETHEREUM_MAINNET",
    "ETHEREUM_SEPOLIA",
    "OASIS_SAPPHIRE_MAINNET",
    "OASIS_SAPPHIRE_TESTNET",
    "create_default_manager",
]
