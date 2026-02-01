# BlockShareCloud - Production-Ready Decentralized File Storage

[![Tests](https://github.com/yourusername/ASproject_hybrid/workflows/Tests/badge.svg)](https://github.com/yourusername/ASproject_hybrid/actions)
[![Lint](https://github.com/yourusername/ASproject_hybrid/workflows/Lint/badge.svg)](https://github.com/yourusername/ASproject_hybrid/actions)
[![codecov](https://codecov.io/gh/yourusername/ASproject_hybrid/branch/main/graph/badge.svg)](https://codecov.io/gh/yourusername/ASproject_hybrid)

> Decentralized file storage combining IPFS, blockchain, and hybrid Python/Java microservices

## 🎯 Quick Start

```bash
# Docker (Recommended)
docker-compose up -d

# OR Local Setup
make setup && make dev
```

- **Flask API**: http://localhost:5000
- **Java Service**: http://localhost:9000
- **IPFS**: http://localhost:5001

## 📦 Features

✅ File upload to IPFS with blockchain metadata  
✅ Immutable audit trail of all transactions  
✅ Input validation & security hardening  
✅ REST API with proper error handling  
✅ Docker & CI/CD ready  
✅ 80%+ test coverage  
✅ Production-grade code quality  

## 📚 Documentation

- [ARCHITECTURE.md](docs/ARCHITECTURE.md) - System design
- [DEVELOPMENT.md](docs/DEVELOPMENT.md) - Dev guide  
- [DEPLOYMENT.md](docs/DEPLOYMENT.md) - Production setup
- [API.md](docs/API.md) - API reference
- [SECURITY.md](docs/SECURITY.md) - Security guidelines

## 💻 API Examples

### Upload File
```bash
curl -X POST http://localhost:5000/upload -F "file=@document.pdf"
```

### Download File  
```bash
curl http://localhost:5000/download/QmHash > document.pdf
```

### Health Check
```bash
curl http://localhost:5000/health
```

## 🛠️ Development

```bash
make help         # See all commands
make setup        # Setup development environment
make test         # Run tests with coverage
make lint         # Run linters
make dev          # Start dev server
make docker-up    # Start Docker containers
```

## 🔐 Security

✅ Input validation (filenames, types, sizes)  
✅ No hardcoded secrets (uses .env)  
✅ CORS protection  
✅ Dependency scanning  
✅ Immutable blockchain audit trail  
✅ Secure error handling  

**Production Checklist:**
- [ ] Change `SECRET_KEY`
- [ ] Set `FLASK_ENV=production`
- [ ] Configure HTTPS/TLS
- [ ] Run `safety check` for dependencies
- [ ] Enable rate limiting
- [ ] Monitor logs

## 📂 Project Structure

```
├── python/                 # Flask backend
│   ├── blocksharecloud/    # Main package
│   │   ├── core/          # Blockchain & IPFS
│   │   ├── routes/        # API endpoints
│   │   ├── services/      # Business logic
│   │   └── config.py      # Configuration
│   └── tests/             # Test suite (80%+ coverage)
├── java/                   # Java microservice
│   ├── src/main/java/     # Handler & service classes
│   └── pom.xml            # Maven config
├── docker-compose.yml     # Multi-container setup
├── Makefile               # Development commands
└── .github/workflows/     # CI/CD pipelines
```

## 🚀 Tech Stack

**Backend:** Python 3.11, Flask 3.0, Gunicorn  
**Microservices:** Java 11, Maven  
**Storage:** IPFS, Blockchain (Python)  
**DevOps:** Docker, Docker Compose, GitHub Actions  
**Quality:** pytest, flake8, black, mypy  

## 📊 Code Quality Metrics

- **Test Coverage:** 80%+
- **Code Style:** Black formatted, flake8/pylint compliant
- **Type Checking:** mypy validated
- **Security:** bandit & safety scanning
- **CI/CD:** Automated tests on every push

## 🤝 Contributing

1. Fork repository
2. Create feature branch: `git checkout -b feature/name`
3. Make changes & run: `make lint && make test`
4. Commit & push
5. Create Pull Request

## 📄 License

MIT License - See LICENSE file

## 🔗 Links

- **GitHub:** https://github.com/yourusername/ASproject_hybrid
- **Issues:** https://github.com/yourusername/ASproject_hybrid/issues
- **Docs:** See `/docs` folder

---

**BlockShareCloud** - Decentralized, Auditable, Reliable  
*Version 1.0.0 | Production Ready*

