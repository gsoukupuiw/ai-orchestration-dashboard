"""
Stabilized discovery and report scripts with pure ASCII logging
Refactored for UTF-8 file I/O and deterministic ordering
"""

import sys
import os

# Add utils to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json, safe_read_json, setup_utf8_environment

# Setup UTF-8 environment
setup_utf8_environment()


def fix_manifest_generator():
    """Fix manifest_generator.py to use safe_io"""
    safe_print("[INFO] Fixing manifest_generator.py...")

    try:
        # Read current file
        with open("discovery/manifest_generator.py", "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        # Replace all print statements with safe_print equivalents
        replacements = [
            ('print("🔍 Discovering system components...")', 'safe_print("[SEARCH] Discovering system components...")'),
            ('print("  ✅ Repositories discovered")', 'safe_print("  [OK] Repositories discovered")'),
            ('print("  ✅ Services discovered")', 'safe_print("  [OK] Services discovered")'),
            ('print("  ✅ Containers discovered")', 'safe_print("  [OK] Containers discovered")'),
            ('print("  ✅ MCP endpoints discovered")', 'safe_print("  [OK] MCP endpoints discovered")'),
            ('print("  ✅ LiteLLM config discovered")', 'safe_print("  [OK] LiteLLM config discovered")'),
            ('print("  ✅ Knowledge bases discovered")', 'safe_print("  [OK] Knowledge bases discovered")'),
            ('print("  ✅ Monitoring endpoints discovered")', 'safe_print("  [OK] Monitoring endpoints discovered")'),
            ('print("  ✅ Code structure analyzed")', 'safe_print("  [OK] Code structure analyzed")'),
            ('print("  ✅ Health summary generated")', 'safe_print("  [OK] Health summary generated")'),
            ('print(f"💾 Manifest saved to {output_path}")', 'safe_print(f"[OK] Manifest saved to {output_path}")'),
            ('print("\\n📊 DISCOVERY SUMMARY:")', 'safe_print("\\n[SUMMARY] DISCOVERY SUMMARY:")'),
            ('print(f"  🏠 System: {manifest[\'discovery_metadata\'][\'system_info\'].get(\'hostname\', \'unknown\')}")', 'safe_print(f"  [STATS] System: {manifest[\'discovery_metadata\'][\'system_info\'].get(\'hostname\', \'unknown\')}")'),
            ('print(f"  📁 Repositories: {len(manifest[\'repositories\'])}")', 'safe_print(f"  [STATS] Repositories: {len(manifest[\'repositories\'])}")'),
            ('print(f"  🔧 Services: {len(manifest[\'services\'])}")', 'safe_print(f"  [STATS] Services: {len(manifest[\'services\'])}")'),
            ('print(f"  📦 Containers: {len(manifest[\'containers\'])}")', 'safe_print(f"  [STATS] Containers: {len(manifest[\'containers\'])}")'),
            ('print(f"  🔌 MCP Endpoints: {len(manifest[\'mcp_endpoints\'])}")', 'safe_print(f"  [STATS] MCP Endpoints: {len(manifest[\'mcp_endpoints\'])}")'),
            ('print(f"  📡 Monitoring: {len(manifest[\'monitoring_endpoints\'])}")', 'safe_print(f"  [STATS] Monitoring: {len(manifest[\'monitoring_endpoints\'])}")'),
            ('print(f"  💾 Knowledge Bases: {len(manifest[\'knowledge_bases\'])}")', 'safe_print(f"  [STATS] Knowledge Bases: {len(manifest[\'knowledge_bases\'])}")'),
            ('print(f"  📄 Python Files: {manifest[\'code_analysis\'].get(\'code_files\', 0)}")', 'safe_print(f"  [STATS] Python Files: {manifest[\'code_analysis\'].get(\'code_files\', 0)}")'),
            ('print(f"  📝 Lines of Code: {manifest[\'code_analysis\'].get(\'total_python_loc\', 0):,}")', 'safe_print(f"  [STATS] Lines of Code: {manifest[\'code_analysis\'].get(\'total_python_loc\', 0):,}")'),
            ('print(f"  🏥 Health Score: {manifest[\'health_summary\'].get(\'overall_health_score\', 0)}/100")', 'safe_print(f"  [STATS] Health Score: {manifest[\'health_summary\'].get(\'overall_health_score\', 0)}/100")')
        ]

        # Apply replacements
        for old, new in replacements:
            content = content.replace(old, new)

        # Add safe_io import
        import_addition = """
# Add utils to path for safe_io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json
"""

        # Find import section and add safe_io import
        if "from utils.safe_io import" not in content:
            import_line = "import socket"
            content = content.replace(import_line, import_line + import_addition)

        # Write fixed file
        with open("discovery/manifest_generator.py", "w", encoding="utf-8", errors="replace") as f:
            f.write(content)

        safe_print("[OK] manifest_generator.py fixed")

    except Exception as e:
        safe_print(f"[ERROR] Failed to fix manifest_generator.py: {e}")


def fix_final_audit_report():
    """Fix final_audit_report.py to use safe_io"""
    safe_print("[INFO] Fixing final_audit_report.py...")

    try:
        # Read current file
        with open("discovery/final_audit_report.py", "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        # Replace print statements with safe_print
        replacements = [
            ('print("\\nAUDIT REPORT GENERATED:")', 'safe_print("\\n[OK] AUDIT REPORT GENERATED:")'),
            ('print(f"• Full report: {report_path}")', 'safe_print(f"[OK] Full report: {report_path}")'),
            ('print(f"• Summary: {summary_path}")', 'safe_print(f"[OK] Summary: {summary_path}")'),
            ('print(summary)', 'safe_print(summary)'),
            ('with open(filepath, \'w\', encoding=\'utf-8\') as f:', 'safe_write_json(report, filepath)'),
            ('json.dump(report, f, indent=2, ensure_ascii=True)', '# Using safe_write_json instead')
        ]

        # Apply replacements
        for old, new in replacements:
            content = content.replace(old, new)

        # Add safe_io import if not present
        import_addition = """
# Add utils to path for safe_io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json
"""

        if "from utils.safe_io import" not in content:
            # Find a good place to add imports
            import_line = "from pathlib import Path"
            content = content.replace(import_line, import_line + import_addition)

        # Write fixed file
        with open("discovery/final_audit_report.py", "w", encoding="utf-8", errors="replace") as f:
            f.write(content)

        safe_print("[OK] final_audit_report.py fixed")

    except Exception as e:
        safe_print(f"[ERROR] Failed to fix final_audit_report.py: {e}")


def fix_automated_analysis():
    """Fix automated_analysis.py to use safe_io"""
    safe_print("[INFO] Fixing automated_analysis.py...")

    try:
        # Read current file
        with open("discovery/automated_analysis.py", "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        # Replace print statements with safe_print equivalents
        replacements = [
            ('print("🔍 Starting comprehensive analysis...")', 'safe_print("[SEARCH] Starting comprehensive analysis...")'),
            ('print("✅ Analysis complete!")', 'safe_print("[OK] Analysis complete!")'),
            ('print(f"💾 Results saved to {output_file}")', 'safe_print(f"[OK] Results saved to {output_file}")'),
            ('print(f"📊 Summary:")', 'safe_print("[SUMMARY] Analysis Summary:")'),
            ('print(f"  📄 Files analyzed: {analysis_results.get(\'files_analyzed\', 0)}")', 'safe_print(f"  [STATS] Files analyzed: {analysis_results.get(\'files_analyzed\', 0)}")'),
            ('print(f"  ⚠️  Issues found: {len(analysis_results.get(\'issues_detected\', []))}")', 'safe_print(f"  [WARN] Issues found: {len(analysis_results.get(\'issues_detected\', []))}")'),
        ]

        # Apply replacements
        for old, new in replacements:
            content = content.replace(old, new)

        # Add safe_io import if not present
        import_addition = """
# Add utils to path for safe_io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.safe_io import safe_print, safe_write_json
"""

        if "from utils.safe_io import" not in content:
            # Find appropriate place for import
            import_line = "from typing import Dict, List, Any, Optional"
            content = content.replace(import_line, import_line + import_addition)

        # Write fixed file
        with open("discovery/automated_analysis.py", "w", encoding="utf-8", errors="replace") as f:
            f.write(content)

        safe_print("[OK] automated_analysis.py fixed")

    except Exception as e:
        safe_print(f"[ERROR] Failed to fix automated_analysis.py: {e}")


def create_progress_log():
    """Create progress logging utility"""
    safe_print("[INFO] Creating progress logging utility...")

    progress_content = '''"""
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
        log_line = f"[{timestamp}] +{elapsed:.1f}s {message}\\n"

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
'''

    try:
        with open("discovery/progress_logger.py", "w", encoding="utf-8", errors="replace") as f:
            f.write(progress_content)
        safe_print("[OK] Progress logger created")
    except Exception as e:
        safe_print(f"[ERROR] Failed to create progress logger: {e}")


def main():
    """Main stabilization function"""
    safe_print("[INFO] Stabilizing discovery scripts...")

    # Fix all discovery scripts
    fix_manifest_generator()
    fix_final_audit_report()
    fix_automated_analysis()

    # Create utilities
    create_progress_log()

    safe_print("[OK] Discovery scripts stabilized")


if __name__ == "__main__":
    main()