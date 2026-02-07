# BlockShareCloud - Production-Ready Hybrid Blockchain & Cloud Storage

[![Tests](https://github.com/Shsrma/ASproject_hybrid/workflows/Tests/badge.svg)](https://github.com/Shsrma/ASproject_hybrid/actions)
[![Lint](https://github.com/Shsrma/ASproject_hybrid/workflows/Lint/badge.svg)](https://github.com/Shsrma/ASproject_hybrid/actions)
[![Security](https://github.com/Shsrma/ASproject_hybrid/workflows/Security/badge.svg)](https://github.com/Shsrma/ASproject_hybrid/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **Decentralized file storage** combining IPFS (InterPlanetary File System), blockchain metadata, and hybrid Python/Java microservices architecture.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [Development](#development)
- [Testing](#testing)
- [Deployment](#deployment)
- [Blockchain Setup](#blockchain-setup)
- [API Reference](#api-reference)
- [Security](#security)
- [Contributing](#contributing)
- [License](#license)

## 🎯 Overview

BlockShareCloud is a production-ready hybrid application that provides:

- **Decentralized Storage**: Files stored on IPFS network (content-addressed, distributed)
- **Immutable Audit Trail**: Blockchain records all file metadata (filename, hash, size, timestamp)
- **Hybrid Architecture**: Python Flask API + Java microservices
- **Production Features**: Docker support, CI/CD, comprehensive testing, security hardening

### Use Cases

- Document storage with tamper-proof audit logs
- Secure file sharing with blockchain verification
- Decentralized content delivery
- Immutable record keeping

## ✨ Features

### Core Features

✅ **File Upload/Download**
- Secure file upload to IPFS
- Resume support for large files
- Hash validation (SHA-256)
- File type and size validation
- Original filename preservation

✅ **Blockchain Integration**
- Immutable metadata storage
- Chain validation and integrity checks
- File lookup by IPFS hash
- Genesis block initialization

✅ **Security**
- Input validation (filenames, extensions, sizes)
- No hardcoded secrets (environment-based config)
- CORS protection
- Secure error handling
- Dependency vulnerability scanning

✅ **Production Ready**
- Docker & Docker Compose support
- CI/CD pipelines (GitHub Actions)
- Comprehensive test coverage (80%+)
- Code quality tools (linting, formatting, type checking)
- Health checks and monitoring
- Structured logging

✅ **Developer Experience**
- Clear project structure
- Comprehensive documentation
- Makefile for common tasks
- Hot reload in development
- Test fixtures and mocks

## 🏗️ Architecture

### System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    CLIENT / BROWSER                         │
└───────────────────────┬─────────────────────────────────────┘
                        │ HTTPS
                        ▼
┌─────────────────────────────────────────────────────────────┐
│         NGINX REVERSE PROXY (Port 80/443)                   │
│      Load Balancing, SSL Termination, Caching              │
└───────────────────────┬─────────────────────────────────────┘
                        │ Internal Network
        ┌───────────────┴───────────────┐
        ▼                               ▼
┌───────────────────┐          ┌──────────────────┐
│   FLASK API       │          │  JAVA SERVICE    │
│   (Port 5000)     │          │  (Port 9000)     │
│                   │          │                  │
│ • Upload/Download │          │ • Verification  │
│ • Blockchain      │          │ • Timezone      │
│ • IPFS Client     │          │ • Translation   │
└───────────────────┘          └──────────────────┘
        │    ▲
        │    │
        ▼    └──────────────────────┐
┌──────────────┐         ┌────────────────┐
│ IPFS Node    │         │ Blockchain     │
│ (Port 5001)  │         │ (File/JSON)    │
└──────────────┘         └────────────────┘
```

### Component Details

**Flask API (Python)**
- Main application server
- File upload/download endpoints
- Blockchain operations
- IPFS client integration
- Request validation

**Java Microservice**
- Blockchain verification
- Timezone handling
- Translation services
- Stateless HTTP handlers

**IPFS Node**
- Distributed file storage
- Content-addressed storage (CID)
- Network distribution

**Blockchain**
- Metadata persistence
- Immutable audit trail
- Chain validation

### Data Flow

**Upload Flow:**
1. Client uploads file → Flask validates
2. File saved temporarily → Uploaded to IPFS
3. IPFS returns hash (CID) → Recorded in blockchain
4. Optional Java verification → Return hash to client

**Download Flow:**
1. Client requests file by hash → Validate hash format
2. Lookup in blockchain → Get original filename
3. Download from IPFS → Rename to original
4. Return file to client

## 🚀 Quick Start

### Docker (Recommended)

```bash
# Clone repository
git clone https://github.com/Shsrma/ASproject_hybrid.git
cd ASproject_hybrid

# Copy environment template
cp .env.example .env
# Edit .env with your settings

# Start all services
docker-compose up -d

# Check status
docker-compose ps
docker-compose logs -f
```

**Services:**
- Flask API: http://localhost:5000
- Java Service: http://localhost:9000
- IPFS: http://localhost:5001
- Nginx: http://localhost:80

### Local Development

```bash
# Setup Python environment
make setup

# Install IPFS (if not using Docker)
# See: https://docs.ipfs.io/install/

# Start services
make dev              # Flask API
make java-run        # Java service (separate terminal)

# Or use Docker for IPFS only
docker run -d -p 5001:5001 -p 8080:8080 ipfs/go-ipfs:latest
```

## 📦 Installation

### Prerequisites

- **Python**: 3.9+ (3.11 recommended)
- **Java**: JDK 11+
- **Maven**: 3.6+ (for Java build)
- **Docker**: 20.10+ (optional, for containerized deployment)
- **IPFS**: Latest (or use Docker image)

### Step-by-Step Installation

#### 1. Clone Repository

```bash
git clone https://github.com/Shsrma/ASproject_hybrid.git
cd ASproject_hybrid
```

#### 2. Python Backend Setup

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Linux/Mac)
source venv/bin/activate

# Install dependencies
pip install -r python/requirements.txt
pip install -r python/requirements-dev.txt  # For development
```

#### 3. Java Microservice Setup

```bash
cd java
mvn clean install
cd ..
```

#### 4. IPFS Setup

**Option A: Docker (Recommended)**
```bash
docker run -d --name ipfs-node \
  -p 5001:5001 -p 8080:8080 \
  -v ipfs-data:/data/ipfs \
  ipfs/go-ipfs:latest
```

**Option B: Local Installation**
```bash
# Download from https://dist.ipfs.io/#go-ipfs
# Extract and add to PATH
ipfs init
ipfs daemon
```

#### 5. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your settings
# See Configuration section below
```

#### 6. Verify Installation

```bash
# Run tests
make test

# Start development server
make dev

# In another terminal, test health endpoint
curl http://localhost:5000/health
```

## ⚙️ Configuration

### Environment Variables

Create a `.env` file in the project root (use `.env.example` as template):

```bash
# Flask Configuration
FLASK_ENV=development                    # development | production | testing
SECRET_KEY=your-secret-key-here         # Generate with: python -c "import secrets; print(secrets.token_hex(32))"
DEBUG=true                               # true | false

# File Storage
UPLOAD_FOLDER=uploads                    # Upload directory path
DOWNLOAD_FOLDER=downloads                # Download directory path
MAX_FILE_SIZE=104857600                  # 100MB in bytes

# IPFS Configuration
IPFS_HOST=http://127.0.0.1:5001         # IPFS API endpoint
IPFS_TIMEOUT=30                          # Request timeout (seconds)

# Java Service
JAVA_API_URL=http://127.0.0.1:9000      # Java microservice URL
JAVA_API_TIMEOUT=5                       # Request timeout (seconds)

# Blockchain
BLOCKCHAIN_PERSISTENCE=file              # memory | file
BLOCKCHAIN_DB_PATH=blockchain.json      # Path to blockchain JSON file

# Security
ALLOWED_ORIGINS=http://localhost:5000,http://localhost:3000  # CORS allowed origins (comma-separated)
RATE_LIMIT_ENABLED=true                  # Enable rate limiting
RATE_LIMIT_UPLOADS=10/minute            # Upload rate limit

# Logging
LOG_LEVEL=INFO                           # DEBUG | INFO | WARNING | ERROR
LOG_DIR=logs                             # Log directory path
```

### Production Configuration

For production, set:

```bash
FLASK_ENV=production
DEBUG=false
SECRET_KEY=<strong-random-key>
BLOCKCHAIN_PERSISTENCE=file
BLOCKCHAIN_DB_PATH=/var/lib/blocksharecloud/blockchain.json
LOG_LEVEL=INFO
```

### IPFS Configuration

**Local IPFS:**
```bash
IPFS_HOST=http://127.0.0.1:5001
```

**Remote IPFS (Infura/Pinata):**
```bash
IPFS_HOST=https://ipfs.infura.io:5001
# Add API key if required
```

## 📖 Usage

### API Endpoints

#### Upload File

```bash
curl -X POST http://localhost:5000/upload \
  -F "file=@document.pdf"
```

**Response:**
```json
{
  "message": "File uploaded successfully",
  "ipfs_hash": "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ",
  "filename": "document.pdf",
  "file_size": 12345,
  "verification": {
    "verified": true,
    "timestamp": "2024-01-15T10:30:00Z"
  }
}
```

#### Download File

```bash
curl http://localhost:5000/download/QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ \
  -o document.pdf
```

#### Health Check

```bash
curl http://localhost:5000/health
```

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "services": {
    "ipfs": "connected",
    "blockchain": "valid",
    "java": "available"
  }
}
```

#### Blockchain Status

```bash
curl http://localhost:5000/status
```

**Response:**
```json
{
  "status": "ok",
  "blockchain": {
    "blocks": 42,
    "valid": true,
    "last_block_hash": "abc123..."
  }
}
```

### Python Client Example

```python
import requests

# Upload file
with open('document.pdf', 'rb') as f:
    response = requests.post(
        'http://localhost:5000/upload',
        files={'file': f}
    )
    data = response.json()
    ipfs_hash = data['ipfs_hash']
    print(f"Uploaded: {ipfs_hash}")

# Download file
response = requests.get(f'http://localhost:5000/download/{ipfs_hash}')
with open('downloaded.pdf', 'wb') as f:
    f.write(response.content)
```

### JavaScript/TypeScript Example

```typescript
// Upload file
const formData = new FormData();
formData.append('file', fileInput.files[0]);

const response = await fetch('http://localhost:5000/upload', {
  method: 'POST',
  body: formData
});

const data = await response.json();
const ipfsHash = data.ipfs_hash;

// Download file
const downloadResponse = await fetch(
  `http://localhost:5000/download/${ipfsHash}`
);
const blob = await downloadResponse.blob();
const url = URL.createObjectURL(blob);
// Use URL for download
```

## 🛠️ Development

### Project Structure

```
ASproject_hybrid/
├── python/                      # Python Flask backend
│   ├── blocksharecloud/         # Main package
│   │   ├── core/               # Core functionality
│   │   │   ├── blockchain.py   # Blockchain implementation
│   │   │   └── ipfs_client.py  # IPFS client
│   │   ├── routes/             # API endpoints
│   │   │   ├── files.py        # Upload/download
│   │   │   ├── health.py       # Health checks
│   │   │   └── api.py          # Other endpoints
│   │   ├── services/           # Business logic
│   │   │   ├── validators.py   # Input validation
│   │   │   └── java_bridge.py  # Java service bridge
│   │   ├── app.py              # Application factory
│   │   ├── config.py           # Configuration
│   │   └── logger.py            # Logging setup
│   ├── tests/                  # Test suite
│   │   ├── unit/               # Unit tests
│   │   ├── integration/        # Integration tests
│   │   └── e2e/                # End-to-end tests
│   ├── requirements.txt        # Production dependencies
│   ├── requirements-dev.txt    # Development dependencies
│   └── Dockerfile              # Docker image
├── java/                        # Java microservice
│   ├── src/main/java/          # Source code
│   │   └── com/blocksharecloud/
│   │       ├── Main.java       # Entry point
│   │       ├── handler/        # HTTP handlers
│   │       └── service/        # Business logic
│   ├── pom.xml                 # Maven configuration
│   └── Dockerfile              # Docker image
├── frontend/                    # Frontend (if applicable)
├── docs/                        # Documentation
│   ├── ARCHITECTURE.md         # System architecture
│   ├── DEPLOYMENT.md           # Deployment guide
│   └── API.md                  # API reference
├── .github/workflows/          # CI/CD pipelines
│   ├── test.yml                # Test workflow
│   ├── lint.yml                # Lint workflow
│   ├── security.yml            # Security scan
│   └── deploy.yml              # Deployment workflow
├── docker-compose.yml          # Docker Compose config
├── Makefile                    # Development commands
├── .env.example                # Environment template
└── README.md                   # This file
```

### Development Commands

```bash
# Setup
make setup              # Create venv and install dependencies
make install            # Install dependencies

# Code Quality
make lint               # Run linters (flake8, pylint, mypy)
make format             # Format code (black, isort)
make format-check       # Check formatting without changes

# Testing
make test               # Run all tests with coverage
make test-unit          # Run unit tests only
make test-int           # Run integration tests only
make test-fast          # Run tests without coverage

# Running
make dev                # Run Flask in development mode
make run                # Run Flask with Gunicorn (production-like)
make java-build         # Build Java microservice
make java-run           # Run Java microservice

# Docker
make docker-build       # Build Docker images
make docker-up          # Start Docker containers
make docker-down        # Stop Docker containers
make docker-logs        # View Docker logs

# Cleanup
make clean              # Clean build artifacts
make clean-all          # Clean everything including venv
```

### Code Style

- **Python**: Black formatting, flake8 linting, mypy type checking
- **Java**: Maven formatting (Spotless)
- **Commit Messages**: Conventional Commits format

## 🧪 Testing

### Running Tests

```bash
# All tests with coverage
make test

# Unit tests only
make test-unit

# Integration tests
make test-int

# Fast tests (no coverage)
make test-fast
```

### Test Coverage

Target: **80%+ coverage**

View coverage report:
```bash
# HTML report
open python/htmlcov/index.html

# Terminal report
make test
```

### Writing Tests

**Unit Test Example:**
```python
# python/tests/unit/test_validators.py
def test_validate_filename():
    result = FileValidator.validate_filename("test.pdf")
    assert result == "test.pdf"
    
    with pytest.raises(ValidationError):
        FileValidator.validate_filename("test.exe")
```

**Integration Test Example:**
```python
# python/tests/integration/test_upload.py
def test_upload_flow(client, mock_ipfs):
    response = client.post('/upload', data={
        'file': (io.BytesIO(b'test content'), 'test.txt')
    })
    assert response.status_code == 201
    assert 'ipfs_hash' in response.json
```

## 🚢 Deployment

### Docker Deployment

**Build and Run:**
```bash
docker-compose up -d
```

**View Logs:**
```bash
docker-compose logs -f flask-app
```

**Stop Services:**
```bash
docker-compose down
```

### Cloud Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for detailed deployment guides:

- **AWS**: EC2, ECS, Lambda
- **Google Cloud**: Cloud Run, GKE
- **Azure**: Container Instances, AKS
- **Heroku**: Platform-as-a-Service
- **Railway**: Simple container deployment
- **Vercel**: Serverless functions

### Production Checklist

- [ ] Set `FLASK_ENV=production`
- [ ] Generate strong `SECRET_KEY`
- [ ] Configure `BLOCKCHAIN_DB_PATH` to persistent storage
- [ ] Set up IPFS node (local or remote)
- [ ] Configure HTTPS/TLS (via Nginx or cloud provider)
- [ ] Enable rate limiting
- [ ] Set up monitoring and logging
- [ ] Configure backup for blockchain data
- [ ] Run security scans (`make lint` includes security checks)
- [ ] Test health endpoints
- [ ] Set up CI/CD pipelines

## ⛓️ Blockchain Setup

### How Blockchain Works

BlockShareCloud uses a **custom blockchain** for metadata storage:

1. **Genesis Block**: Created on first run
2. **File Blocks**: Each upload creates a new block with:
   - File metadata (name, size, IPFS hash)
   - Timestamp
   - Link to previous block
   - SHA-256 hash

3. **Validation**: Chain integrity verified on:
   - Startup
   - After each block creation
   - On download requests

### Blockchain Storage

**Memory Mode** (Development):
```bash
BLOCKCHAIN_PERSISTENCE=memory
```
- Fast, no persistence
- Lost on restart

**File Mode** (Production):
```bash
BLOCKCHAIN_PERSISTENCE=file
BLOCKCHAIN_DB_PATH=/var/lib/blocksharecloud/blockchain.json
```
- Persistent JSON file
- Survives restarts
- **Backup recommended!**

### Blockchain Operations

**View Blockchain:**
```python
from blocksharecloud.core.blockchain import Blockchain

blockchain = Blockchain("blockchain.json")
print(f"Blocks: {len(blockchain.chain)}")
print(f"Valid: {blockchain.is_valid()}")
```

**Query by IPFS Hash:**
```python
block = blockchain.get_block_by_ipfs_hash("QmHash...")
if block:
    print(f"Filename: {block.data['file_name']}")
```

### Blockchain Backup

**Manual Backup:**
```bash
cp blockchain.json blockchain.json.backup
```

**Automated Backup** (cron):
```bash
# Daily backup at 2 AM
0 2 * * * cp /var/lib/blocksharecloud/blockchain.json /backup/blockchain-$(date +\%Y\%m\%d).json
```

### Future: Ethereum Integration

For production use, consider migrating to Ethereum:

1. Deploy smart contract for metadata
2. Use IPFS hash as contract data
3. Benefit from network consensus
4. Immutable on public blockchain

## 📚 API Reference

### Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/upload` | Upload file to IPFS | No |
| GET | `/download/<hash>` | Download file by IPFS hash | No |
| GET | `/health` | Health check | No |
| GET | `/status` | Blockchain status | No |

### Request/Response Examples

See [docs/API.md](docs/API.md) for detailed API documentation.

## 🔐 Security

### Security Features

- ✅ Input validation (filenames, sizes, types)
- ✅ No hardcoded secrets
- ✅ Environment-based configuration
- ✅ CORS protection
- ✅ Secure error handling (no stack traces in production)
- ✅ Dependency scanning (safety, bandit)
- ✅ Rate limiting support

### Security Best Practices

1. **Secrets Management**
   - Never commit `.env` files
   - Use strong `SECRET_KEY` (32+ characters)
   - Rotate keys regularly

2. **File Upload Security**
   - Whitelist allowed extensions
   - Validate file size
   - Sanitize filenames
   - Scan for malware (add antivirus integration)

3. **Network Security**
   - Use HTTPS in production
   - Configure CORS properly
   - Enable rate limiting
   - Use firewall rules

4. **Dependencies**
   - Regularly update dependencies
   - Run `safety check` weekly
   - Monitor security advisories

### Security Scanning

```bash
# Run security checks
make lint  # Includes bandit and safety

# Or manually
bandit -r python/blocksharecloud
safety check --file python/requirements.txt
```

## 🤝 Contributing

We welcome contributions! Please follow these steps:

1. **Fork** the repository
2. **Create** a feature branch: `git checkout -b feature/amazing-feature`
3. **Make** your changes
4. **Run** tests and linting: `make test && make lint`
5. **Commit** with conventional commits: `git commit -m "feat: add amazing feature"`
6. **Push** to your fork: `git push origin feature/amazing-feature`
7. **Open** a Pull Request

### Development Guidelines

- Follow code style (Black for Python, Spotless for Java)
- Write tests for new features
- Update documentation
- Keep test coverage above 80%
- Use type hints (Python)

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🔗 Links

- **GitHub Repository**: https://github.com/Shsrma/ASproject_hybrid
- **Issues**: https://github.com/Shsrma/ASproject_hybrid/issues
- **Documentation**: See `/docs` folder
- **IPFS Documentation**: https://docs.ipfs.io

## 📊 Project Status

- ✅ Core functionality (upload/download)
- ✅ Blockchain integration
- ✅ Docker support
- ✅ CI/CD pipelines
- ✅ Comprehensive tests
- ✅ Documentation
- 🔄 Authentication (planned)
- 🔄 File versioning (planned)
- 🔄 Multi-user support (planned)

---

**BlockShareCloud** - Decentralized, Auditable, Reliable  
*Version 1.0.0 | Production Ready*

**Made with ❤️ by the BlockShareCloud Team**