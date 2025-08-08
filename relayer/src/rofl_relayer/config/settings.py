"""Configuration settings for the ROFL Relayer Service."""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ChainConfig(BaseSettings):
    """Configuration for a blockchain connection."""

    rpc_urls: List[str] = Field(
        default_factory=list,
        description="List of RPC URLs for failover",
    )
    chain_id: int = Field(description="Chain ID")
    confirmations: int = Field(default=1, description="Number of confirmations required")
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    retry_delay: float = Field(default=1.0, description="Delay between retries in seconds")
    timeout: float = Field(default=30.0, description="RPC timeout in seconds")


class ContractConfig(BaseSettings):
    """Configuration for smart contract addresses."""

    ping_sender: str = Field(description="PingSender contract address on Ethereum")
    ping_receiver: str = Field(description="PingReceiver contract address on Sapphire")
    rofl_adapter: str = Field(description="RoflAdapter contract address on Sapphire")
    hashi_prover: str = Field(description="HashiProver contract address on Sapphire")


class RelayerConfig(BaseSettings):
    """Relayer-specific configuration."""

    private_key: Optional[str] = Field(default=None, description="Private key for signing transactions")
    mnemonic: Optional[str] = Field(default=None, description="Mnemonic for signing transactions")
    account_index: int = Field(default=0, description="Account index for HD wallet")
    
    # Queue settings
    pending_queue_size: int = Field(default=1000, description="Maximum pending queue size")
    header_check_interval: int = Field(default=60, description="Header check interval in seconds")
    
    # Performance settings
    max_concurrent_proofs: int = Field(default=5, description="Maximum concurrent proof generations")
    proof_timeout: int = Field(default=30, description="Proof generation timeout in seconds")
    
    # Gas settings
    gas_limit: int = Field(default=350000, description="Gas limit for transactions")
    gas_price_multiplier: float = Field(default=1.2, description="Gas price multiplier")
    
    # Cache settings
    cache_size: int = Field(default=1000, description="LRU cache size")
    cache_ttl: int = Field(default=3600, description="Cache TTL in seconds")

    @field_validator("private_key", "mnemonic")
    @classmethod
    def validate_credentials(cls, v: Optional[str]) -> Optional[str]:
        """Validate that credentials are provided."""
        if v and v.startswith("0x"):
            return v.lower()
        return v


class MonitoringConfig(BaseSettings):
    """Monitoring and observability configuration."""

    metrics_enabled: bool = Field(default=True, description="Enable Prometheus metrics")
    metrics_port: int = Field(default=9090, description="Prometheus metrics port")
    health_check_enabled: bool = Field(default=True, description="Enable health check endpoint")
    health_check_port: int = Field(default=8080, description="Health check port")
    log_level: str = Field(default="INFO", description="Logging level")
    json_logs: bool = Field(default=True, description="Output logs as JSON")


class Settings(BaseSettings):
    """Main settings class for the ROFL Relayer Service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_nested_delimiter="__",
        extra="ignore",
    )

    # Environment
    environment: str = Field(default="development", description="Environment name")
    
    # Chain configurations
    ethereum: ChainConfig = Field(default_factory=ChainConfig)
    sapphire: ChainConfig = Field(default_factory=ChainConfig)
    
    # Contract addresses
    contracts: ContractConfig = Field(default_factory=ContractConfig)
    
    # Relayer settings
    relayer: RelayerConfig = Field(default_factory=RelayerConfig)
    
    # Monitoring
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)

    @classmethod
    def from_yaml(cls, path: Path) -> "Settings":
        """Load settings from a YAML file."""
        with open(path, "r") as f:
            data = yaml.safe_load(f)
        return cls(**data)

    @classmethod
    def from_env(cls) -> "Settings":
        """Load settings from environment variables."""
        return cls()

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "Settings":
        """
        Load settings from YAML file and/or environment variables.
        
        Environment variables override YAML configuration.
        """
        # Start with defaults
        settings_dict: Dict[str, Any] = {}
        
        # Load from YAML if provided
        if config_path and config_path.exists():
            with open(config_path, "r") as f:
                settings_dict = yaml.safe_load(f) or {}
        
        # Create settings instance (env vars will override)
        return cls(**settings_dict)

    def to_yaml(self, path: Path) -> None:
        """Save settings to a YAML file."""
        with open(path, "w") as f:
            yaml.dump(self.model_dump(), f, default_flow_style=False)

    def validate_config(self) -> None:
        """Validate the configuration."""
        # Check that we have signing credentials
        if not self.relayer.private_key and not self.relayer.mnemonic:
            raise ValueError("Either private_key or mnemonic must be provided")
        
        # Check that we have RPC URLs
        if not self.ethereum.rpc_urls:
            raise ValueError("Ethereum RPC URLs must be provided")
        if not self.sapphire.rpc_urls:
            raise ValueError("Sapphire RPC URLs must be provided")
        
        # Check contract addresses
        if not self.contracts.ping_sender:
            raise ValueError("PingSender contract address must be provided")
        if not self.contracts.ping_receiver:
            raise ValueError("PingReceiver contract address must be provided")
        if not self.contracts.rofl_adapter:
            raise ValueError("RoflAdapter contract address must be provided")