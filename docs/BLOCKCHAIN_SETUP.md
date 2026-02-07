# Blockchain Setup Guide

This guide explains how BlockShareCloud's blockchain works and how to set it up for production use.

## Overview

BlockShareCloud uses a **custom blockchain** to store immutable metadata about uploaded files. Each file upload creates a new block containing:

- File name
- IPFS hash (CID)
- File size
- SHA-256 file hash (for integrity verification)
- Timestamp

## How It Works

### Blockchain Structure

```
Block:
├── index: Sequential block number
├── timestamp: Unix timestamp
├── data: File metadata
│   ├── file_name: Original filename
│   ├── ipfs_hash: IPFS content identifier
│   ├── file_size: Size in bytes
│   ├── file_hash: SHA-256 hash
│   └── hash_algorithm: "sha256"
├── previous_hash: Hash of previous block
└── hash: SHA-256 hash of this block
```

### Chain Validation

The blockchain validates integrity by:

1. **Chain Links**: Each block's `previous_hash` must match the hash of the previous block
2. **Block Hashes**: Each block's hash must match the calculated hash of its contents
3. **Genesis Block**: First block (index 0) with special "Genesis Block" message

### Storage Modes

#### Memory Mode (Development)

```bash
BLOCKCHAIN_PERSISTENCE=memory
```

- Fast, no disk I/O
- Lost on application restart
- Good for testing

#### File Mode (Production)

```bash
BLOCKCHAIN_PERSISTENCE=file
BLOCKCHAIN_DB_PATH=/var/lib/blocksharecloud/blockchain.json
```

- Persistent JSON file
- Survives restarts
- **Must be backed up regularly!**

## Setup Instructions

### 1. Development Setup

```bash
# Use memory mode (default)
BLOCKCHAIN_PERSISTENCE=memory
```

No additional setup needed. Blockchain exists only in memory.

### 2. Production Setup

#### Step 1: Create Storage Directory

```bash
sudo mkdir -p /var/lib/blocksharecloud
sudo chown $USER:$USER /var/lib/blocksharecloud
```

#### Step 2: Configure Environment

```bash
# In .env or environment variables
BLOCKCHAIN_PERSISTENCE=file
BLOCKCHAIN_DB_PATH=/var/lib/blocksharecloud/blockchain.json
```

#### Step 3: Initialize Blockchain

The blockchain will automatically create a genesis block on first run:

```python
from blocksharecloud.core.blockchain import Blockchain

blockchain = Blockchain("/var/lib/blocksharecloud/blockchain.json")
# Genesis block created automatically
```

#### Step 4: Verify Setup

```python
from blocksharecloud.core.blockchain import Blockchain

blockchain = Blockchain("/var/lib/blocksharecloud/blockchain.json")
print(f"Blocks: {len(blockchain.chain)}")
print(f"Valid: {blockchain.is_valid()}")
```

## Backup Strategy

### Manual Backup

```bash
# Create backup
cp /var/lib/blocksharecloud/blockchain.json \
   /backup/blockchain-$(date +%Y%m%d-%H%M%S).json

# Restore from backup
cp /backup/blockchain-20240115-120000.json \
   /var/lib/blocksharecloud/blockchain.json
```

### Automated Backup (Cron)

```bash
# Edit crontab
crontab -e

# Add daily backup at 2 AM
0 2 * * * cp /var/lib/blocksharecloud/blockchain.json /backup/blockchain-$(date +\%Y\%m\%d).json
```

### Backup Script

Create `scripts/backup-blockchain.sh`:

```bash
#!/bin/bash
BACKUP_DIR="/backup/blockchain"
BLOCKCHAIN_FILE="/var/lib/blocksharecloud/blockchain.json"
DATE=$(date +%Y%m%d-%H%M%S)

mkdir -p "$BACKUP_DIR"
cp "$BLOCKCHAIN_FILE" "$BACKUP_DIR/blockchain-$DATE.json"

# Keep only last 30 days
find "$BACKUP_DIR" -name "blockchain-*.json" -mtime +30 -delete

echo "Backup completed: blockchain-$DATE.json"
```

## Blockchain Operations

### View Blockchain

```python
from blocksharecloud.core.blockchain import Blockchain
import json

blockchain = Blockchain("blockchain.json")

# Print all blocks
for block in blockchain.chain:
    print(json.dumps(block.to_dict(), indent=2))
```

### Query by IPFS Hash

