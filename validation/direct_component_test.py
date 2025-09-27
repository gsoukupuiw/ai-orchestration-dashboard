"""
Module: direct_component_test
Purpose: Direct empirical validation of claimed component implementations
Responsibilities: Import testing, API verification, functionality assessment
Key Dependencies: All claimed implementation modules
Interfaces: Direct module imports with exception handling
Invariants: Tests must provide clear pass/fail status for each component
Assumptions: Components exist as Python modules in specified paths
Known Limitations: Tests only verify importability and basic instantiation
"""

import sys
import os
import traceback
from pathlib import Path

# Add project to path
sys.path.insert(0, 'C:\\AI_Orchestration')

def test_component(name, import_path, class_name=None):
    """Test individual component importability and instantiation"""
    print(f"\n{'='*60}")
    print(f"Testing: {name}")
    print(f"{'='*60}")
    
    try:
        # Attempt import
        module = __import__(import_path, fromlist=['*'])
        print(f"✓ Module imported successfully: {import_path}")
        
        # Check module content
        attributes = [attr for attr in dir(module) if not attr.startswith('_')]
        print(f"  - Found {len(attributes)} public attributes/classes")
        
        # If class specified, attempt instantiation
        if class_name:
            if hasattr(module, class_name):
                cls = getattr(module, class_name)
                print(f"✓ Class found: {class_name}")
                
                # Check if it's actually a class
                if isinstance(cls, type):
                    # Check for required methods
                    methods = [m for m in dir(cls) if not m.startswith('_') and callable(getattr(cls, m, None))]
                    print(f"  - Class has {len(methods)} public methods")
                    
                    # Try to check docstring
                    if cls.__doc__:
                        first_line = cls.__doc__.strip().split('\n')[0]
                        print(f"  - Docstring: {first_line[:80]}...")
                else:
                    print(f"⚠ {class_name} is not a class")
            else:
                print(f"✗ Class not found: {class_name}")
                return False
        
        return True
        
    except ImportError as e:
        print(f"✗ Import failed: {e}")
        return False
    except Exception as e:
        print(f"✗ Unexpected error: {e}")
        traceback.print_exc()
        return False

def test_file_content(filepath):
    """Check if file has substantial content"""
    print(f"\n{'='*60}")
    print(f"Analyzing: {filepath}")
    print(f"{'='*60}")
    
    path = Path(filepath)
    
    if not path.exists():
        print(f"✗ File does not exist: {filepath}")
        return False
    
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        lines = content.split('\n')
        non_empty_lines = [line for line in lines if line.strip()]
        code_lines = [line for line in non_empty_lines if not line.strip().startswith('#')]
        
        # Check for actual implementation vs stub
        has_classes = 'class ' in content
        has_functions = 'def ' in content
        has_imports = 'import ' in content
        has_docstrings = '"""' in content or "'''" in content
        
        print(f"  File size: {path.stat().st_size:,} bytes")
        print(f"  Total lines: {len(lines)}")
        print(f"  Non-empty lines: {len(non_empty_lines)}")
        print(f"  Code lines (non-comment): {len(code_lines)}")
        print(f"  Has classes: {has_classes}")
        print(f"  Has functions: {has_functions}")
        print(f"  Has imports: {has_imports}")
        print(f"  Has docstrings: {has_docstrings}")
        
        # Check for specific patterns indicating real implementation
        implementation_indicators = [
            ('Redis integration', 'redis' in content.lower()),
            ('Async/await usage', 'async def' in content),
            ('Error handling', 'try:' in content and 'except' in content),
            ('Logging', 'logger' in content or 'logging' in content),
            ('Type hints', '->' in content or ': ' in content),
            ('Prometheus metrics', 'prometheus' in content.lower()),
            ('Docker usage', 'docker' in content.lower()),
        ]
        
        print("\n  Implementation indicators:")
        for indicator, present in implementation_indicators:
            status = "✓" if present else "✗"
            print(f"    {status} {indicator}")
        
        # Determine if it's a real implementation
        if len(code_lines) > 100 and has_classes and has_functions:
            print(f"\n✓ Appears to be a substantial implementation")
            return True
        elif len(code_lines) > 50:
            print(f"\n⚠ Partial implementation detected")
            return True
        else:
            print(f"\n✗ Appears to be a stub or minimal implementation")
            return False
            
    except Exception as e:
        print(f"✗ Error reading file: {e}")
        return False

def test_dependencies():
    """Test if required dependencies are installed"""
    print(f"\n{'='*60}")
    print("Testing Dependencies")
    print(f"{'='*60}")
    
    dependencies = [
        'httpx', 'pydantic', 'docker', 'psutil', 'fastapi', 'uvicorn',
        'prometheus_client', 'redis', 'websockets'
    ]
    
    missing = []
    for dep in dependencies:
        try:
            __import__(dep)
            print(f"✓ {dep}")
        except ImportError:
            print(f"✗ {dep} - NOT INSTALLED")
            missing.append(dep)
    
    if missing:
        print(f"\n⚠ Missing dependencies: {', '.join(missing)}")
        print(f"  Install with: pip install {' '.join(missing)}")
    
    return len(missing) == 0

def main():
    """Execute comprehensive component validation"""
    print("="*80)
    print("DIRECT COMPONENT VALIDATION TEST")
    print("="*80)
    
    results = {}
    
    # Test dependencies first
    results['dependencies'] = test_dependencies()
    
    # Test claimed implementations
    components = [
        ('LangGraph Orchestrator', 'orchestrator.langgraph_orchestrator', 'LangGraphOrchestrator'),
        ('Hybrid Knowledge Base', 'knowledge_base.hybrid_knowledge_base', 'HybridKnowledgeBase'),
        ('Security Manager', 'security.security_manager', 'SecurityManager'),
        ('MCP Protocol Server', 'mcp_servers.mcp_protocol_server', 'MCPProtocolServer'),
        ('Sandbox Manager', 'sandboxes.sandbox_manager', 'SandboxManager'),
    ]
    
    for name, import_path, class_name in components:
        results[name] = test_component(name, import_path, class_name)
    
    # Test file content
    files = [
        'C:\\AI_Orchestration\\orchestrator\\langgraph_orchestrator.py',
        'C:\\AI_Orchestration\\knowledge_base\\hybrid_knowledge_base.py',
        'C:\\AI_Orchestration\\security\\security_manager.py',
        'C:\\AI_Orchestration\\config\\litellm_config.yaml',
    ]
    
    for filepath in files:
        test_file_content(filepath)
    
    # Summary
    print(f"\n{'='*80}")
    print("VALIDATION SUMMARY")
    print(f"{'='*80}")
    
    total_tests = len(results)
    passed = sum(1 for v in results.values() if v)
    failed = total_tests - passed
    
    print(f"Total components tested: {total_tests}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Success rate: {(passed/total_tests)*100:.1f}%")
    
    print("\nComponent Status:")
    for component, status in results.items():
        status_icon = "✓" if status else "✗"
        print(f"  {status_icon} {component}")
    
    # Critical assessment
    if passed == total_tests:
        print("\n✓ All components appear to be implemented")
    elif passed > total_tests * 0.5:
        print("\n⚠ Partial implementation detected - some components missing or incomplete")
    else:
        print("\n✗ Critical implementation gaps - system not ready for production")
    
    return passed == total_tests

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
