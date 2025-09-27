"""
Progress logging utility for discovery scripts
"""

import time
from datetime import datetime
from utils.safe_io import safe_write_text, safe_print


class ProgressLogger:
    """Progress logging for long-running discovery tasks"""

    def __init__(self, log_file: str = "discovery/progress.log"):
        self.log_file = log_file
        self.start_time = time.time()
        self.log_entry("Progress logging started")

    def log_entry(self, message: str) -> None:
        """Log a progress entry"""
        timestamp = datetime.now().isoformat()
        elapsed = time.time() - self.start_time
        log_line = f"[{timestamp}] +{elapsed:.1f}s {message}\n"

        # Append to log file
        try:
            with open(self.log_file, "a", encoding="utf-8", errors="replace") as f:
                f.write(log_line)
        except Exception:
            pass  # Fail silently for logging

        # Also print to console
        safe_print(f"[PROGRESS] {message}")

    def milestone(self, milestone: str, details: str = "") -> None:
        """Log a major milestone"""
        msg = f"MILESTONE: {milestone}"
        if details:
            msg += f" - {details}"
        self.log_entry(msg)

    def complete(self, summary: str = "") -> None:
        """Log completion"""
        total_time = time.time() - self.start_time
        msg = f"COMPLETE - Total time: {total_time:.1f}s"
        if summary:
            msg += f" - {summary}"
        self.log_entry(msg)
