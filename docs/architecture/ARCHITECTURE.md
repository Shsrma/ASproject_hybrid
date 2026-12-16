# ARCHITECTURE.md - System Design & Components

## System Overview

```
┌──────────────────────────────────────────────────────────┐
│                    CLIENT / BROWSER                      │
└───────────────────┬──────────────────────────────────────┘
                    │ HTTPS
                    ▼
┌──────────────────────────────────────────────────────────┐
│           NGINX REVERSE PROXY (Port 80/443)              │
│        Load Balancing, SSL Termination, Caching         │
└───────────────────┬──────────────────────────────────────┘
                    │ Internal Network
        ┌───────────┴──────────────┐
        ▼                          ▼
┌───────────────────┐      ┌──────────────────┐
│   FLASK API       │      │  JAVA SERVICE    │
│   (Port 5000)     │      │  (Port 9000)     │
│                   │      │                  │
│ ┌──────────────┐  │      │ ┌──────────────┐ │
│ │ Routes       │  │      │ │ Handlers     │ │
│ ├─ /upload    │  │      │ ├─ Verify     │ │
│ ├─ /download  │  │      │ ├─ Timezone   │ │
│ ├─ /health    │  │      │ ├─ Translate  │ │
│ └──────────────┘  │      │ └──────────────┘ │
│ ┌──────────────┐  │      │ ┌──────────────┐ │
│ │ Services     │  │      │ │ Services     │ │
│ ├─ Validators │  │      │ ├─ BlockVerif. │ │
│ ├─ Java Bridge│  │      │ ├─ Timezone    │ │
│ └──────────────┘  │      │ └──────────────┘ │
│ ┌──────────────┐  │      └──────────────────┘
│ │ Core         │  │
│ ├─ Blockchain │  │
│ ├─ IPFS       │  │
│ └──────────────┘  │
└───────────────────┘
        │    ▲
        │    │
        │    └──────────────────────┐
        │                          │
        ▼                          ▼
┌──────────────┐         ┌────────────────┐
│ IPFS Node    │         │ Blockchain     │
│ (Port 5001)  │         │ (Memory/File)  │
└──────────────┘         └────────────────┘
```

## Component Architecture

### 1. Flask API Server (Python)

**Responsibility:** Main application, request handling, file operations

**Structure:**
```
blocksharecloud/
├── app.py                  # Application factory
├── config.py              # Configuration management
├── logger.py              # Logging setup
├── exceptions.py          # Custom exceptions
├── core/
│   ├── blockchain.py      # Blockchain implementation
│   └── ipfs_client.py     # IPFS client wrapper
├── routes/
│   ├── files.py           # Upload/download endpoints
│   ├── health.py          # Health check endpoints
│   └── api.py             # Other API endpoints
└── services/
    ├── validators.py      # Input validation
    └── java_bridge.py     # Java communication
```

**Key Features:**
- Stateless request handling
- Configuration from environment
- Comprehensive logging
- Error handling with proper HTTP codes

### 2. Java Microservice

**Responsibility:** Blockchain verification, timezone, translation

**Structure:**
```
java/src/main/java/com/blocksharecloud/
├── Main.java              # HTTP server setup
├── handler/
│   ├── VerifyHandler.java
│   ├── TimezoneHandler.java
│   └── TranslationHandler.java
└── service/
    ├── BlockVerificationService.java
    ├── TimezoneService.java
    └── TranslationService.java
```

**Design Patterns:**
- Handler pattern for HTTP requests
- Service pattern for business logic
- Separation of concerns

### 3. IPFS Integration

**Purpose:** Distributed file storage

**How It Works:**
1. Flask uploads file to IPFS daemon (localhost:5001)
2. IPFS returns content hash (CID)
3. Hash stored in blockchain for retrieval
4. On download, use CID to fetch from IPFS

**Advantages:**
- Content-addressed (same content = same hash)
- Distributed across IPFS network
- Censorship-resistant
- No single point of failure

### 4. Blockchain Implementation

**Purpose:** Immutable metadata storage

**Structure:**
```
Block:
├── index (block position)
├── timestamp (creation time)
├── data (payload: filename, ipfs_hash, etc)
├── previous_hash (link to previous block)
└── hash (SHA-256 of this block)

Chain validation:
├── Check previous_hash matches predecessor
├── Verify each block's hash matches calculation
└── Detect tampering immediately
```

**Storage Options:**
- **Memory:** Fast, lost on restart (dev/testing)
- **File:** JSON persistence (production)

---

## Data Flow

### Upload Flow

```
1. Client uploads file
   ↓
2. Flask receives request
   ↓
3. Validate:
   - Filename (no dangerous chars)
   - Extension (whitelist)
   - Size (100MB limit)
   ↓
4. Save to disk temporarily
   ↓
5. Upload to IPFS
   ↓
6. Get IPFS hash back
   ↓
7. Create blockchain block with:
   {file_name, ipfs_hash, file_size}
   ↓
8. Verify with Java service (optional)
   ↓
9. Return IPFS hash to client
   ↓
10. Client stores hash for later download
```

### Download Flow

```
1. Client requests download with IPFS hash
   ↓
2. Validate IPFS hash format
   ↓
3. Lookup hash in blockchain
   ↓
4. Get original filename from blockchain
   ↓
5. Download from IPFS using hash
   ↓
6. Rename to original filename
   ↓
7. Return file to client
   ↓
8. Client receives file with correct name
```

---

## Database Schema

### Blockchain Structure

