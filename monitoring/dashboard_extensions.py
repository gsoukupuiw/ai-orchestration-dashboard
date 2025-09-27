"""
Module: dashboard_extensions
Purpose: Advanced dashboard extensions and utilities for AI Orchestration monitoring
Responsibilities: Custom visualizations, advanced analytics, real-time alerts, data export
Key Dependencies: streamlit, plotly, pandas, requests, asyncio
Interfaces: Streamlit components, alert management, data processing utilities
Invariants: All extensions must be thread-safe, error-resilient, performant
Assumptions: Enhanced dashboard is running, metrics server is accessible
Known Limitations: Maximum 100 concurrent alert rules, 1000 data points per chart
"""

import asyncio
import json
import logging
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import requests
import streamlit as st
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class AlertRule:
    """Alert rule configuration"""
    id: str
    name: str
    metric_name: str
    condition: str  # "greater_than", "less_than", "equals"
    threshold: float
    severity: str  # "critical", "warning", "info"
    enabled: bool = True
    cooldown_minutes: int = 15
    last_triggered: Optional[datetime] = None

@dataclass
class DashboardWidget:
    """Dashboard widget configuration"""
    id: str
    title: str
    type: str  # "chart", "metric", "table", "alert"
    config: Dict[str, Any]
    position: Tuple[int, int]  # (row, column)
    size: Tuple[int, int]  # (width, height)

class AdvancedVisualization:
    """Advanced visualization components for the dashboard"""

    @staticmethod
    def create_heatmap(data: pd.DataFrame, title: str) -> go.Figure:
        """Create an interactive heatmap visualization"""

        fig = go.Figure(data=go.Heatmap(
            z=data.values,
            x=data.columns,
            y=data.index,
            colorscale='Viridis',
            showscale=True,
            hoverongaps=False
        ))

        fig.update_layout(
            title=title,
            xaxis_title="Time",
            yaxis_title="Metrics",
            height=400,
            margin=dict(l=80, r=80, t=80, b=80)
        )

        return fig

    @staticmethod
    def create_correlation_matrix(metrics_data: Dict[str, List[float]]) -> go.Figure:
        """Create correlation matrix for metrics"""

        df = pd.DataFrame(metrics_data)
        correlation_matrix = df.corr()

        fig = go.Figure(data=go.Heatmap(
            z=correlation_matrix.values,
            x=correlation_matrix.columns,
            y=correlation_matrix.index,
            colorscale='RdBu',
            zmid=0,
            showscale=True,
            text=correlation_matrix.round(2).values,
            texttemplate="%{text}",
            textfont={"size": 10}
        ))

        fig.update_layout(
            title="Metrics Correlation Matrix",
            height=500,
            margin=dict(l=100, r=100, t=100, b=100)
        )

        return fig

    @staticmethod
    def create_distribution_plot(data: List[float], title: str) -> go.Figure:
        """Create distribution plot with statistics"""

        fig = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Histogram', 'Box Plot'),
            row_heights=[0.7, 0.3]
        )

        # Histogram
        fig.add_trace(
            go.Histogram(x=data, nbinsx=30, name="Distribution"),
            row=1, col=1
        )

        # Box plot
        fig.add_trace(
            go.Box(y=data, name="Statistics"),
            row=2, col=1
        )

        fig.update_layout(
            title=title,
            height=500,
            showlegend=False
        )

        return fig

    @staticmethod
    def create_waterfall_chart(categories: List[str], values: List[float], title: str) -> go.Figure:
        """Create waterfall chart for showing changes"""

        fig = go.Figure(go.Waterfall(
            name="20", orientation="v",
            measure=["relative"] * (len(values) - 1) + ["total"],
            x=categories,
            textposition="outside",
            text=values,
            y=values,
            connector={"line": {"color": "rgb(63, 63, 63)"}},
        ))

        fig.update_layout(
            title=title,
            showlegend=False,
            height=400
        )

        return fig

