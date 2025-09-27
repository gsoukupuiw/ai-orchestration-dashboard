#!/usr/bin/env python3
"""
Test Sandbox Execution Fix
Quick test to verify sandbox execution is working after fix
"""

import asyncio
import logging
from sandboxes.sandbox_manager import SandboxManager, ExecutionLanguage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_sandbox_execution():
    """Test sandbox execution with the fix"""
    print("Testing sandbox execution fix...")

    try:
        # Create sandbox manager
        sandbox_manager = SandboxManager()

        # Test Python code execution
        python_code = """
print("Hello from sandbox!")
with open("/tmp/test_file.txt", "w") as f:
    f.write("Test file created successfully!")

with open("/tmp/test_file.txt", "r") as f:
    content = f.read()
    print(f"File content: {content}")

import os
print(f"Working directory: {os.getcwd()}")
print(f"Temp directory contents: {os.listdir('/tmp')}")
"""

        print("Executing Python code in sandbox...")
        result = await sandbox_manager.execute_sandboxed(
            code=python_code,
            language=ExecutionLanguage.PYTHON
        )

        print(f"\nExecution Result:")
        print(f"Status: {result.status}")
        print(f"Exit Code: {result.exit_code}")
        print(f"Stdout: {result.stdout}")
        print(f"Stderr: {result.stderr}")
        print(f"Execution Time: {result.execution_time}s")
        print(f"Files Created: {result.files_created}")

        success = result.status.value == "completed" and result.exit_code == 0
        return success

    except Exception as e:
        print(f"Test failed with exception: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(test_sandbox_execution())
    print(f"\nSandbox execution test: {'PASSED' if success else 'FAILED'}")
    exit(0 if success else 1)