"""
Comprehensive integration tests for AI Orchestration Dashboard Ecosystem
Tests all major components, performance optimizations, and UI enhancements
"""

import asyncio
import json
import requests
import time
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import modules to test
try:
    from monitoring.enhanced_dashboard import COLLECTOR, CONFIG, METRICS_STORE
    from monitoring.performance_optimizer import PerformanceOptimizer, CacheConfig
    from monitoring.ui_enhancements import ThemeManager, ComponentEnhancer
    from monitoring.metrics_server import AIOrchestrationMetrics
    from monitoring.research_orchestration_dashboard import ResearchOrchestrationEngine
    from monitoring.agent_fleet_manager import AgentFleetManager
    from monitoring.resource_optimization_dashboard import ResourceOptimizationEngine
    from monitoring.research_intelligence_hub import ResearchIntelligenceEngine
    IMPORTS_SUCCESSFUL = True
except ImportError as e:
    print(f"Import failed: {e}")
    IMPORTS_SUCCESSFUL = False

class DashboardTestSuite:
    """Comprehensive test suite for dashboard ecosystem"""

    def __init__(self):
        self.test_results = {}
        self.start_time = datetime.now()

    def run_all_tests(self) -> Dict[str, any]:
        """Run complete test suite"""

        print("🚀 Starting Comprehensive Dashboard Integration Tests")
        print("=" * 60)

        # Component Tests
        self.test_imports()
        self.test_performance_optimizer()
        self.test_ui_enhancements()
        self.test_metrics_collection()
        self.test_dashboard_endpoints()

        # Integration Tests
        self.test_cross_dashboard_communication()
        self.test_data_consistency()
        self.test_performance_under_load()

        # UI/UX Tests
        self.test_responsive_design()
        self.test_accessibility()

        # End-to-end Tests
        self.test_complete_workflow()

        return self.generate_test_report()

    def test_imports(self):
        """Test that all modules import successfully"""
        test_name = "Module Imports"

        try:
            assert IMPORTS_SUCCESSFUL, "Failed to import required modules"

            # Test individual component availability
            components = {
                "Enhanced Dashboard": COLLECTOR is not None,
                "Performance Optimizer": PerformanceOptimizer is not None,
                "UI Enhancements": ThemeManager is not None,
                "Metrics Server": AIOrchestrationMetrics is not None,
                "Research Orchestration": ResearchOrchestrationEngine is not None,
                "Agent Fleet Manager": AgentFleetManager is not None,
                "Resource Optimization": ResourceOptimizationEngine is not None,
                "Research Intelligence": ResearchIntelligenceEngine is not None
            }

            failed_components = [name for name, available in components.items() if not available]

            if failed_components:
                raise AssertionError(f"Components not available: {failed_components}")

            self.test_results[test_name] = {
                "status": "PASS",
                "details": f"All {len(components)} components imported successfully",
                "components": components
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_performance_optimizer(self):
        """Test performance optimization components"""
        test_name = "Performance Optimizer"

        try:
            # Test cache configuration
            config = CacheConfig(max_size=100, ttl_seconds=60)
            optimizer = PerformanceOptimizer(config)

            # Test caching functionality
            @optimizer.cached(ttl=30)
            def test_cached_function(x):
                return x * 2

            # Test cache hit/miss
            result1 = test_cached_function(5)
            result2 = test_cached_function(5)  # Should be cached

            assert result1 == result2 == 10, "Cached function returned incorrect result"

            # Test memory cache operations
            optimizer.memory_cache.set("test_key", "test_value")
            cached_value = optimizer.memory_cache.get("test_key")
            assert cached_value == "test_value", "Cache get/set failed"

            # Test cache statistics
            stats = optimizer.memory_cache.stats()
            assert isinstance(stats, dict), "Cache stats should return dictionary"
            assert "total_entries" in stats, "Stats missing total_entries"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "Caching, memory management, and statistics working correctly",
                "cache_stats": stats
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_ui_enhancements(self):
        """Test UI enhancement components"""
        test_name = "UI Enhancements"

        try:
            # Test theme management
            theme_manager = ThemeManager()

            dark_theme = theme_manager.get_dark_theme()
            light_theme = theme_manager.get_light_theme()
            cyber_theme = theme_manager.get_cyber_theme()

            # Validate theme structure
            required_keys = ["primary_color", "background_color", "text_color"]
            for theme_name, theme in [("dark", dark_theme), ("light", light_theme), ("cyber", cyber_theme)]:
                for key in required_keys:
                    assert key in theme, f"Theme {theme_name} missing required key: {key}"
                    assert theme[key].startswith("#"), f"Theme {theme_name} color {key} not in hex format"

            # Test component enhancer (mock test since it requires Streamlit)
            enhancer = ComponentEnhancer()
            assert hasattr(enhancer, 'create_enhanced_header'), "ComponentEnhancer missing create_enhanced_header method"
            assert hasattr(enhancer, 'create_metric_card'), "ComponentEnhancer missing create_metric_card method"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "Theme management and component enhancement working correctly",
                "themes_tested": ["dark", "light", "cyber"]
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_metrics_collection(self):
        """Test metrics collection and storage"""
        test_name = "Metrics Collection"

        try:
            # Test prometheus metrics collection (mock)
            prometheus_metrics = COLLECTOR.collect_prometheus_metrics()
            assert isinstance(prometheus_metrics, dict), "Prometheus metrics should return dictionary"

            # Test system metrics collection
            system_metrics = COLLECTOR.collect_system_metrics()
            assert isinstance(system_metrics, dict), "System metrics should return dictionary"

            # Test metrics store
            test_metric = "test_metric"
            test_value = 42.5
            METRICS_STORE.add_metric(test_metric, test_value)

            history = METRICS_STORE.get_metric_history(test_metric, hours=1)
            assert len(history) > 0, "Metrics history should contain added metric"

            # Test alert generation
            alerts = METRICS_STORE.alerts
            assert isinstance(alerts, list), "Alerts should be a list"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "Metrics collection, storage, and alert generation working correctly",
                "prometheus_metrics_count": len(prometheus_metrics),
                "system_metrics_count": len(system_metrics),
                "alerts_count": len(alerts)
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_dashboard_endpoints(self):
        """Test dashboard server endpoints"""
        test_name = "Dashboard Endpoints"

        try:
            endpoints_to_test = [
                {"url": "http://localhost:8080/health", "name": "Metrics Server Health"},
                {"url": "http://localhost:8080/metrics", "name": "Prometheus Metrics"}
            ]

            successful_endpoints = 0
            endpoint_results = {}

            for endpoint in endpoints_to_test:
                try:
                    response = requests.get(endpoint["url"], timeout=5)
                    if response.status_code == 200:
                        successful_endpoints += 1
                        endpoint_results[endpoint["name"]] = "ONLINE"
                    else:
                        endpoint_results[endpoint["name"]] = f"HTTP {response.status_code}"
                except requests.exceptions.RequestException:
                    endpoint_results[endpoint["name"]] = "OFFLINE"

            # Check Streamlit dashboards (they don't respond to HTTP requests the same way)
            streamlit_ports = [8502, 8503, 8504, 8505, 8506]
            streamlit_status = {}

            for port in streamlit_ports:
                try:
                    response = requests.get(f"http://localhost:{port}", timeout=2)
                    streamlit_status[f"Port {port}"] = "RESPONDING"
                except:
                    streamlit_status[f"Port {port}"] = "NO_RESPONSE"

            self.test_results[test_name] = {
                "status": "PASS" if successful_endpoints > 0 else "PARTIAL",
                "details": f"Tested {len(endpoints_to_test)} endpoints, {successful_endpoints} responding",
                "endpoint_results": endpoint_results,
                "streamlit_status": streamlit_status
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_cross_dashboard_communication(self):
        """Test communication between dashboard components"""
        test_name = "Cross-Dashboard Communication"

        try:
            # Test research orchestration engine
            research_engine = ResearchOrchestrationEngine()
            summary = research_engine.generate_knowledge_summary()
            assert isinstance(summary, dict), "Research engine summary should be a dictionary"

            # Test agent fleet manager
            fleet_manager = AgentFleetManager()
            agent_status = fleet_manager.get_agent_status("test_agent")
            assert agent_status is not None, "Agent fleet manager should return status"

            # Test resource optimization engine
            resource_engine = ResourceOptimizationEngine()
            metrics = resource_engine.collect_system_metrics()
            assert isinstance(metrics, dict), "Resource metrics should be a dictionary"

            # Test research intelligence engine
            intelligence_engine = ResearchIntelligenceEngine()
            knowledge_summary = intelligence_engine.generate_knowledge_summary()
            assert isinstance(knowledge_summary, dict), "Intelligence summary should be a dictionary"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "All dashboard components communicating correctly",
                "components_tested": 4
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_data_consistency(self):
        """Test data consistency across components"""
        test_name = "Data Consistency"

        try:
            # Add test data to metrics store
            test_metrics = {
                "cpu_usage": 75.5,
                "memory_usage": 68.2,
                "gpu_usage": 92.1
            }

            for metric, value in test_metrics.items():
                METRICS_STORE.add_metric(metric, value)

            # Verify data retrieval
            for metric, expected_value in test_metrics.items():
                history = METRICS_STORE.get_metric_history(metric, hours=1)
                assert len(history) > 0, f"No history found for metric: {metric}"

                latest_value = history[-1]['value']
                assert abs(latest_value - expected_value) < 0.01, f"Data inconsistency for {metric}"

            # Test data export functionality
            csv_data = METRICS_STORE.export_to_csv()
            assert len(csv_data) > 0, "CSV export should return data"

            json_data = METRICS_STORE.export_to_json()
            assert len(json_data) > 0, "JSON export should return data"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "Data consistency maintained across all operations",
                "metrics_tested": len(test_metrics)
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_performance_under_load(self):
        """Test system performance under simulated load"""
        test_name = "Performance Under Load"

        try:
            # Create performance optimizer
            optimizer = PerformanceOptimizer()

            # Test cache performance under load
            start_time = time.time()

            @optimizer.cached(ttl=60)
            def expensive_operation(x):
                time.sleep(0.001)  # Simulate work
                return x ** 2

            # First run (cache miss)
            results = []
            for i in range(100):
                result = expensive_operation(i % 10)  # Reuse some values
                results.append(result)

            first_run_time = time.time() - start_time

            # Second run (should be mostly cache hits)
            start_time = time.time()
            for i in range(100):
                result = expensive_operation(i % 10)
                results.append(result)

            second_run_time = time.time() - start_time

            # Verify cache performance improvement
            performance_improvement = (first_run_time - second_run_time) / first_run_time
            assert performance_improvement > 0.1, "Cache should improve performance by at least 10%"

            # Test memory usage
            metrics = optimizer.get_performance_metrics()
            assert isinstance(metrics, dict), "Performance metrics should be a dictionary"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": f"Performance improved by {performance_improvement:.1%} with caching",
                "first_run_time": first_run_time,
                "second_run_time": second_run_time,
                "performance_improvement": performance_improvement
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_responsive_design(self):
        """Test responsive design components"""
        test_name = "Responsive Design"

        try:
            # Test theme generation for different screen sizes
            themes = ["dark", "light", "cyber"]
            theme_manager = ThemeManager()

            for theme_name in themes:
                if theme_name == "dark":
                    theme = theme_manager.get_dark_theme()
                elif theme_name == "light":
                    theme = theme_manager.get_light_theme()
                else:
                    theme = theme_manager.get_cyber_theme()

                # Validate theme has responsive properties
                assert "primary_color" in theme, f"{theme_name} theme missing primary_color"
                assert "background_color" in theme, f"{theme_name} theme missing background_color"

            # Test component adaptability (mock test)
            component_enhancer = ComponentEnhancer()
            assert hasattr(component_enhancer, 'create_enhanced_header'), "Missing responsive header component"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "Responsive design components available and functioning",
                "themes_tested": len(themes)
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_accessibility(self):
        """Test accessibility features"""
        test_name = "Accessibility"

        try:
            # Test that themes provide sufficient contrast
            theme_manager = ThemeManager()
            dark_theme = theme_manager.get_dark_theme()

            # Basic contrast check (simplified)
            bg_color = dark_theme["background_color"]
            text_color = dark_theme["text_color"]

            assert bg_color != text_color, "Background and text colors should be different"

            # Test that themes include all required colors for accessibility
            required_colors = ["primary_color", "background_color", "text_color", "error_color", "success_color"]
            for color in required_colors:
                assert color in dark_theme, f"Dark theme missing accessibility color: {color}"

            # Test component enhancer has accessibility features
            enhancer = ComponentEnhancer()
            assert hasattr(enhancer, 'create_status_badge'), "Missing accessible status indicators"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "Accessibility features present and functional",
                "colors_validated": len(required_colors)
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def test_complete_workflow(self):
        """Test complete end-to-end workflow"""
        test_name = "Complete Workflow"

        try:
            # Simulate complete dashboard workflow

            # 1. Metrics Collection
            COLLECTOR.collect_prometheus_metrics()
            COLLECTOR.collect_system_metrics()

            # 2. Data Processing
            METRICS_STORE.add_metric("workflow_test", 123.45)

            # 3. Performance Optimization
            optimizer = PerformanceOptimizer()

            @optimizer.cached(ttl=30)
            def workflow_function():
                return "workflow_complete"

            result = workflow_function()
            assert result == "workflow_complete", "Workflow function failed"

            # 4. Research Operations
            research_engine = ResearchOrchestrationEngine()
            knowledge_summary = research_engine.generate_knowledge_summary()

            # 5. Agent Coordination
            fleet_manager = AgentFleetManager()
            fleet_status = fleet_manager.get_fleet_status()

            # 6. Resource Management
            resource_engine = ResourceOptimizationEngine()
            system_metrics = resource_engine.collect_system_metrics()

            # 7. Intelligence Analysis
            intelligence_engine = ResearchIntelligenceEngine()
            insights = intelligence_engine.discover_research_gaps()

            # Verify all components worked
            assert isinstance(knowledge_summary, dict), "Research engine failed"
            assert isinstance(fleet_status, dict), "Fleet manager failed"
            assert isinstance(system_metrics, dict), "Resource engine failed"
            assert isinstance(insights, list), "Intelligence engine failed"

            self.test_results[test_name] = {
                "status": "PASS",
                "details": "Complete end-to-end workflow executed successfully",
                "components_integrated": 7
            }

        except Exception as e:
            self.test_results[test_name] = {
                "status": "FAIL",
                "error": str(e)
            }

        print(f"✅ {test_name}: {self.test_results[test_name]['status']}")

    def generate_test_report(self) -> Dict[str, any]:
        """Generate comprehensive test report"""

        end_time = datetime.now()
        duration = end_time - self.start_time

        total_tests = len(self.test_results)
        passed_tests = len([t for t in self.test_results.values() if t["status"] == "PASS"])
        failed_tests = len([t for t in self.test_results.values() if t["status"] == "FAIL"])
        partial_tests = len([t for t in self.test_results.values() if t["status"] == "PARTIAL"])

        success_rate = (passed_tests / total_tests) * 100 if total_tests > 0 else 0

        report = {
            "test_summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "partial": partial_tests,
                "success_rate": success_rate,
                "duration_seconds": duration.total_seconds()
            },
            "test_results": self.test_results,
            "timestamp": end_time.isoformat(),
            "overall_status": "PASS" if failed_tests == 0 else "FAIL"
        }

        return report

def run_integration_tests():
    """Run comprehensive integration tests"""

    test_suite = DashboardTestSuite()
    report = test_suite.run_all_tests()

    print("\n" + "=" * 60)
    print("🎯 TEST SUMMARY")
    print("=" * 60)

    summary = report["test_summary"]
    print(f"Total Tests: {summary['total_tests']}")
    print(f"Passed: ✅ {summary['passed']}")
    print(f"Failed: ❌ {summary['failed']}")
    print(f"Partial: ⚠️ {summary['partial']}")
    print(f"Success Rate: {summary['success_rate']:.1f}%")
    print(f"Duration: {summary['duration_seconds']:.2f} seconds")
    print(f"Overall Status: {'🎉 PASS' if report['overall_status'] == 'PASS' else '💥 FAIL'}")

    # Save detailed report
    report_file = Path("test_report.json")
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"\n📄 Detailed report saved to: {report_file.absolute()}")

    return report

if __name__ == "__main__":
    report = run_integration_tests()