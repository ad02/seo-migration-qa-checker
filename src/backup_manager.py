#!/usr/bin/env python3
"""
Backup and Recovery Manager for SEO Migration QA Checker
Handles data backup, restoration, and integrity verification
"""

import os
import json
import shutil
import logging
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
import zipfile
import tempfile

logger = logging.getLogger(__name__)

class BackupManager:
    """Manages backup and recovery operations for SEO data"""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize backup manager with configuration"""
        self.config = config
        self.data_dir = Path(config.get('data_directory', 'data'))
        self.backup_dir = Path(config.get('backup_directory', 'backups'))
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Backup settings
        self.max_backups = config.get('backup', {}).get('max_backups', 10)
        self.compress_backups = config.get('backup', {}).get('compress', True)
        self.verify_integrity = config.get('backup', {}).get('verify_integrity', True)
        
    def create_backup(self, backup_name: Optional[str] = None) -> str:
        """
        Create a backup of all data files
        
        Args:
            backup_name: Optional custom backup name
            
        Returns:
            Path to created backup
        """
        if not backup_name:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"seo_data_backup_{timestamp}"
        
        backup_path = self.backup_dir / backup_name
        
        try:
            logger.info(f"Creating backup: {backup_name}")
            
            if self.compress_backups:
                backup_file = f"{backup_path}.zip"
                self._create_compressed_backup(backup_file)
            else:
                backup_path.mkdir(parents=True, exist_ok=True)
                self._create_directory_backup(backup_path)
                backup_file = str(backup_path)
            
            # Create backup metadata
            metadata = self._create_backup_metadata(backup_name, backup_file)
            metadata_file = self.backup_dir / f"{backup_name}_metadata.json"
            
            with open(metadata_file, 'w') as f:
                json.dump(metadata, f, indent=2)
            
            # Verify backup integrity if enabled
            if self.verify_integrity:
                if not self._verify_backup_integrity(backup_file, metadata):
                    raise Exception("Backup integrity verification failed")
            
            # Clean up old backups
            self._cleanup_old_backups()
            
            logger.info(f"Backup created successfully: {backup_file}")
            return backup_file
            
        except Exception as e:
            logger.error(f"Failed to create backup: {e}")
            raise
    
    def restore_backup(self, backup_identifier: str, target_dir: Optional[str] = None) -> bool:
        """
        Restore data from a backup
        
        Args:
            backup_identifier: Backup name or path
            target_dir: Optional target directory (defaults to current data directory)
            
        Returns:
            True if restoration successful
        """
        try:
            backup_path = self._find_backup(backup_identifier)
            if not backup_path:
                raise FileNotFoundError(f"Backup not found: {backup_identifier}")
            
            target_path = Path(target_dir) if target_dir else self.data_dir
            
            logger.info(f"Restoring backup from: {backup_path}")
            logger.info(f"Restoring to: {target_path}")
            
            # Create backup of current data before restoration
            current_backup = self.create_backup(f"pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
            logger.info(f"Created pre-restoration backup: {current_backup}")
            
            # Clear target directory
            if target_path.exists():
                shutil.rmtree(target_path)
            target_path.mkdir(parents=True, exist_ok=True)
            
            # Restore from backup
            if backup_path.suffix == '.zip':
                self._restore_from_compressed_backup(backup_path, target_path)
            else:
                self._restore_from_directory_backup(backup_path, target_path)
            
            # Verify restoration
            if self.verify_integrity:
                metadata_file = backup_path.parent / f"{backup_path.stem}_metadata.json"
                if metadata_file.exists():
                    with open(metadata_file, 'r') as f:
                        metadata = json.load(f)
                    
                    if not self._verify_restored_data(target_path, metadata):
                        logger.warning("Restored data integrity verification failed")
            
            logger.info("Backup restoration completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to restore backup: {e}")
            return False
    
    def list_backups(self) -> List[Dict[str, Any]]:
        """List all available backups with metadata"""
        backups = []
        
        for metadata_file in self.backup_dir.glob("*_metadata.json"):
            try:
                with open(metadata_file, 'r') as f:
                    metadata = json.load(f)
                backups.append(metadata)
            except Exception as e:
                logger.warning(f"Failed to read backup metadata {metadata_file}: {e}")
        
        # Sort by creation time (newest first)
        backups.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        return backups
    
    def delete_backup(self, backup_identifier: str) -> bool:
        """Delete a specific backup"""
        try:
            backup_path = self._find_backup(backup_identifier)
            if not backup_path:
                raise FileNotFoundError(f"Backup not found: {backup_identifier}")
            
            # Delete backup file
            if backup_path.is_file():
                backup_path.unlink()
            elif backup_path.is_dir():
                shutil.rmtree(backup_path)
            
            # Delete metadata file
            metadata_file = backup_path.parent / f"{backup_path.stem}_metadata.json"
            if metadata_file.exists():
                metadata_file.unlink()
            
            logger.info(f"Deleted backup: {backup_identifier}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete backup: {e}")
            return False
    
    def _create_compressed_backup(self, backup_file: str):
        """Create a compressed ZIP backup"""
        with zipfile.ZipFile(backup_file, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(self.data_dir):
                for file in files:
                    file_path = Path(root) / file
                    arcname = file_path.relative_to(self.data_dir)
                    zipf.write(file_path, arcname)
    
    def _create_directory_backup(self, backup_path: Path):
        """Create a directory-based backup"""
        shutil.copytree(self.data_dir, backup_path, dirs_exist_ok=True)
    
    def _restore_from_compressed_backup(self, backup_path: Path, target_path: Path):
        """Restore from a compressed backup"""
        with zipfile.ZipFile(backup_path, 'r') as zipf:
            zipf.extractall(target_path)
    
    def _restore_from_directory_backup(self, backup_path: Path, target_path: Path):
        """Restore from a directory backup"""
        shutil.copytree(backup_path, target_path, dirs_exist_ok=True)
    
    def _create_backup_metadata(self, backup_name: str, backup_file: str) -> Dict[str, Any]:
        """Create metadata for a backup"""
        metadata = {
            'name': backup_name,
            'file_path': backup_file,
            'created_at': datetime.now().isoformat(),
            'data_directory': str(self.data_dir),
            'file_count': 0,
            'total_size': 0,
            'checksums': {}
        }
        
        # Calculate file statistics and checksums
        for root, dirs, files in os.walk(self.data_dir):
            for file in files:
                file_path = Path(root) / file
                relative_path = file_path.relative_to(self.data_dir)
                
                metadata['file_count'] += 1
                file_size = file_path.stat().st_size
                metadata['total_size'] += file_size
                
                # Calculate file checksum
                if self.verify_integrity:
                    checksum = self._calculate_file_checksum(file_path)
                    metadata['checksums'][str(relative_path)] = checksum
        
        return metadata
    
    def _verify_backup_integrity(self, backup_file: str, metadata: Dict[str, Any]) -> bool:
        """Verify backup integrity using checksums"""
        try:
            backup_path = Path(backup_file)
            
            if backup_path.suffix == '.zip':
                return self._verify_compressed_backup(backup_path, metadata)
            else:
                return self._verify_directory_backup(backup_path, metadata)
                
        except Exception as e:
            logger.error(f"Backup integrity verification failed: {e}")
            return False
    
    def _verify_compressed_backup(self, backup_path: Path, metadata: Dict[str, Any]) -> bool:
        """Verify compressed backup integrity"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            with zipfile.ZipFile(backup_path, 'r') as zipf:
                zipf.extractall(temp_path)
            
            return self._verify_directory_backup(temp_path, metadata)
    
    def _verify_directory_backup(self, backup_path: Path, metadata: Dict[str, Any]) -> bool:
        """Verify directory backup integrity"""
        checksums = metadata.get('checksums', {})
        
        for relative_path, expected_checksum in checksums.items():
            file_path = backup_path / relative_path
            
            if not file_path.exists():
                logger.error(f"Missing file in backup: {relative_path}")
                return False
            
            actual_checksum = self._calculate_file_checksum(file_path)
            if actual_checksum != expected_checksum:
                logger.error(f"Checksum mismatch for {relative_path}")
                return False
        
        return True
    
    def _verify_restored_data(self, target_path: Path, metadata: Dict[str, Any]) -> bool:
        """Verify restored data integrity"""
        return self._verify_directory_backup(target_path, metadata)
    
    def _calculate_file_checksum(self, file_path: Path) -> str:
        """Calculate SHA-256 checksum of a file"""
        hash_sha256 = hashlib.sha256()
        
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        
        return hash_sha256.hexdigest()
    
    def _find_backup(self, backup_identifier: str) -> Optional[Path]:
        """Find backup by name or path"""
        # Try as direct path first
        backup_path = Path(backup_identifier)
        if backup_path.exists():
            return backup_path
        
        # Try in backup directory
        backup_path = self.backup_dir / backup_identifier
        if backup_path.exists():
            return backup_path
        
        # Try with .zip extension
        backup_path = self.backup_dir / f"{backup_identifier}.zip"
        if backup_path.exists():
            return backup_path
        
        return None
    
    def _cleanup_old_backups(self):
        """Remove old backups beyond the maximum limit"""
        backups = self.list_backups()
        
        if len(backups) > self.max_backups:
            backups_to_delete = backups[self.max_backups:]
            
            for backup in backups_to_delete:
                backup_name = backup.get('name')
                if backup_name:
                    self.delete_backup(backup_name)
                    logger.info(f"Cleaned up old backup: {backup_name}")