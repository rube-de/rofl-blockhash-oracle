# ROFL Blockhash Oracle Relayer

TEE-based relayer service that monitors Ping events on Ethereum, builds Merkle-Patricia-Trie proofs, and submits them to the PingReceiver contract on Oasis Sapphire.

## Overview

The relayer implements the following flow:
1. **Monitor Events**: Watch for Ping events on Ethereum
2. **Pending Queue**: Queue events while waiting for block headers
3. **Header Verification**: Check header availability on Sapphire
4. **Proof Building**: Generate MPT proofs for receipt inclusion
5. **Transaction Submission**: Submit proofs to PingReceiver contract

## Features

- **Stateless Operation**: Uses on-chain state as source of truth
- **Automatic Recovery**: Rebuilds state from on-chain data on startup
- **Queue Management**: Pending queue for events awaiting headers
- **High Performance**: Concurrent proof generation, < 30s end-to-end latency
- **Gas Optimized**: Target gas consumption ≤ 350,000
- **Production Ready**: Health checks, metrics, structured logging

## Installation

### Prerequisites

- Python 3.11+
- Poetry for dependency management
- Access to Ethereum and Oasis Sapphire RPC endpoints

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd relayer
```

2. Install Poetry:
```bash
curl -sSL https://install.python-poetry.org | python3 -
```

3. Install dependencies:
```bash
poetry install
```

4. Configure the service:
```bash
cp config.yaml.example config.yaml
cp .env.example .env
# Edit config.yaml and .env with your settings
```

## Configuration

The relayer can be configured through:
- `config.yaml` - Main configuration file
- `.env` - Environment variables (override config.yaml)
- Command-line arguments

See `config.yaml.example` for all available options.

## Usage

### Running Locally

```bash
# Run with Poetry
poetry run python -m rofl_relayer

# Or use Make
make run

# Run with specific config
poetry run python -m rofl_relayer --config config.yaml
```

### Docker

```bash
# Build image
docker build -t rofl-relayer:latest .

# Run container
docker run --env-file .env rofl-relayer:latest
```

### Development

```bash
# Install dev dependencies
make dev

# Run tests
make test

# Lint code
make lint

# Format code
make format

# Run all checks
make check
```

## Architecture

```
src/
├── main.py              # Entry point
├── config/              # Configuration management
│   └── settings.py      # Settings with Pydantic
├── relayer/             # Core relayer logic
│   ├── orchestrator.py  # Main orchestration
│   ├── monitor.py       # Event monitoring
│   ├── state.py         # State management
│   ├── proof.py         # MPT proof building
│   └── submitter.py     # Transaction submission
└── utils/               # Utilities
    ├── logging.py       # Structured logging
    └── metrics.py       # Prometheus metrics
```

## Monitoring

### Health Check
- Endpoint: `http://localhost:8080/health`
- Returns service status and queue metrics

### Metrics
- Endpoint: `http://localhost:9090/metrics`
- Prometheus-compatible metrics for monitoring

### Logging
- Structured JSON logging with correlation IDs
- Configurable log levels
- Performance metrics for all operations

## Performance Targets

- **End-to-end Latency**: < 30 seconds
- **Gas Consumption**: ≤ 350,000
- **Service Uptime**: 99.5%
- **MPT Proof Generation**: < 5 seconds

## Testing

```bash
# Run unit tests
poetry run pytest

# Run with coverage
poetry run pytest --cov=src --cov-report=html

# Run integration tests
poetry run pytest tests/integration -v
```

## Deployment

See [deployment guide](docs/deployment.md) for production deployment instructions.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Run `make check`
6. Submit a pull request

## License

[License details]