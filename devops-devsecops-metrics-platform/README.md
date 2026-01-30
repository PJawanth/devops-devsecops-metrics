# DevOps/DevSecOps Metrics Platform

A comprehensive metrics collection and analysis platform for measuring DevOps maturity, security posture, application reliability, and infrastructure health.

## Features

- **DORA Metrics**: Deployment frequency, lead time, change failure rate, time to restore
- **Flow Metrics**: Work in progress, cycle time, throughput, flow efficiency
- **DevSecOps Metrics**: Security score, vulnerability tracking, MTTR by severity, SLA compliance
- **Application Reliability**: Latency (p50/p95/p99), error rate, availability, dependencies
- **Infrastructure Health**: Resource saturation, node/pod health, cost management, security posture
- **SLO/SLI Tracking**: Error budget consumption, burn rate alerting, composite SLIs

## Architecture

```
├── metrics/
│   ├── main.py                    # Entry point and orchestrator
│   ├── requirements.txt           # Python dependencies
│   ├── config/
│   │   ├── defaults.yml          # Default configuration
│   │   └── schema.json           # Configuration validation schema
│   └── src/
│       ├── collectors/           # Data collection modules
│       │   ├── base.py          # Abstract base collector
│       │   ├── github_*.py      # GitHub metrics (commits, PRs, deployments, etc.)
│       │   ├── app/             # Application metrics (APM, logs, SLO/SLI)
│       │   └── infra/           # Infrastructure metrics (AKS, Prometheus, VM)
│       ├── metrics_calc/        # Metrics calculation engines
│       │   ├── dora.py          # DORA metrics calculator
│       │   ├── flow.py          # Flow metrics calculator
│       │   ├── devsecops.py     # Security metrics calculator
│       │   ├── app_reliability.py
│       │   ├── infra_reliability.py
│       │   └── slo.py           # SLO/SLI calculator
│       ├── governance/          # Policy and threshold management
│       │   ├── thresholds.py    # Threshold evaluation
│       │   └── slo_gates.py     # Deployment gates
│       ├── reporting/           # Export formats (JSON, Markdown, CSV)
│       ├── storage/             # Persistence layer
│       └── utils/               # Azure auth, KQL, PromQL clients
├── dashboard/
│   └── data/                    # Dashboard data feeds
├── infra/
│   ├── terraform/               # Azure infrastructure
│   ├── helm/                    # Kubernetes deployment
│   └── manifests/               # Raw K8s manifests
```

## Prerequisites

- Python 3.10+
- Azure subscription with appropriate permissions
- GitHub Personal Access Token with `repo` scope
- (Optional) Prometheus server

## Quick Start

### 1. Clone and Install

```bash
cd devops-devsecops-metrics-platform/metrics
pip install -r requirements.txt
```

### 2. Configure

Copy and edit the configuration file:

```bash
cp config/defaults.yml config/local.yml
```

Edit `config/local.yml` with your settings:

```yaml
github:
  owner: your-org
  repo: your-repo
  token: ${GITHUB_TOKEN}

azure:
  subscription_id: your-subscription-id
  resource_group: your-resource-group
  log_analytics_workspace: your-workspace
```

### 3. Set Environment Variables

```bash
export GITHUB_TOKEN=ghp_xxxxxxxxxxxx
export AZURE_SUBSCRIPTION_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
```

### 4. Run

```bash
# Single collection run
python main.py --config config/local.yml --once

# Continuous collection (every 5 minutes)
python main.py --config config/local.yml
```

## Configuration Reference

See [config/schema.json](metrics/config/schema.json) for the complete configuration schema.

### Key Settings

| Setting | Description | Default |
|---------|-------------|---------|
| `collection.interval_seconds` | Time between collections | 300 |
| `collection.lookback_days` | Days of history to analyze | 30 |
| `thresholds.dora.deployment_frequency.elite` | Elite threshold (per week) | 7 |
| `slo.availability.target` | Availability SLO target | 99.9% |

## Deployment

### Kubernetes (Helm)

```bash
cd infra/helm
helm dependency update
helm install devops-metrics . \
  --namespace devops-metrics \
  --create-namespace \
  --set metricsConfig.github.owner=your-org \
  --set metricsConfig.github.repo=your-repo \
  --set metricsConfig.azure.subscriptionId=xxxx
```

### Kubernetes (Manifests)

```bash
# Edit configmap.yaml with your values
kubectl apply -f infra/manifests/configmap.yaml
kubectl apply -f infra/manifests/deployment.yaml
kubectl apply -f infra/manifests/service.yaml
```

### Terraform (Azure Infrastructure)

```bash
cd infra/terraform
terraform init
terraform plan -var="project_name=devops-metrics"
terraform apply
```

## Metrics Output

### DORA Metrics

```json
{
  "deployment_frequency": {
    "value": 4.2,
    "performance_level": "elite"
  },
  "lead_time": {
    "value": 18.5,
    "unit": "hours",
    "performance_level": "elite"
  }
}
```

### Security Score

```json
{
  "overall_score": 85,
  "grade": "B+",
  "vulnerabilities": {
    "critical": 0,
    "high": 2,
    "medium": 5
  }
}
```

## API Endpoints

When running in server mode:

| Endpoint | Description |
|----------|-------------|
| `GET /health` | Health check |
| `GET /ready` | Readiness check |
| `GET /metrics` | Prometheus metrics |
| `GET /api/v1/dora` | DORA metrics |
| `GET /api/v1/security` | Security metrics |
| `GET /api/v1/slo` | SLO status |

## Development

### Running Tests

```bash
pytest tests/ -v
```

### Code Formatting

```bash
black metrics/
isort metrics/
```

### Type Checking

```bash
mypy metrics/
```

## License

MIT License - see [LICENSE](LICENSE) for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Support

For issues and feature requests, please use the GitHub issue tracker.
