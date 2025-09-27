"""
Safe I/O utilities for cross-platform Unicode handling
Fixes encoding issues on Windows (cp1252) and enforces UTF-8
"""

import sys
import os
import json
from typing import Any, Dict, List, Optional
from pathlib import Path


def safe_print(*args, **kwargs) -> None:
    """
    Safe print that handles Unicode on Windows without crashing
    Replaces non-ASCII characters with ASCII equivalents
    """
    try:
        # Convert all args to strings and sanitize
        sanitized_args = []
        for arg in args:
            text = str(arg)
            # Replace common Unicode symbols with ASCII equivalents
            text = text.replace('✅', '[OK]')
            text = text.replace('❌', '[FAIL]')
            text = text.replace('⚠️', '[WARN]')
            text = text.replace('🔍', '[SEARCH]')
            text = text.replace('📊', '[STATS]')
            text = text.replace('🔒', '[SECURE]')
            text = text.replace('🚀', '[LAUNCH]')
            text = text.replace('⭐', '[STAR]')
            text = text.replace('💡', '[IDEA]')
            text = text.replace('🛠️', '[TOOL]')
            # Remove any remaining non-ASCII characters
            text = text.encode('ascii', errors='replace').decode('ascii')
            sanitized_args.append(text)

        print(*sanitized_args, **kwargs)
    except UnicodeEncodeError:
        # Fallback: convert everything to ASCII
        ascii_args = [str(arg).encode('ascii', errors='replace').decode('ascii') for arg in args]
        print(*ascii_args, **kwargs)


def safe_write_json(data: Dict[str, Any], filepath: str, indent: int = 2) -> None:
    """
    Safe JSON writing with UTF-8 encoding and error handling
    """
    try:
        with open(filepath, 'w', encoding='utf-8', errors='replace') as f:
            json.dump(data, f, indent=indent, ensure_ascii=True)
    except Exception as e:
        safe_print(f"[ERROR] Failed to write JSON to {filepath}: {e}")
        raise


def safe_read_json(filepath: str) -> Optional[Dict[str, Any]]:
    """
    Safe JSON reading with UTF-8 encoding and error handling
    """
    try:
        with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
            return json.load(f)
    except Exception as e:
        safe_print(f"[ERROR] Failed to read JSON from {filepath}: {e}")
        return None


def safe_write_text(content: str, filepath: str) -> None:
    """
    Safe text writing with UTF-8 encoding
    """
    try:
        with open(filepath, 'w', encoding='utf-8', errors='replace') as f:
            f.write(content)
    except Exception as e:
        safe_print(f"[ERROR] Failed to write text to {filepath}: {e}")
        raise


def safe_read_text(filepath: str) -> Optional[str]:
    """
    Safe text reading with UTF-8 encoding
    """
    try:
        with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
            return f.read()
    except Exception as e:
        safe_print(f"[ERROR] Failed to read text from {filepath}: {e}")
        return None


def setup_utf8_environment() -> None:
    """
    Configure Python environment for UTF-8 on Windows
    """
    # Set environment variables for UTF-8
    os.environ['PYTHONUTF8'] = '1'
    os.environ['PYTHONIOENCODING'] = 'utf-8'

    # Reconfigure stdout/stderr if needed
    if sys.platform == 'win32':
        import codecs
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
        except AttributeError:
            # Python < 3.7 fallback
            sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, errors='replace')
            sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, errors='replace')


def ensure_directory(path: str) -> None:
    """
    Ensure directory exists, create if needed
    """
    Path(path).mkdir(parents=True, exist_ok=True)


def get_safe_filename(filename: str) -> str:
    """
    Convert filename to ASCII-safe version for cross-platform compatibility
    """
    # Replace problematic characters
    safe_name = filename.replace(':', '_').replace('/', '_').replace('\\', '_')
    safe_name = safe_name.replace('?', '_').replace('*', '_').replace('<', '_')
    safe_name = safe_name.replace('>', '_').replace('|', '_').replace('"', '_')

    # Encode to ASCII
    return safe_name.encode('ascii', errors='replace').decode('ascii')