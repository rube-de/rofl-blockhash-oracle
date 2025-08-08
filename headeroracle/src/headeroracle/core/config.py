"""Configuration management for Header Oracle service."""

import os
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseConfig(BaseSettings):
    """Database configuration."""
    
    model_config = SettingsConfigDict(
        env_prefix="DB_",
        case_sensitive=False,
    )
    
    url: Optional[str] = None
    pool_size: int = 10
    max_overflow: int = 20


class EthereumConfig(BaseSettings):
    """Ethereum network configuration."""
    
    model_config = SettingsConfigDict(
        env_prefix="ETH_",
        case_sensitive=False,
    )
    
    rpc_urls: List[str] = Field(default_factory=lambda: ["https://ethereum-rpc.publicnode.com"])
    chain_id: int = 1
    confirmation_blocks: int = 12
    block_batch_size: int = 100
    max_retries: int = 3
    retry_delay: float = 1.0
    timeout: float = 30.0


class SapphireConfig(BaseSettings):
    """Sapphire network configuration."""
    
    model_config = SettingsConfigDict(
        env_prefix="SAPPHIRE_",
        case_sensitive=False,
    )
    
    rpc_url: str = "https://sapphire.oasis.io"
    chain_id: int = 23294
    rofl_adapter_address: str = ""
    gas_limit: int = 500000
    max_gas_price: int = 100_000_000_000  # 100 gwei


class RoflConfig(BaseSettings):
    """ROFL runtime configuration."""
    
    model_config = SettingsConfigDict(
        env_prefix="ROFL_",
        case_sensitive=False,
    )
    
    mode: str = "local"  # "rofl" or "local"
    api_url: str = "http://localhost:8080/api/v1"
    timeout: float = 30.0
    
    # Local mode configuration
    local_sapphire_url: str = "http://localhost:8545"
    local_mnemonic: str = "test test test test test test test test test test test junk"


class ServiceConfig(BaseSettings):
    """Main service configuration."""
    
    model_config = SettingsConfigDict(
        env_prefix="SERVICE_",
        case_sensitive=False,
        env_file=".env",
        env_file_encoding="utf-8",
    )
    
    # Service settings
    name: str = "header-oracle"
    version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"
    
    # Server settings
    host: str = "0.0.0.0"
    port: int = 8000
    
    # Processing settings
    event_batch_size: int = 10
    processing_interval: float = 5.0
    max_concurrent_tasks: int = 5
    
    # Health check settings
    health_check_interval: float = 30.0
    
    # Nested configurations
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    ethereum: EthereumConfig = Field(default_factory=EthereumConfig)
    sapphire: SapphireConfig = Field(default_factory=SapphireConfig)
    rofl: RoflConfig = Field(default_factory=RoflConfig)


def load_config() -> ServiceConfig:
    """Load configuration from environment variables and config files."""
    return ServiceConfig()


def get_config() -> ServiceConfig:
    """Get the global configuration instance."""
    if not hasattr(get_config, "_instance"):
        get_config._instance = load_config()
    return get_config._instance