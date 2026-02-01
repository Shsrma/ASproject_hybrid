"""
File tracker using JSON - tracks all file uploads and downloads.
No database dependency, simple JSON-based persistence.
"""

import json
import os
from datetime import datetime
from pathlib import Path


class FileTracker:
    """Track file uploads and downloads using JSON files."""
    
    def __init__(self, data_dir="data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        
        self.uploads_file = self.data_dir / "uploads.json"
        self.downloads_file = self.data_dir / "downloads.json"
        self.transactions_file = self.data_dir / "transactions.json"
        self.stats_file = self.data_dir / "stats.json"
        
        # Initialize files if they don't exist
        self._ensure_files()
    
    def _ensure_files(self):
        """Create JSON files if they don't exist."""
        for file_path in [self.uploads_file, self.downloads_file, self.transactions_file, self.stats_file]:
            if not file_path.exists():
                with open(file_path, 'w') as f:
                    if file_path == self.stats_file:
                        json.dump({
                            'total_files_uploaded': 0,
                            'total_files_downloaded': 0,
                            'total_bytes_uploaded': 0,
                            'total_bytes_downloaded': 0,
                            'last_updated': datetime.utcnow().isoformat()
                        }, f, indent=2)
                    else:
                        json.dump([], f, indent=2)
    
    def record_upload(self, filename, original_filename, ipfs_hash, file_size, blockchain_hash=None, upload_ip=None, mime_type=None):
        """Record a file upload."""
        uploads = self._read_json(self.uploads_file)
        
        upload_id = len(uploads) + 1
        upload_record = {
            'id': upload_id,
            'filename': filename,
            'original_filename': original_filename,
            'ipfs_hash': ipfs_hash,
            'file_size': file_size,
            'blockchain_hash': blockchain_hash,
            'upload_timestamp': datetime.utcnow().isoformat(),
            'upload_ip': upload_ip,
            'status': 'success',
            'mime_type': mime_type
        }
        
        uploads.append(upload_record)
        self._write_json(self.uploads_file, uploads)
        
        # Update stats
        self._update_stats(bytes_uploaded=file_size, files_uploaded=1)
        
        return upload_id, upload_record
    
    def record_download(self, upload_id, download_ip=None, download_size=None):
        """Record a file download."""
        downloads = self._read_json(self.downloads_file)
        
        download_record = {
            'id': len(downloads) + 1,
            'upload_id': upload_id,
            'download_timestamp': datetime.utcnow().isoformat(),
            'download_ip': download_ip,
            'status': 'success',
            'download_size': download_size
        }
        
        downloads.append(download_record)
        self._write_json(self.downloads_file, downloads)
        
        # Update stats
        if download_size:
            self._update_stats(bytes_downloaded=download_size, files_downloaded=1)
        
        return download_record
    
    def record_transaction(self, upload_id, block_hash, block_index=None, previous_hash=None):
        """Record a blockchain transaction."""
        transactions = self._read_json(self.transactions_file)
        
        tx_record = {
            'id': len(transactions) + 1,
            'upload_id': upload_id,
            'block_hash': block_hash,
            'block_index': block_index,
            'previous_hash': previous_hash,
            'timestamp': datetime.utcnow().isoformat(),
            'status': 'verified'
        }
        
        transactions.append(tx_record)
        self._write_json(self.transactions_file, transactions)
        
        return tx_record
    
    def get_upload(self, upload_id=None, ipfs_hash=None):
        """Get upload record by ID or IPFS hash."""
        uploads = self._read_json(self.uploads_file)
        
        for upload in uploads:
            if upload_id and upload['id'] == upload_id:
                return upload
            if ipfs_hash and upload['ipfs_hash'] == ipfs_hash:
                return upload
        
        return None
    
    def get_all_uploads(self):
        """Get all upload records."""
        uploads = self._read_json(self.uploads_file)
        for upload in uploads:
            # Add download count
            downloads = self._read_json(self.downloads_file)
            download_count = sum(1 for d in downloads if d['upload_id'] == upload['id'])
            upload['download_count'] = download_count
        return uploads
    
    def get_downloads_for_upload(self, upload_id):
        """Get all downloads for a specific upload."""
        downloads = self._read_json(self.downloads_file)
        return [d for d in downloads if d['upload_id'] == upload_id]
    
    def get_stats(self):
        """Get statistics."""
        return self._read_json(self.stats_file)
    
    def _update_stats(self, bytes_uploaded=0, bytes_downloaded=0, files_uploaded=0, files_downloaded=0):
        """Update statistics."""
        stats = self._read_json(self.stats_file)
        
        stats['total_files_uploaded'] += files_uploaded
        stats['total_files_downloaded'] += files_downloaded
        stats['total_bytes_uploaded'] += bytes_uploaded
        stats['total_bytes_downloaded'] += bytes_downloaded
        stats['last_updated'] = datetime.utcnow().isoformat()
        
        self._write_json(self.stats_file, stats)
    
    def _read_json(self, file_path):
        """Read JSON file."""
        try:
            with open(file_path, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return [] if file_path != self.stats_file else {}
    
    def _write_json(self, file_path, data):
        """Write JSON file."""
        try:
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error writing to {file_path}: {e}")


# Create global tracker instance
db = FileTracker("data")
