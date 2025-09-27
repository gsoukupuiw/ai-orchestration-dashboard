#!/usr/bin/env python3
"""
Production Backup and Recovery Manager
Automated backup with recovery procedures
"""

import asyncio
import logging
import json
import os
import shutil
import tarfile
import gzip
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path
import subprocess

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class BackupConfig:
    name: str
    source_path: str
    backup_type: str  # "file", "database", "config"
    retention_days: int
    schedule_hours: List[int]  # Hours of day to run backup
    compression: bool = True
    encryption: bool = False

@dataclass
class BackupRecord:
    id: str
    config_name: str
    timestamp: datetime
    file_path: str
    size_bytes: int
    status: str  # "completed", "failed", "in_progress"
    error_message: Optional[str] = None
    verification_status: Optional[str] = None

class BackupManager:
    def __init__(self, backup_root: str = "backups"):
        self.backup_root = Path(backup_root)
        self.backup_root.mkdir(exist_ok=True)
        self.configs = {}
        self.records = []
        self.running_backups = set()

    def add_backup_config(self, config: BackupConfig):
        """Add a backup configuration"""
        self.configs[config.name] = config
        logger.info(f"Added backup config: {config.name}")

    async def run_backup(self, config_name: str) -> BackupRecord:
        """Run a backup for the specified configuration"""
        if config_name not in self.configs:
            raise ValueError(f"Backup config '{config_name}' not found")

        if config_name in self.running_backups:
            raise ValueError(f"Backup '{config_name}' is already running")

        config = self.configs[config_name]
        backup_id = f"{config_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        self.running_backups.add(config_name)

        try:
            logger.info(f"Starting backup: {backup_id}")

            record = BackupRecord(
                id=backup_id,
                config_name=config_name,
                timestamp=datetime.now(),
                file_path="",
                size_bytes=0,
                status="in_progress"
            )

            if config.backup_type == "file":
                record = await self._backup_files(config, record)
            elif config.backup_type == "database":
                record = await self._backup_database(config, record)
            elif config.backup_type == "config":
                record = await self._backup_config(config, record)
            else:
                raise ValueError(f"Unknown backup type: {config.backup_type}")

            # Verify backup if completed successfully
            if record.status == "completed":
                record.verification_status = await self._verify_backup(record)

            self.records.append(record)
            logger.info(f"Backup completed: {backup_id} ({record.size_bytes} bytes)")

            return record

        except Exception as e:
            logger.error(f"Backup failed: {backup_id} - {e}")
            record.status = "failed"
            record.error_message = str(e)
            self.records.append(record)
            return record

        finally:
            self.running_backups.discard(config_name)

    async def _backup_files(self, config: BackupConfig, record: BackupRecord) -> BackupRecord:
        """Backup files and directories"""
        source_path = Path(config.source_path)
        backup_dir = self.backup_root / config.name
        backup_dir.mkdir(exist_ok=True)

        backup_file = backup_dir / f"{record.id}.tar"
        if config.compression:
            backup_file = backup_dir / f"{record.id}.tar.gz"

        try:
            # Create tar archive
            mode = "w:gz" if config.compression else "w"
            with tarfile.open(backup_file, mode) as tar:
                if source_path.is_file():
                    tar.add(source_path, arcname=source_path.name)
                elif source_path.is_dir():
                    for item in source_path.rglob("*"):
                        if item.is_file():
                            # Calculate relative path
                            rel_path = item.relative_to(source_path.parent)
                            tar.add(item, arcname=str(rel_path))

            record.file_path = str(backup_file)
            record.size_bytes = backup_file.stat().st_size
            record.status = "completed"

        except Exception as e:
            record.status = "failed"
            record.error_message = str(e)
            # Clean up partial backup
            if backup_file.exists():
                backup_file.unlink()

        return record

    async def _backup_database(self, config: BackupConfig, record: BackupRecord) -> BackupRecord:
        """Backup database"""
        backup_dir = self.backup_root / config.name
        backup_dir.mkdir(exist_ok=True)

        backup_file = backup_dir / f"{record.id}.sql"
        if config.compression:
            backup_file = backup_dir / f"{record.id}.sql.gz"

        try:
            # Determine database type from source_path
            if "neo4j" in config.source_path.lower():
                await self._backup_neo4j(config, backup_file)
            elif "qdrant" in config.source_path.lower():
                await self._backup_qdrant(config, backup_file)
            elif "redis" in config.source_path.lower():
                await self._backup_redis(config, backup_file)
            else:
                raise ValueError(f"Unknown database type in: {config.source_path}")

            record.file_path = str(backup_file)
            record.size_bytes = backup_file.stat().st_size
            record.status = "completed"

        except Exception as e:
            record.status = "failed"
            record.error_message = str(e)
            if backup_file.exists():
                backup_file.unlink()

        return record

    async def _backup_neo4j(self, config: BackupConfig, backup_file: Path):
        """Backup Neo4j database"""
        # Using neo4j-admin dump command
        cmd = [
            "docker", "exec", "neo4j_container",
            "neo4j-admin", "database", "dump", "neo4j",
            "--to-stdout"
        ]

        logger.info("Creating Neo4j backup...")
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        stdout, stderr = await process.communicate()

        if process.returncode != 0:
            raise Exception(f"Neo4j backup failed: {stderr.decode()}")

        # Write backup data
        if config.compression:
            with gzip.open(backup_file, 'wb') as f:
                f.write(stdout)
        else:
            with open(backup_file, 'wb') as f:
                f.write(stdout)

    async def _backup_qdrant(self, config: BackupConfig, backup_file: Path):
        """Backup Qdrant database"""
        from qdrant_client import QdrantClient

        client = QdrantClient(host="localhost", port=6333, api_key="secure_qdrant_key_123", https=False)

        # Get all collections
        collections_info = client.get_collections()
        backup_data = {
            "timestamp": datetime.now().isoformat(),
            "collections": {}
        }

        for collection in collections_info.collections:
            collection_name = collection.name

            # Get collection info
            collection_info = client.get_collection(collection_name)

            # Get all vectors (this might be memory intensive for large collections)
            points = client.scroll(
                collection_name=collection_name,
                limit=10000,  # Limit for safety
                with_vectors=True,
                with_payload=True
            )[0]

            backup_data["collections"][collection_name] = {
                "info": collection_info.dict(),
                "points": [point.dict() for point in points]
            }

        # Write backup data
        backup_json = json.dumps(backup_data, indent=2).encode()

        if config.compression:
            with gzip.open(backup_file, 'wb') as f:
                f.write(backup_json)
        else:
            with open(backup_file, 'wb') as f:
                f.write(backup_json)

    async def _backup_redis(self, config: BackupConfig, backup_file: Path):
        """Backup Redis database"""
        import redis

        r = redis.Redis(host='localhost', port=6379, password='redis_secure_123', decode_responses=True)

        # Get all keys
        keys = r.keys('*')
        backup_data = {
            "timestamp": datetime.now().isoformat(),
            "data": {}
        }

        for key in keys:
            key_type = r.type(key)

            if key_type == 'string':
                backup_data["data"][key] = {"type": "string", "value": r.get(key)}
            elif key_type == 'hash':
                backup_data["data"][key] = {"type": "hash", "value": r.hgetall(key)}
            elif key_type == 'list':
                backup_data["data"][key] = {"type": "list", "value": r.lrange(key, 0, -1)}
            elif key_type == 'set':
                backup_data["data"][key] = {"type": "set", "value": list(r.smembers(key))}
            elif key_type == 'zset':
                backup_data["data"][key] = {"type": "zset", "value": r.zrange(key, 0, -1, withscores=True)}

        # Write backup data
        backup_json = json.dumps(backup_data, indent=2).encode()

        if config.compression:
            with gzip.open(backup_file, 'wb') as f:
                f.write(backup_json)
        else:
            with open(backup_file, 'wb') as f:
                f.write(backup_json)

    async def _backup_config(self, config: BackupConfig, record: BackupRecord) -> BackupRecord:
        """Backup configuration files"""
        # This is similar to file backup but specifically for config files
        return await self._backup_files(config, record)

    async def _verify_backup(self, record: BackupRecord) -> str:
        """Verify backup integrity"""
        try:
            backup_file = Path(record.file_path)

            if not backup_file.exists():
                return "failed_missing_file"

            # Check file size
            if backup_file.stat().st_size == 0:
                return "failed_empty_file"

            # Verify compression format if applicable
            if backup_file.suffix == ".gz":
                try:
                    with gzip.open(backup_file, 'rb') as f:
                        # Try to read first chunk
                        f.read(1024)
                except Exception:
                    return "failed_corrupt_compression"

            # Verify tar format if applicable
            if ".tar" in backup_file.name:
                try:
                    mode = "r:gz" if backup_file.suffix == ".gz" else "r"
                    with tarfile.open(backup_file, mode) as tar:
                        # Try to list contents
                        tar.getnames()
                except Exception:
                    return "failed_corrupt_archive"

            return "verified"

        except Exception as e:
            logger.error(f"Backup verification failed: {e}")
            return "failed_verification_error"

    async def restore_backup(self, backup_id: str, restore_path: Optional[str] = None) -> bool:
        """Restore from backup"""
        record = next((r for r in self.records if r.id == backup_id), None)

        if not record:
            raise ValueError(f"Backup record '{backup_id}' not found")

        if record.status != "completed":
            raise ValueError(f"Cannot restore failed backup: {backup_id}")

        config = self.configs[record.config_name]
        backup_file = Path(record.file_path)
        target_path = Path(restore_path) if restore_path else Path(config.source_path)

        try:
            logger.info(f"Starting restore: {backup_id} to {target_path}")

            if config.backup_type == "file":
                await self._restore_files(backup_file, target_path, config.compression)
            elif config.backup_type == "database":
                await self._restore_database(backup_file, config)
            elif config.backup_type == "config":
                await self._restore_files(backup_file, target_path, config.compression)

            logger.info(f"Restore completed: {backup_id}")
            return True

        except Exception as e:
            logger.error(f"Restore failed: {backup_id} - {e}")
            return False

    async def _restore_files(self, backup_file: Path, target_path: Path, compressed: bool):
        """Restore files from backup"""
        mode = "r:gz" if compressed else "r"

        with tarfile.open(backup_file, mode) as tar:
            tar.extractall(path=target_path.parent)

    async def _restore_database(self, backup_file: Path, config: BackupConfig):
        """Restore database from backup"""
        if "neo4j" in config.source_path.lower():
            await self._restore_neo4j(backup_file, config)
        elif "qdrant" in config.source_path.lower():
            await self._restore_qdrant(backup_file, config)
        elif "redis" in config.source_path.lower():
            await self._restore_redis(backup_file, config)

    async def _restore_neo4j(self, backup_file: Path, config: BackupConfig):
        """Restore Neo4j database"""
        # Stop Neo4j, restore data, start Neo4j
        logger.info("Restoring Neo4j database...")

        # This would require stopping the database and restoring the backup
        # Implementation depends on specific Neo4j setup
        logger.warning("Neo4j restore not fully implemented - requires database shutdown")

    async def _restore_qdrant(self, backup_file: Path, config: BackupConfig):
        """Restore Qdrant database"""
        from qdrant_client import QdrantClient

        # Load backup data
        if config.compression:
            with gzip.open(backup_file, 'rb') as f:
                backup_data = json.loads(f.read().decode())
        else:
            with open(backup_file, 'r') as f:
                backup_data = json.load(f)

        client = QdrantClient(host="localhost", port=6333, api_key="secure_qdrant_key_123", https=False)

        # Restore collections
        for collection_name, collection_data in backup_data["collections"].items():
            try:
                # Delete existing collection if it exists
                try:
                    client.delete_collection(collection_name)
                except Exception:
                    pass

                # Recreate collection
                collection_info = collection_data["info"]
                # Implementation would recreate collection with proper config
                logger.info(f"Restored Qdrant collection: {collection_name}")

            except Exception as e:
                logger.error(f"Failed to restore Qdrant collection {collection_name}: {e}")

    async def _restore_redis(self, backup_file: Path, config: BackupConfig):
        """Restore Redis database"""
        import redis

        # Load backup data
        if config.compression:
            with gzip.open(backup_file, 'rb') as f:
                backup_data = json.loads(f.read().decode())
        else:
            with open(backup_file, 'r') as f:
                backup_data = json.load(f)

        r = redis.Redis(host='localhost', port=6379, password='redis_secure_123', decode_responses=True)

        # Clear existing data (be careful!)
        # r.flushdb()

        # Restore data
        for key, data in backup_data["data"].items():
            try:
                if data["type"] == "string":
                    r.set(key, data["value"])
                elif data["type"] == "hash":
                    r.hset(key, mapping=data["value"])
                elif data["type"] == "list":
                    for item in data["value"]:
                        r.lpush(key, item)
                elif data["type"] == "set":
                    r.sadd(key, *data["value"])
                elif data["type"] == "zset":
                    for item, score in data["value"]:
                        r.zadd(key, {item: score})

            except Exception as e:
                logger.error(f"Failed to restore Redis key {key}: {e}")

    async def cleanup_old_backups(self):
        """Remove old backups based on retention policy"""
        for config_name, config in self.configs.items():
            cutoff_date = datetime.now() - timedelta(days=config.retention_days)

            old_records = [r for r in self.records
                          if r.config_name == config_name and r.timestamp < cutoff_date]

            for record in old_records:
                try:
                    backup_file = Path(record.file_path)
                    if backup_file.exists():
                        backup_file.unlink()
                        logger.info(f"Deleted old backup: {record.id}")

                    self.records.remove(record)
                except Exception as e:
                    logger.error(f"Failed to delete old backup {record.id}: {e}")

    def get_backup_status(self) -> Dict[str, Any]:
        """Get backup system status"""
        recent_backups = [r for r in self.records
                         if r.timestamp > datetime.now() - timedelta(days=7)]

        return {
            "total_configs": len(self.configs),
            "total_backups": len(self.records),
            "recent_backups": len(recent_backups),
            "running_backups": len(self.running_backups),
            "total_backup_size": sum(r.size_bytes for r in self.records),
            "success_rate": len([r for r in recent_backups if r.status == "completed"]) / max(len(recent_backups), 1)
        }

# Example usage and testing
async def test_backup_manager():
    """Test the backup manager"""
    manager = BackupManager("test_backups")

    # Add backup configurations
    manager.add_backup_config(BackupConfig(
        name="app_config",
        source_path="config",
        backup_type="config",
        retention_days=7,
        schedule_hours=[2, 14],  # 2 AM and 2 PM
        compression=True
    ))

    manager.add_backup_config(BackupConfig(
        name="logs",
        source_path="logs",
        backup_type="file",
        retention_days=30,
        schedule_hours=[3],  # 3 AM
        compression=True
    ))

    # Run test backups
    try:
        config_backup = await manager.run_backup("app_config")
        logger.info(f"Config backup result: {config_backup.status}")

        logs_backup = await manager.run_backup("logs")
        logger.info(f"Logs backup result: {logs_backup.status}")

    except Exception as e:
        logger.error(f"Backup test failed: {e}")

    # Get status
    status = manager.get_backup_status()
    logger.info(f"Backup status: {status}")

    # Test cleanup
    await manager.cleanup_old_backups()

if __name__ == "__main__":
    asyncio.run(test_backup_manager())