```python
from blocksharecloud.core.blockchain import Blockchain

blockchain = Blockchain("blockchain.json")
ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ"

block = blockchain.get_block_by_ipfs_hash(ipfs_hash)
if block:
    print(f"Filename: {block.data['file_name']}")
    print(f"Size: {block.data['file_size']} bytes")
    print(f"Hash: {block.data['file_hash']}")
```

### Validate Chain

```python
from blocksharecloud.core.blockchain import Blockchain

blockchain = Blockchain("blockchain.json")

if blockchain.is_valid():
    print("✓ Blockchain is valid")
else:
    print("✗ Blockchain is corrupted!")
```

### Get Statistics

```python
from blocksharecloud.core.blockchain import Blockchain

blockchain = Blockchain("blockchain.json")

stats = {
    "total_blocks": len(blockchain.chain),
    "file_blocks": len([b for b in blockchain.chain if "ipfs_hash" in b.data]),
    "is_valid": blockchain.is_valid(),
    "last_block_hash": blockchain.chain[-1].hash if blockchain.chain else None
}

print(json.dumps(stats, indent=2))
```

## Migration to Production Blockchain

If you've been using memory mode and want to migrate:

```python
from blocksharecloud.core.blockchain import Blockchain

# Load from memory (if possible)
# Or start fresh with file persistence
blockchain = Blockchain("/var/lib/blocksharecloud/blockchain.json")

# Existing files will need to be re-uploaded to populate blockchain
# Or manually migrate data if you have backups
```

## Future: Ethereum Integration

For production-grade blockchain, consider migrating to Ethereum:

### Benefits

- **Network Consensus**: Multiple nodes validate transactions
- **Immutability**: Truly decentralized, no single point of failure
- **Smart Contracts**: Programmable logic for file metadata
- **Public Audit**: Anyone can verify the chain

### Migration Path

1. **Deploy Smart Contract**
   ```solidity
   contract FileRegistry {
       struct FileRecord {
           string fileName;
           string ipfsHash;
           uint256 fileSize;
           string fileHash;
           uint256 timestamp;
       }
       
       mapping(string => FileRecord) public files;
       
       function registerFile(
           string memory ipfsHash,
           string memory fileName,
           uint256 fileSize,
           string memory fileHash
       ) public {
           files[ipfsHash] = FileRecord(
               fileName,
               ipfsHash,
               fileSize,
               fileHash,
               block.timestamp
           );
       }
   }
   ```

2. **Update Python Client**
   - Replace custom blockchain with Web3.py
   - Interact with smart contract
   - Handle gas fees and transactions

3. **Deployment**
   - Deploy to Ethereum mainnet or testnet
   - Configure contract address
   - Update environment variables

## Troubleshooting

### Issue: Blockchain file locked

**Solution**: Check for multiple processes accessing the file:
```bash
lsof /var/lib/blocksharecloud/blockchain.json
```

### Issue: Corrupted blockchain

**Solution**: Restore from backup:
```bash
cp /backup/blockchain-YYYYMMDD.json \
   /var/lib/blocksharecloud/blockchain.json
```

### Issue: Permission denied

**Solution**: Fix file permissions:
```bash
sudo chown $USER:$USER /var/lib/blocksharecloud/blockchain.json
chmod 644 /var/lib/blocksharecloud/blockchain.json
```

### Issue: Large file size

**Solution**: Consider archiving old blocks or migrating to database:
- PostgreSQL for blockchain storage
- MongoDB for document storage
- Redis for caching

## Best Practices

1. **Regular Backups**: Daily backups of blockchain.json
2. **Monitor Size**: Large blockchains can slow down operations
3. **Validation**: Run `is_valid()` periodically
4. **Version Control**: Don't commit blockchain.json to git
5. **Security**: Protect blockchain file with proper permissions
6. **Monitoring**: Alert on blockchain corruption

## Performance Considerations

- **File Size**: Large blockchain files (>100MB) may slow operations
- **Concurrent Access**: Use file locking for multi-process access
- **Database Migration**: Consider PostgreSQL for >10,000 blocks

## Security

- **File Permissions**: `chmod 600` for sensitive data
- **Backup Encryption**: Encrypt backups if containing sensitive metadata
- **Access Control**: Limit who can read/write blockchain file
- **Audit Logging**: Log all blockchain modifications

---

**Next Steps:**
- Set up automated backups
- Monitor blockchain size
- Plan migration to Ethereum (optional)
- Implement database storage for large deployments