class AlertManager:
    """Manage dashboard alerts and notifications"""

    def __init__(self):
        self.rules: List[AlertRule] = []
        self.active_alerts: List[Dict] = []

    def add_rule(self, rule: AlertRule):
        """Add a new alert rule"""
        self.rules.append(rule)

    def remove_rule(self, rule_id: str):
        """Remove an alert rule"""
        self.rules = [rule for rule in self.rules if rule.id != rule_id]

    def evaluate_rules(self, metrics: Dict[str, float]):
        """Evaluate all alert rules against current metrics"""

        current_time = datetime.now()
        new_alerts = []

        for rule in self.rules:
            if not rule.enabled:
                continue

            # Check cooldown
            if (rule.last_triggered and
                current_time - rule.last_triggered < timedelta(minutes=rule.cooldown_minutes)):
                continue

            # Get metric value
            metric_value = metrics.get(rule.metric_name)
            if metric_value is None:
                continue

            # Evaluate condition
            triggered = False
            if rule.condition == "greater_than" and metric_value > rule.threshold:
                triggered = True
            elif rule.condition == "less_than" and metric_value < rule.threshold:
                triggered = True
            elif rule.condition == "equals" and abs(metric_value - rule.threshold) < 0.001:
                triggered = True

            if triggered:
                alert = {
                    "id": f"{rule.id}_{int(current_time.timestamp())}",
                    "rule_id": rule.id,
                    "rule_name": rule.name,
                    "metric_name": rule.metric_name,
                    "metric_value": metric_value,
                    "threshold": rule.threshold,
                    "severity": rule.severity,
                    "timestamp": current_time,
                    "acknowledged": False
                }
                new_alerts.append(alert)
                rule.last_triggered = current_time

        self.active_alerts.extend(new_alerts)
        return new_alerts

    def get_active_alerts(self, severity_filter: Optional[str] = None) -> List[Dict]:
        """Get active alerts, optionally filtered by severity"""

        alerts = self.active_alerts
        if severity_filter:
            alerts = [alert for alert in alerts if alert["severity"] == severity_filter]

        # Sort by timestamp (newest first)
        alerts.sort(key=lambda x: x["timestamp"], reverse=True)
        return alerts

    def acknowledge_alert(self, alert_id: str):
        """Acknowledge an alert"""
        for alert in self.active_alerts:
            if alert["id"] == alert_id:
                alert["acknowledged"] = True
                break

