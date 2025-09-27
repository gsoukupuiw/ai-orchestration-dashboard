"""
Audit report sharding and indexing utilities
Fixes oversized artifacts issue by splitting large JSON files
"""

import json
import os
from typing import Any, Dict, List, Iterator, Tuple
from pathlib import Path
from utils.safe_io import safe_print, safe_write_json, safe_read_json, ensure_directory


class AuditShardManager:
    """
    Manages sharding of large audit reports into smaller, indexable chunks
    """

    def __init__(self, base_dir: str = "discovery", max_shard_size: int = 1024*1024):
        self.base_dir = Path(base_dir)
        self.max_shard_size = max_shard_size  # 1MB default
        ensure_directory(str(self.base_dir))

    def shard_large_json(self, input_file: str, output_prefix: str) -> Dict[str, Any]:
        """
        Split large JSON file into shards with indexing
        Returns index metadata
        """
        try:
            # Read the original file
            with open(input_file, 'r', encoding='utf-8', errors='replace') as f:
                data = json.load(f)

            # Create sharding strategy based on data structure
            shards = self._create_shards(data, output_prefix)

            # Generate index
            index = self._generate_index(shards, output_prefix)

            safe_print(f"[OK] Sharded {input_file} into {len(shards)} shards")
            return index

        except Exception as e:
            safe_print(f"[ERROR] Failed to shard {input_file}: {e}")
            raise

    def _create_shards(self, data: Dict[str, Any], prefix: str) -> List[Dict[str, Any]]:
        """
        Create shards based on data size and structure
        """
        shards = []
        current_shard = {}
        current_size = 0

        # Special handling for audit reports
        if isinstance(data, dict):
            # Keep metadata together
            if 'audit_metadata' in data:
                current_shard['audit_metadata'] = data['audit_metadata']
                current_size += len(json.dumps(data['audit_metadata']))

            if 'executive_summary' in data:
                current_shard['executive_summary'] = data['executive_summary']
                current_size += len(json.dumps(data['executive_summary']))

            # Process remaining keys
            for key, value in data.items():
                if key in ['audit_metadata', 'executive_summary']:
                    continue

                value_size = len(json.dumps(value))

                # If adding this would exceed limit, finalize current shard
                if current_size + value_size > self.max_shard_size and current_shard:
                    shard_path = f"{prefix}_shard_{len(shards):03d}.json"
                    safe_write_json(current_shard, str(self.base_dir / shard_path))
                    shards.append({
                        'path': shard_path,
                        'size': current_size,
                        'keys': list(current_shard.keys())
                    })
                    current_shard = {}
                    current_size = 0

                current_shard[key] = value
                current_size += value_size

        # Add final shard if not empty
        if current_shard:
            shard_path = f"{prefix}_shard_{len(shards):03d}.json"
            safe_write_json(current_shard, str(self.base_dir / shard_path))
            shards.append({
                'path': shard_path,
                'size': current_size,
                'keys': list(current_shard.keys())
            })

        return shards

    def _generate_index(self, shards: List[Dict[str, Any]], prefix: str) -> Dict[str, Any]:
        """
        Generate index file for efficient shard lookup
        """
        index = {
            'metadata': {
                'total_shards': len(shards),
                'prefix': prefix,
                'max_shard_size': self.max_shard_size
            },
            'shards': shards,
            'key_map': {}
        }

        # Build key-to-shard mapping
        for i, shard in enumerate(shards):
            for key in shard['keys']:
                index['key_map'][key] = i

        # Save index
        index_path = str(self.base_dir / f"{prefix}_index.json")
        safe_write_json(index, index_path)

        return index

    def query_shards(self, index_file: str, key: str) -> Any:
        """
        Query specific key from sharded data using index
        """
        try:
            index = safe_read_json(index_file)
            if not index:
                return None

            # Find shard containing the key
            if key not in index['key_map']:
                safe_print(f"[WARN] Key '{key}' not found in index")
                return None

            shard_index = index['key_map'][key]
            shard_info = index['shards'][shard_index]
            shard_path = str(self.base_dir / shard_info['path'])

            # Load and return the specific data
            shard_data = safe_read_json(shard_path)
            return shard_data.get(key) if shard_data else None

        except Exception as e:
            safe_print(f"[ERROR] Failed to query shard for key '{key}': {e}")
            return None

    def create_ldjson(self, input_file: str, output_file: str) -> None:
        """
        Convert JSON to line-delimited JSON for streaming
        """
        try:
            with open(input_file, 'r', encoding='utf-8', errors='replace') as f:
                data = json.load(f)

            with open(output_file, 'w', encoding='utf-8', errors='replace') as f:
                if isinstance(data, dict):
                    # Write each top-level key as a line
                    for key, value in data.items():
                        line = json.dumps({key: value}, ensure_ascii=True)
                        f.write(line + '\n')
                elif isinstance(data, list):
                    # Write each item as a line
                    for item in data:
                        line = json.dumps(item, ensure_ascii=True)
                        f.write(line + '\n')
                else:
                    # Single value
                    line = json.dumps(data, ensure_ascii=True)
                    f.write(line + '\n')

            safe_print(f"[OK] Created LDJSON: {output_file}")

        except Exception as e:
            safe_print(f"[ERROR] Failed to create LDJSON: {e}")
            raise


def main():
    """
    Main function to shard existing audit report
    """
    manager = AuditShardManager()

    # Shard the large audit report
    audit_file = "discovery/audit_report.json"
    if os.path.exists(audit_file):
        try:
            # Create sharded version
            index = manager.shard_large_json(audit_file, "audit_report")
            safe_print(f"[OK] Audit report sharded successfully")

            # Create LDJSON version
            manager.create_ldjson(audit_file, "discovery/audit_report.ldjson")

            # Test query functionality
            test_key = 'executive_summary'
            result = manager.query_shards("discovery/audit_report_index.json", test_key)
            if result:
                safe_print(f"[OK] Query test successful for key: {test_key}")

        except Exception as e:
            safe_print(f"[ERROR] Sharding failed: {e}")
    else:
        safe_print(f"[WARN] Audit report not found: {audit_file}")


if __name__ == "__main__":
    main()