```json
[
  {
    "index": 0,
    "timestamp": 1704067200.5,
    "data": {
      "message": "Genesis Block"
    },
    "previous_hash": "0",
    "hash": "abc123..."
  },
  {
    "index": 1,
    "timestamp": 1704067300.2,
    "data": {
      "file_name": "document.pdf",
      "ipfs_hash": "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ",
      "file_size": 12345
    },
    "previous_hash": "abc123...",
    "hash": "def456..."
  }
]
```

---

## Configuration Management

### Environment Variables

```bash
# Flask Configuration
FLASK_ENV=development|production
SECRET_KEY=<generated secret>
DEBUG=true|false

# File Storage
UPLOAD_FOLDER=uploads
DOWNLOAD_FOLDER=downloads
MAX_FILE_SIZE=104857600

# External Services
IPFS_HOST=http://127.0.0.1:5001
IPFS_TIMEOUT=30

JAVA_API_URL=http://127.0.0.1:9000
JAVA_API_TIMEOUT=5

# Blockchain
BLOCKCHAIN_PERSISTENCE=memory|file
BLOCKCHAIN_DB_PATH=blockchain.json

# Security
ALLOWED_ORIGINS=http://localhost:5000,http://localhost:3000
RATE_LIMIT_ENABLED=true
RATE_LIMIT_UPLOADS=10/minute

# Logging
LOG_LEVEL=INFO|DEBUG|WARNING
LOG_DIR=logs
```

---

## Error Handling

### HTTP Status Codes

```
200 OK              - Request successful
201 Created         - Resource created
400 Bad Request     - Invalid input
404 Not Found       - Resource not found
413 Payload Too Large - File exceeds size limit
500 Internal Error  - Server error
502 Bad Gateway     - IPFS/Java service unavailable
503 Service Unavailable - Service down
```

### Exception Hierarchy

```
BlockShareCloudException (base)
├── ValidationError
├── IPFSError
├── BlockchainError
├── JavaBridgeError
├── FileNotFoundError
└── FileStorageError
```

---

## Security Architecture

### Input Validation

```
User Input
  ↓
┌─────────────────────────┐
│ Filename Validation     │
│ ├─ Not empty           │
│ ├─ No dangerous chars  │
│ ├─ Allowed extensions  │
│ └─ Max 255 chars       │
└─────────────────────────┘
  ↓
┌─────────────────────────┐
│ File Size Validation    │
│ ├─ Not zero            │
│ └─ ≤100MB              │
└─────────────────────────┘
  ↓
┌─────────────────────────┐
│ IPFS Hash Validation    │
│ ├─ Not empty            │
│ ├─ Correct format       │
│ └─ CIDv0 pattern        │
└─────────────────────────┘
  ↓
Processed & Safe
```

### Secret Management

```
Secrets NOT in code ✓
  ↓
Stored in .env file ✓
  ↓
.env in .gitignore ✓
  ↓
.env.example in repo (template) ✓
  ↓
Loaded at runtime ✓
  ↓
Safe to commit code ✓
```

---

## Deployment Architecture

### Docker Compose Structure

```
blocksharecloud-network (Docker bridge network)
  ├── blocksharecloud-ipfs (IPFS node)
  ├── blocksharecloud-java (Java service)
  ├── blocksharecloud-api (Flask server)
  └── blocksharecloud-nginx (Reverse proxy)
```

### Scaling Considerations

**Horizontal Scaling:**
- Deploy multiple Flask instances behind load balancer
- Java service stateless (can scale)
- IPFS cluster mode for multiple nodes
- Shared blockchain persistence (database)

**Vertical Scaling:**
- Increase container resource limits
- Add caching layer (Redis)
- Optimize database queries
- Enable gzip compression

---

## Monitoring & Observability

### Health Checks

```
GET /health
Response: { "status": "healthy" }

GET /status
Response: {
  "status": "ok",
  "blockchain": {
    "blocks": 42,
    "valid": true
  }
}
```

### Logging

```
2024-01-15 14:30:45 - blocksharecloud - INFO - Starting Flask app
2024-01-15 14:31:20 - blocksharecloud - INFO - Uploaded document.pdf to IPFS: QmHash...
2024-01-15 14:31:30 - blocksharecloud - WARNING - Java verification unavailable
2024-01-15 14:31:45 - blocksharecloud - ERROR - IPFS upload failed: Connection timeout
```

### Metrics to Monitor

- Request count/rate
- Response time (p50, p95, p99)
- Error rate by type
- File upload success rate
- IPFS availability
- Java service availability
- Blockchain validation status

---

## Future Enhancements

1. **Authentication**
   - JWT tokens
   - User accounts
   - Role-based access

2. **Persistence**
   - PostgreSQL for blockchain
   - Persistent volume for files
   - Redis for caching

3. **Advanced Features**
   - File versioning
   - Sharing/permissions
   - Activity audit logs
   - Search/indexing

4. **Scale**
   - Kubernetes deployment
   - Multi-region replication
   - Load balancing
   - CDN integration

5. **Monitoring**
   - Prometheus metrics
   - Grafana dashboards
   - ELK stack logging
   - Error tracking (Sentry)

---

## Technology Decisions & Tradeoffs

| Component | Choice | Reason | Tradeoff |
|-----------|--------|--------|----------|
| Framework | Flask | Lightweight, flexible | Not batteries-included like Django |
| Testing | pytest | Industry standard, powerful | Learning curve |
| IPFS | Node.js daemon | Proven, stable | Dependency on external process |
| Blockchain | Custom Python | Simple, understandable | Not production-grade like Ethereum |
| Java | HttpServer | No dependencies | Limited features |
| Storage | Local FS + JSON | Simple, portable | Not scalable for millions |
| Container | Docker | Standard, portable | Overhead vs bare metal |

---

**Last Updated:** January 2024