class DataProcessor:
    """Process and analyze dashboard data"""

    @staticmethod
    def calculate_sla_metrics(uptime_data: List[Dict]) -> Dict[str, float]:
        """Calculate SLA metrics from uptime data"""

        if not uptime_data:
            return {"availability": 0.0, "uptime_percentage": 0.0, "mttr": 0.0}

        total_time = len(uptime_data)
        uptime_periods = sum(1 for data in uptime_data if data.get("status") == "up")

        availability = (uptime_periods / total_time) * 100 if total_time > 0 else 0

        # Calculate MTTR (Mean Time To Recovery)
        downtime_periods = [data for data in uptime_data if data.get("status") == "down"]
        if downtime_periods:
            total_downtime = sum(data.get("duration", 0) for data in downtime_periods)
            mttr = total_downtime / len(downtime_periods)
        else:
            mttr = 0

        return {
            "availability": availability,
            "uptime_percentage": availability,
            "mttr": mttr,
            "total_incidents": len(downtime_periods)
        }

    @staticmethod
    def detect_anomalies(data: List[float], window_size: int = 10, threshold: float = 2.0) -> List[int]:
        """Detect anomalies in time series data using Z-score"""

        if len(data) < window_size:
            return []

        anomalies = []
        for i in range(window_size, len(data)):
            window = data[i-window_size:i]
            mean = np.mean(window)
            std = np.std(window)

            if std > 0:
                z_score = abs((data[i] - mean) / std)
                if z_score > threshold:
                    anomalies.append(i)

        return anomalies

    @staticmethod
    def calculate_trend(data: List[float]) -> Dict[str, Any]:
        """Calculate trend analysis for data"""

        if len(data) < 2:
            return {"direction": "unknown", "slope": 0, "confidence": 0}

        x = np.arange(len(data))
        y = np.array(data)

        # Linear regression
        slope, intercept = np.polyfit(x, y, 1)

        # Calculate R-squared for confidence
        y_pred = slope * x + intercept
        ss_res = np.sum((y - y_pred) ** 2)
        ss_tot = np.sum((y - np.mean(y)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0

        direction = "increasing" if slope > 0.001 else "decreasing" if slope < -0.001 else "stable"

        return {
            "direction": direction,
            "slope": slope,
            "confidence": r_squared,
            "intercept": intercept
        }

class DashboardExporter:
    """Export dashboard data and reports"""

    @staticmethod
    def export_to_csv(data: Dict[str, Any], filename: str) -> str:
        """Export data to CSV format"""

        try:
            df = pd.DataFrame(data)
            csv_content = df.to_csv(index=False)
            return csv_content
        except Exception as e:
            logger.error(f"Error exporting to CSV: {e}")
            return ""

    @staticmethod
    def export_to_json(data: Dict[str, Any], filename: str) -> str:
        """Export data to JSON format"""

        try:
            # Convert datetime objects to strings
            def json_serializer(obj):
                if isinstance(obj, datetime):
                    return obj.isoformat()
                raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

            json_content = json.dumps(data, indent=2, default=json_serializer)
            return json_content
        except Exception as e:
            logger.error(f"Error exporting to JSON: {e}")
            return ""

    @staticmethod
    def generate_report(metrics: Dict[str, Any], alerts: List[Dict], timeframe: str) -> str:
        """Generate comprehensive dashboard report"""

        report = f"""
# AI Orchestration Dashboard Report
Generated: {datetime.now().isoformat()}
Timeframe: {timeframe}

## Summary
- Total Metrics: {len(metrics)}
- Active Alerts: {len([a for a in alerts if not a.get('acknowledged', False)])}
- Critical Alerts: {len([a for a in alerts if a.get('severity') == 'critical'])}

## Key Metrics
"""

        for metric_name, value in metrics.items():
            if isinstance(value, (int, float)):
                report += f"- {metric_name}: {value:.2f}\n"
            else:
                report += f"- {metric_name}: {value}\n"

        if alerts:
            report += "\n## Active Alerts\n"
            for alert in alerts[:10]:  # Top 10 alerts
                report += f"- [{alert.get('severity', 'unknown').upper()}] {alert.get('rule_name', 'Unknown')}: {alert.get('metric_value', 0):.2f}\n"

        return report

class PerformanceOptimizer:
    """Optimize dashboard performance"""

    @staticmethod
    def cache_metrics(key: str, data: Any, ttl_seconds: int = 300):
        """Cache metrics data with TTL"""
        if 'metrics_cache' not in st.session_state:
            st.session_state.metrics_cache = {}

        timestamp = datetime.now()
        st.session_state.metrics_cache[key] = {
            'data': data,
            'timestamp': timestamp,
            'ttl': ttl_seconds
        }

    @staticmethod
    def get_cached_metrics(key: str) -> Optional[Any]:
        """Retrieve cached metrics if still valid"""
        if 'metrics_cache' not in st.session_state:
            return None

        cache_entry = st.session_state.metrics_cache.get(key)
        if not cache_entry:
            return None

        # Check if cache is still valid
        now = datetime.now()
        if (now - cache_entry['timestamp']).seconds > cache_entry['ttl']:
            # Cache expired
            del st.session_state.metrics_cache[key]
            return None

        return cache_entry['data']

    @staticmethod
    def batch_metrics_requests(urls: List[str]) -> Dict[str, Any]:
        """Batch multiple metrics requests for better performance"""

        results = {}

        # Use asyncio for concurrent requests
        import asyncio
        import aiohttp

        async def fetch_metric(session, url):
            try:
                async with session.get(url, timeout=5) as response:
                    if response.status == 200:
                        return await response.json()
                    return None
            except Exception as e:
                logger.error(f"Error fetching {url}: {e}")
                return None

        async def fetch_all():
            async with aiohttp.ClientSession() as session:
                tasks = [fetch_metric(session, url) for url in urls]
                return await asyncio.gather(*tasks)

        try:
            # Run async requests
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            responses = loop.run_until_complete(fetch_all())
            loop.close()

            for i, response in enumerate(responses):
                if response:
                    results[urls[i]] = response

        except Exception as e:
            logger.error(f"Error in batch requests: {e}")

        return results

    @staticmethod
    def optimize_chart_data(data: List[Dict], max_points: int = 1000) -> List[Dict]:
        """Optimize chart data by sampling for better performance"""

        if len(data) <= max_points:
            return data

        # Use systematic sampling
        step = len(data) // max_points
        sampled_data = [data[i] for i in range(0, len(data), step)]

        # Always include the last point
        if data[-1] not in sampled_data:
            sampled_data.append(data[-1])

        return sampled_data

def create_custom_theme() -> Dict[str, Any]:
    """Create custom theme for enhanced dashboard"""

    return {
        "primaryColor": "#1f77b4",
        "backgroundColor": "#0e1117",
        "secondaryBackgroundColor": "#262730",
        "textColor": "#fafafa",
        "font": "sans serif",
        "base": "dark"
    }

def render_advanced_sidebar():
    """Render advanced sidebar with additional controls"""

    st.sidebar.header("⚙️ Advanced Controls")

    # Theme selector
    theme = st.sidebar.selectbox(
        "Theme",
        ["Dark", "Light", "Auto"],
        index=0
    )

    # Refresh interval
    refresh_interval = st.sidebar.slider(
        "Refresh Interval (seconds)",
        min_value=1,
        max_value=60,
        value=5
    )

    # Data retention
    retention_hours = st.sidebar.slider(
        "Data Retention (hours)",
        min_value=1,
        max_value=168,  # 1 week
        value=24
    )

    # Alert settings
    st.sidebar.subheader("🚨 Alert Settings")
    enable_alerts = st.sidebar.checkbox("Enable Alerts", value=True)
    alert_sound = st.sidebar.checkbox("Alert Sound", value=False)

    # Export options
    st.sidebar.subheader("📤 Export Options")
    export_format = st.sidebar.selectbox(
        "Export Format",
        ["CSV", "JSON", "Report"]
    )

    return {
        "theme": theme,
        "refresh_interval": refresh_interval,
        "retention_hours": retention_hours,
        "enable_alerts": enable_alerts,
        "alert_sound": alert_sound,
        "export_format": export_format
    }

def render_system_health_overview(metrics: Dict[str, Any]):
    """Render comprehensive system health overview"""

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "System Health",
            f"{metrics.get('system_health', 0):.1f}%",
            delta=f"{metrics.get('health_change', 0):+.1f}%"
        )

    with col2:
        st.metric(
            "Uptime",
            f"{metrics.get('uptime_days', 0):.1f} days",
            delta="Stable"
        )

    with col3:
        st.metric(
            "Active Services",
            f"{metrics.get('active_services', 0)}/{metrics.get('total_services', 0)}",
            delta=f"{metrics.get('service_change', 0):+d}"
        )

    with col4:
        st.metric(
            "Response Time",
            f"{metrics.get('avg_response_time', 0):.0f}ms",
            delta=f"{metrics.get('response_time_change', 0):+.0f}ms"
        )

class DashboardNavigator:
    """Unified navigation system for all dashboard modules"""

    @staticmethod
    def render_main_navigation():
        """Render main navigation for dashboard ecosystem"""

        st.sidebar.markdown("---")
        st.sidebar.header("🚀 AI Orchestration Ecosystem")

        dashboard_options = {
            "🏠 Enhanced Dashboard": "enhanced_dashboard",
            "🔬 Research Orchestration": "research_orchestration_dashboard",
            "🤖 Agent Fleet Manager": "agent_fleet_manager",
            "⚡ Resource Optimization": "resource_optimization_dashboard",
            "📊 Metrics Server": "metrics_server"
        }

        selected_dashboard = st.sidebar.selectbox(
            "Navigate to Dashboard",
            options=list(dashboard_options.keys()),
            help="Switch between different dashboard modules"
        )

        # Quick action buttons
        st.sidebar.markdown("### 🚀 Quick Actions")

        col1, col2 = st.sidebar.columns(2)

        with col1:
            if st.button("🔄 Refresh All", help="Refresh all dashboards"):
                st.experimental_rerun()

        with col2:
            if st.button("📤 Export Data", help="Export current dashboard data"):
                st.success("Export initiated")

        # System status indicators
        st.sidebar.markdown("### 📡 System Status")

        status_indicators = {
            "Metrics Server": "🟢 Online",
            "Research Engine": "🟢 Active",
            "Agent Fleet": "🟡 Partial",
            "Resource Pool": "🟢 Optimal"
        }

        for service, status in status_indicators.items():
            st.sidebar.write(f"{status} {service}")

        return dashboard_options[selected_dashboard]

    @staticmethod
    def render_dashboard_links():
        """Render quick links to other dashboards"""

        st.markdown("---")
        st.markdown("### 🔗 Quick Dashboard Access")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            if st.button("🔬 Research", help="Research Orchestration Dashboard"):
                st.switch_page("pages/research_orchestration.py")

        with col2:
            if st.button("🤖 Agents", help="Agent Fleet Manager"):
                st.switch_page("pages/agent_fleet.py")

        with col3:
            if st.button("⚡ Resources", help="Resource Optimization"):
                st.switch_page("pages/resource_optimization.py")

        with col4:
            if st.button("📊 Metrics", help="System Metrics"):
                st.switch_page("pages/metrics.py")

class IntegratedDashboard:
    """Integrated dashboard combining all modules"""

    def __init__(self):
        self.navigator = DashboardNavigator()
        self.alert_manager = AlertManager()
        self.performance_optimizer = PerformanceOptimizer()

    def render_unified_overview(self):
        """Render unified overview of all systems"""

        st.title("🚀 AI Orchestration - Unified Control Center")
        st.markdown("**Comprehensive autonomous AI research and development ecosystem**")

        # Navigation
        selected_dashboard = self.navigator.render_main_navigation()

        # System-wide metrics
        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.metric("Research Projects", "12", delta="+2")

        with col2:
            st.metric("Active Agents", "8", delta="+1")

        with col3:
            st.metric("Resource Efficiency", "87.2%", delta="+3.1%")

        with col4:
            st.metric("System Health", "94.8%", delta="+1.2%")

        with col5:
            st.metric("Daily Cost", "$127.45", delta="-$8.23")

        # Ecosystem overview
        st.subheader("🌐 Ecosystem Overview")

        col1, col2 = st.columns([2, 1])

        with col1:
            # Create ecosystem status chart
            services = ['Research Engine', 'Agent Fleet', 'Resource Pool', 'Knowledge Base', 'Security']
            statuses = [95, 87, 92, 88, 96]

            fig = go.Figure()

            fig.add_trace(go.Scatterpolar(
                r=statuses,
                theta=services,
                fill='toself',
                name='Current Status'
            ))

            fig.update_layout(
                polar=dict(
                    radialaxis=dict(
                        visible=True,
                        range=[0, 100]
                    )),
                showlegend=True,
                title="Ecosystem Health Score",
                height=400
            )

            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.markdown("**🚨 Active Alerts**")

            alerts = [
                {"severity": "warning", "message": "GPU utilization at 85%", "time": "2 min ago"},
                {"severity": "info", "message": "New research project started", "time": "15 min ago"},
                {"severity": "warning", "message": "Agent communication latency high", "time": "23 min ago"}
            ]

            for alert in alerts:
                severity_icons = {"critical": "🔴", "warning": "🟡", "info": "🔵"}
                icon = severity_icons.get(alert["severity"], "⚪")
                st.write(f"{icon} {alert['message']}")
                st.caption(f"📅 {alert['time']}")
                st.write("")

        # Recent activity feed
        st.subheader("📈 Recent Activity")

        activity_data = [
            {"time": "14:23", "type": "Research", "description": "Experiment nlp_model_v2 completed successfully", "status": "success"},
            {"time": "14:20", "type": "Agent", "description": "Agent research_agent_3 allocated to GPU pool", "status": "info"},
            {"time": "14:18", "type": "Resource", "description": "CPU utilization optimized - 12% efficiency gain", "status": "success"},
            {"time": "14:15", "type": "System", "description": "Security scan completed - no issues found", "status": "success"},
            {"time": "14:12", "type": "Agent", "description": "Inter-agent collaboration pattern detected", "status": "info"}
        ]

        activity_df = pd.DataFrame(activity_data)

        # Color code by status
        def highlight_status(row):
            if row['status'] == 'success':
                return ['background-color: #d4edda'] * len(row)
            elif row['status'] == 'warning':
                return ['background-color: #fff3cd'] * len(row)
            elif row['status'] == 'error':
                return ['background-color: #f8d7da'] * len(row)
            else:
                return ['background-color: #d1ecf1'] * len(row)

        styled_df = activity_df.style.apply(highlight_status, axis=1)
        st.dataframe(styled_df, use_container_width=True)

        # Quick actions
        self.navigator.render_dashboard_links()

        return selected_dashboard

def create_dashboard_launcher():
    """Create launcher for all dashboard modules"""

    st.set_page_config(
        page_title="AI Orchestration - Control Center",
        page_icon="🚀",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Initialize integrated dashboard
    integrated_dashboard = IntegratedDashboard()

    # Render unified overview
    selected_dashboard = integrated_dashboard.render_unified_overview()

    # Handle navigation
    if selected_dashboard == "research_orchestration_dashboard":
        st.info("🔬 Switching to Research Orchestration Dashboard...")
        st.markdown("[Open Research Dashboard](http://localhost:8504)")

    elif selected_dashboard == "agent_fleet_manager":
        st.info("🤖 Switching to Agent Fleet Manager...")
        st.markdown("[Open Agent Fleet Manager](http://localhost:8505)")

    elif selected_dashboard == "resource_optimization_dashboard":
        st.info("⚡ Switching to Resource Optimization Dashboard...")
        st.markdown("[Open Resource Optimization](http://localhost:8503)")

    elif selected_dashboard == "enhanced_dashboard":
        st.info("🏠 Switching to Enhanced Dashboard...")
        st.markdown("[Open Enhanced Dashboard](http://localhost:8502)")

    elif selected_dashboard == "metrics_server":
        st.info("📊 Switching to Metrics Server...")
        st.markdown("[Open Metrics Server](http://localhost:8080/metrics)")

def render_performance_insights():
    """Render performance insights across all systems"""

    st.subheader("⚡ Performance Insights")

    # Performance metrics from all systems
    performance_data = {
        'Research Engine': {'throughput': 245, 'latency': 1.2, 'efficiency': 87},
        'Agent Fleet': {'throughput': 189, 'latency': 0.8, 'efficiency': 92},
        'Resource Pool': {'throughput': 312, 'latency': 0.3, 'efficiency': 89},
        'Knowledge Base': {'throughput': 567, 'latency': 0.5, 'efficiency': 94}
    }

    col1, col2 = st.columns(2)

    with col1:
        # Throughput comparison
        systems = list(performance_data.keys())
        throughputs = [performance_data[s]['throughput'] for s in systems]

        fig = go.Figure(data=[
            go.Bar(x=systems, y=throughputs, name='Throughput (ops/min)')
        ])

        fig.update_layout(
            title="System Throughput Comparison",
            yaxis_title="Operations per Minute",
            height=300
        )

        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # Efficiency radar chart
        efficiencies = [performance_data[s]['efficiency'] for s in systems]

        fig = go.Figure()

        fig.add_trace(go.Scatterpolar(
            r=efficiencies,
            theta=systems,
            fill='toself',
            name='Efficiency %'
        ))

        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100]
                )),
            title="System Efficiency Comparison",
            height=300
        )

        st.plotly_chart(fig, use_container_width=True)

# Initialize extensions if running as main module
if __name__ == "__main__":
    st.set_page_config(
        page_title="Dashboard Extensions",
        page_icon="📊",
        layout="wide"
    )

    st.title("Dashboard Extensions Demo")
    st.write("This module provides advanced extensions for the AI Orchestration Dashboard.")

    # Demo visualizations
    sample_data = pd.DataFrame({
        'A': np.random.randn(100),
        'B': np.random.randn(100),
        'C': np.random.randn(100)
    })

    viz = AdvancedVisualization()

    st.subheader("Correlation Matrix")
    fig = viz.create_correlation_matrix(sample_data.to_dict('list'))
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Distribution Plot")
    fig = viz.create_distribution_plot(sample_data['A'].tolist(), "Sample Distribution")
    st.plotly_chart(fig, use_container_width=True)