# Header Oracle Service

TEE-based header oracle monitoring Ethereum BlockDispatched events and submitting to Sapphire.

## Quick Start

1. Install dependencies:
```bash
poetry install
```

2. Copy configuration:
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. Run the service:
```bash
poetry run header-oracle
```

## Configuration

The service uses environment variables for configuration. See `.env.example` for all available options.

Key configuration sections:
- **Service**: Basic service settings (port, log level, etc.)
- **Ethereum**: Ethereum RPC endpoints and chain configuration
- **Sapphire**: Sapphire network configuration
- **ROFL**: ROFL runtime configuration (production vs local mode)

## Development

### Local Mode

For local development, set `ROFL_MODE=local` in your `.env` file. This will:
- Connect to local Sapphire at `http://localhost:8545`
- Use test mnemonic for transaction signing
- Submit transactions directly via Web3

### ROFL Production Mode

Set `ROFL_MODE=rofl` for production deployment. This will:
- Use ROFL REST API for transaction submission
- Rely on ROFL runtime for authentication and signing
- Submit via `/api/v1/tx` endpoint

## Health Checks

The service provides several health check endpoints:

- `GET /health` - Comprehensive health status
- `GET /health/ready` - Readiness probe (K8s compatible)
- `GET /health/live` - Liveness probe (K8s compatible)
- `GET /metrics` - Basic service metrics

## CLI Options

```bash
poetry run header-oracle --help
```

Options:
- `--debug` - Enable debug mode
- `--log-level` - Set logging level (DEBUG, INFO, WARNING, ERROR)
- `--config-file` - Specify configuration file path

## Architecture

The service follows a domain-driven structure:

- **Core** (`core/`) - Service infrastructure (config, logging, health, main service)
- **Ethereum** (`ethereum/`) - Ethereum blockchain integration (Web3, events, blocks)
- **Sapphire** (`sapphire/`) - Oasis Sapphire and ROFL integration
- **Processing** (`processing/`) - Event processing pipeline with retry and circuit breaker
- **Models** (`models/`) - Data models for events, blocks, and transactions
- **Exceptions** (`exceptions/`) - Custom exception hierarchy
- **Utils** (`utils/`) - General utilities for contracts and ROFL

## Current Status

✅ HO-CORE-001: Service Bootstrap & Configuration - **COMPLETED**
- Poetry project setup
- Configuration management system
- Main service entry point with graceful shutdown  
- Health check endpoints
- Structured logging framework