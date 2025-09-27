"""
Module: ui_enhancements
Purpose: Advanced UI/UX enhancements for AI Orchestration dashboard ecosystem
Responsibilities: Custom styling, themes, animations, responsive design, accessibility
Key Dependencies: streamlit, plotly, css, javascript
Interfaces: Streamlit components, custom CSS, theme management
Invariants: Accessibility standards met, responsive design maintained, performance optimized
Assumptions: Modern browsers supported, Streamlit latest version, CSS3 features available
Known Limitations: Some animations may not work in all browsers, custom components limited by Streamlit
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
from typing import Dict, List, Optional, Any
import base64
import json

class ThemeManager:
    """Advanced theme management for dashboard ecosystem"""

    @staticmethod
    def get_dark_theme() -> Dict[str, str]:
        """Get dark theme configuration"""
        return {
            "primary_color": "#00D4FF",
            "background_color": "#0E1117",
            "secondary_background": "#1E2329",
            "text_color": "#FAFAFA",
            "accent_color": "#FF6B6B",
            "success_color": "#00FF88",
            "warning_color": "#FFD93D",
            "error_color": "#FF4444",
            "info_color": "#4ECDC4",
            "border_color": "#333333",
            "hover_color": "#262730"
        }

    @staticmethod
    def get_light_theme() -> Dict[str, str]:
        """Get light theme configuration"""
        return {
            "primary_color": "#0068C4",
            "background_color": "#FFFFFF",
            "secondary_background": "#F8F9FA",
            "text_color": "#1A1A1A",
            "accent_color": "#E91E63",
            "success_color": "#4CAF50",
            "warning_color": "#FF9800",
            "error_color": "#F44336",
            "info_color": "#2196F3",
            "border_color": "#E0E0E0",
            "hover_color": "#F5F5F5"
        }

    @staticmethod
    def get_cyber_theme() -> Dict[str, str]:
        """Get cyber/futuristic theme configuration"""
        return {
            "primary_color": "#00FF41",
            "background_color": "#0D1117",
            "secondary_background": "#161B22",
            "text_color": "#00FF41",
            "accent_color": "#FF00FF",
            "success_color": "#00FF88",
            "warning_color": "#FFFF00",
            "error_color": "#FF0040",
            "info_color": "#00FFFF",
            "border_color": "#00FF41",
            "hover_color": "#1A1F26"
        }

class CustomCSS:
    """Custom CSS styles for enhanced UI"""

    @staticmethod
    def get_base_styles(theme: Dict[str, str]) -> str:
        """Get base CSS styles with theme"""
        return f"""
        <style>
        /* Import Google Fonts */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@300;400;500&display=swap');

        /* Global Styles */
        .stApp {{
            background: linear-gradient(135deg, {theme['background_color']} 0%, {theme['secondary_background']} 100%);
            font-family: 'Inter', sans-serif;
        }}

        /* Custom Header Styles */
        .custom-header {{
            background: linear-gradient(90deg, {theme['primary_color']}20, {theme['accent_color']}20);
            padding: 2rem;
            border-radius: 15px;
            margin-bottom: 2rem;
            border: 1px solid {theme['border_color']};
            backdrop-filter: blur(10px);
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
        }}

        .custom-header h1 {{
            color: {theme['primary_color']};
            font-weight: 700;
            font-size: 2.5rem;
            margin: 0;
            text-shadow: 0 0 20px {theme['primary_color']}40;
        }}

        .custom-header p {{
            color: {theme['text_color']};
            font-size: 1.1rem;
            margin: 0.5rem 0 0 0;
            opacity: 0.8;
        }}

        /* Enhanced Metrics Cards */
        .metric-card {{
            background: linear-gradient(135deg, {theme['secondary_background']}80, {theme['background_color']}80);
            padding: 1.5rem;
            border-radius: 12px;
            border: 1px solid {theme['border_color']};
            margin: 0.5rem 0;
            transition: all 0.3s ease;
            backdrop-filter: blur(5px);
            position: relative;
            overflow: hidden;
        }}

        .metric-card::before {{
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 3px;
            background: linear-gradient(90deg, {theme['primary_color']}, {theme['accent_color']});
            border-radius: 12px 12px 0 0;
        }}

        .metric-card:hover {{
            transform: translateY(-3px);
            box-shadow: 0 12px 40px rgba(0, 0, 0, 0.4);
            border-color: {theme['primary_color']};
        }}

        /* Custom Buttons */
        .custom-button {{
            background: linear-gradient(135deg, {theme['primary_color']}, {theme['accent_color']});
            color: white;
            border: none;
            padding: 0.75rem 1.5rem;
            border-radius: 8px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.3s ease;
            font-family: 'Inter', sans-serif;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        .custom-button:hover {{
            transform: translateY(-2px);
            box-shadow: 0 8px 25px rgba(0, 0, 0, 0.3);
            filter: brightness(1.1);
        }}

        /* Enhanced Sidebar */
        .css-1d391kg {{
            background: linear-gradient(180deg, {theme['secondary_background']}, {theme['background_color']});
            border-right: 1px solid {theme['border_color']};
        }}

        /* Custom Tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
            background: {theme['secondary_background']};
            border-radius: 10px;
            padding: 5px;
        }}

        .stTabs [data-baseweb="tab"] {{
            height: 50px;
            padding: 0 20px;
            background: transparent;
            border-radius: 8px;
            color: {theme['text_color']};
            font-weight: 500;
            transition: all 0.3s ease;
        }}

        .stTabs [aria-selected="true"] {{
            background: linear-gradient(135deg, {theme['primary_color']}, {theme['accent_color']});
            color: white !important;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
        }}

        /* Loading Animations */
        .loading-spinner {{
            display: inline-block;
            width: 20px;
            height: 20px;
            border: 3px solid {theme['border_color']};
            border-radius: 50%;
            border-top-color: {theme['primary_color']};
            animation: spin 1s ease-in-out infinite;
        }}

        @keyframes spin {{
            to {{ transform: rotate(360deg); }}
        }}

        /* Status Indicators */
        .status-online {{
            color: {theme['success_color']};
            font-weight: 600;
        }}

        .status-warning {{
            color: {theme['warning_color']};
            font-weight: 600;
        }}

        .status-error {{
            color: {theme['error_color']};
            font-weight: 600;
        }}

        /* Alert Boxes */
        .alert-success {{
            background: linear-gradient(135deg, {theme['success_color']}20, {theme['success_color']}10);
            border: 1px solid {theme['success_color']};
            border-radius: 8px;
            padding: 1rem;
            margin: 1rem 0;
        }}

        .alert-warning {{
            background: linear-gradient(135deg, {theme['warning_color']}20, {theme['warning_color']}10);
            border: 1px solid {theme['warning_color']};
            border-radius: 8px;
            padding: 1rem;
            margin: 1rem 0;
        }}

        .alert-error {{
            background: linear-gradient(135deg, {theme['error_color']}20, {theme['error_color']}10);
            border: 1px solid {theme['error_color']};
            border-radius: 8px;
            padding: 1rem;
            margin: 1rem 0;
        }}

        /* Code Blocks */
        .stCode {{
            background: {theme['secondary_background']} !important;
            border: 1px solid {theme['border_color']} !important;
            border-radius: 8px !important;
            font-family: 'JetBrains Mono', monospace !important;
        }}

        /* Data Tables */
        .dataframe {{
            background: {theme['secondary_background']};
            border-radius: 8px;
            overflow: hidden;
            border: 1px solid {theme['border_color']};
        }}

        /* Custom Scrollbars */
        ::-webkit-scrollbar {{
            width: 8px;
            height: 8px;
        }}

        ::-webkit-scrollbar-track {{
            background: {theme['secondary_background']};
        }}

        ::-webkit-scrollbar-thumb {{
            background: {theme['primary_color']};
            border-radius: 4px;
        }}

        ::-webkit-scrollbar-thumb:hover {{
            background: {theme['accent_color']};
        }}

        /* Responsive Design */
        @media (max-width: 768px) {{
            .custom-header h1 {{
                font-size: 2rem;
            }}

            .metric-card {{
                padding: 1rem;
            }}
        }}

        /* Glassmorphism Effects */
        .glass-card {{
            background: rgba(255, 255, 255, 0.05);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 15px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
        }}

        /* Pulse Animation for Live Data */
        .live-indicator {{
            display: inline-block;
            width: 10px;
            height: 10px;
            background: {theme['success_color']};
            border-radius: 50%;
            animation: pulse 2s infinite;
        }}

        @keyframes pulse {{
            0% {{
                transform: scale(0.95);
                box-shadow: 0 0 0 0 {theme['success_color']}70;
            }}
            70% {{
                transform: scale(1);
                box-shadow: 0 0 0 10px rgba(0, 0, 0, 0);
            }}
            100% {{
                transform: scale(0.95);
                box-shadow: 0 0 0 0 rgba(0, 0, 0, 0);
            }}
        }}

        /* Hide Streamlit Branding */
        #MainMenu {{visibility: hidden;}}
        footer {{visibility: hidden;}}
        header {{visibility: hidden;}}

        /* Custom Plotly Styling */
        .js-plotly-plot .plotly .modebar {{
            background: {theme['secondary_background']} !important;
        }}
        </style>
        """

class ComponentEnhancer:
    """Enhanced UI components"""

    @staticmethod
    def create_enhanced_header(title: str, subtitle: str, icon: str = "🚀"):
        """Create enhanced header with gradient and animations"""
        st.markdown(f"""
        <div class="custom-header">
            <h1>{icon} {title}</h1>
            <p>{subtitle}</p>
        </div>
        """, unsafe_allow_html=True)

    @staticmethod
    def create_metric_card(title: str, value: str, delta: str = "", icon: str = "📊"):
        """Create enhanced metric card"""
        delta_color = "success" if delta.startswith("+") else "error" if delta.startswith("-") else "info"

        st.markdown(f"""
        <div class="metric-card">
            <div style="display: flex; align-items: center; justify-content: space-between;">
                <div>
                    <h3 style="margin: 0; color: #888;">{icon} {title}</h3>
                    <h2 style="margin: 0.5rem 0; color: white; font-weight: 700;">{value}</h2>
                    {f'<p style="margin: 0; color: var(--{delta_color}-color);">{delta}</p>' if delta else ''}
                </div>
                <div class="live-indicator"></div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    @staticmethod
    def create_status_badge(status: str, text: str):
        """Create animated status badge"""
        status_class = f"status-{status}"
        return f'<span class="{status_class}">● {text}</span>'

    @staticmethod
    def create_progress_bar(value: float, max_value: float = 100, color: str = "primary"):
        """Create animated progress bar"""
        percentage = (value / max_value) * 100

        st.markdown(f"""
        <div style="background: #333; border-radius: 10px; height: 20px; overflow: hidden; margin: 1rem 0;">
            <div style="
                width: {percentage}%;
                height: 100%;
                background: linear-gradient(90deg, var(--{color}-color), var(--accent-color));
                border-radius: 10px;
                transition: width 1s ease;
                position: relative;
                overflow: hidden;
            ">
                <div style="
                    position: absolute;
                    top: 0;
                    left: -100%;
                    width: 100%;
                    height: 100%;
                    background: linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent);
                    animation: shimmer 2s infinite;
                "></div>
            </div>
        </div>
        <style>
        @keyframes shimmer {{
            0% {{ left: -100%; }}
            100% {{ left: 100%; }}
        }}
        </style>
        """, unsafe_allow_html=True)

    @staticmethod
    def create_enhanced_plotly_chart(fig: go.Figure, theme: Dict[str, str]) -> go.Figure:
        """Enhance Plotly charts with custom theme"""

        # Update layout with theme colors
        fig.update_layout(
            plot_bgcolor=theme['background_color'],
            paper_bgcolor=theme['secondary_background'],
            font_color=theme['text_color'],
            font_family="Inter, sans-serif",
            title_font_size=20,
            title_font_color=theme['primary_color'],
            showlegend=True,
            legend=dict(
                bgcolor=theme['secondary_background'],
                bordercolor=theme['border_color'],
                borderwidth=1,
                font_color=theme['text_color']
            ),
            margin=dict(l=20, r=20, t=60, b=20),
            hoverlabel=dict(
                bgcolor=theme['secondary_background'],
                font_color=theme['text_color'],
                bordercolor=theme['border_color']
            )
        )

        # Update axes
        fig.update_xaxes(
            gridcolor=theme['border_color'],
            linecolor=theme['border_color'],
            tickcolor=theme['text_color'],
            title_font_color=theme['text_color']
        )

        fig.update_yaxes(
            gridcolor=theme['border_color'],
            linecolor=theme['border_color'],
            tickcolor=theme['text_color'],
            title_font_color=theme['text_color']
        )

        return fig

class ResponsiveLayout:
    """Responsive layout utilities"""

    @staticmethod
    def create_responsive_columns(mobile_cols: int = 1, tablet_cols: int = 2, desktop_cols: int = 4):
        """Create responsive column layout"""

        # Detect screen size using JavaScript (simulated)
        # In real implementation, this would use actual device detection
        return st.columns(desktop_cols)

    @staticmethod
    def create_card_grid(items: List[Dict], cols: int = 3):
        """Create responsive card grid"""

        columns = st.columns(cols)

        for i, item in enumerate(items):
            col_idx = i % cols
            with columns[col_idx]:
                st.markdown(f"""
                <div class="metric-card">
                    <h3>{item.get('title', 'No Title')}</h3>
                    <p>{item.get('content', 'No Content')}</p>
                </div>
                """, unsafe_allow_html=True)

class AnimationHelper:
    """Animation and transition helpers"""

    @staticmethod
    def create_loading_spinner(text: str = "Loading..."):
        """Create loading spinner with text"""
        return f"""
        <div style="display: flex; align-items: center; gap: 10px; padding: 1rem;">
            <div class="loading-spinner"></div>
            <span>{text}</span>
        </div>
        """

    @staticmethod
    def create_typing_effect(text: str, speed: int = 50):
        """Create typing effect animation"""
        return f"""
        <div id="typing-text" style="font-family: 'JetBrains Mono', monospace;"></div>
        <script>
        const text = "{text}";
        const speed = {speed};
        let i = 0;

        function typeWriter() {{
            if (i < text.length) {{
                document.getElementById("typing-text").innerHTML += text.charAt(i);
                i++;
                setTimeout(typeWriter, speed);
            }}
        }}
        typeWriter();
        </script>
        """

    @staticmethod
    def create_fade_in_animation(content: str, delay: float = 0):
        """Create fade-in animation for content"""
        return f"""
        <div style="
            opacity: 0;
            animation: fadeIn 1s ease-in-out {delay}s forwards;
        ">
            {content}
        </div>
        <style>
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(20px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        </style>
        """

class AccessibilityHelper:
    """Accessibility enhancement utilities"""

    @staticmethod
    def add_aria_labels():
        """Add ARIA labels for screen readers"""
        return """
        <script>
        // Add ARIA labels to Streamlit components
        document.querySelectorAll('.stMetric').forEach((metric, index) => {
            metric.setAttribute('role', 'status');
            metric.setAttribute('aria-live', 'polite');
        });

        document.querySelectorAll('.stPlotlyChart').forEach((chart, index) => {
            chart.setAttribute('role', 'img');
            chart.setAttribute('aria-label', 'Data visualization chart');
        });
        </script>
        """

    @staticmethod
    def add_keyboard_navigation():
        """Enhance keyboard navigation"""
        return """
        <script>
        // Enhanced keyboard navigation
        document.addEventListener('keydown', function(e) {
            if (e.key === 'Tab') {
                document.body.classList.add('keyboard-navigation');
            }
        });

        document.addEventListener('mousedown', function() {
            document.body.classList.remove('keyboard-navigation');
        });
        </script>
        <style>
        .keyboard-navigation *:focus {
            outline: 2px solid var(--primary-color) !important;
            outline-offset: 2px !important;
        }
        </style>
        """

def apply_theme(theme_name: str = "dark"):
    """Apply selected theme to dashboard"""

    theme_manager = ThemeManager()

    if theme_name == "light":
        theme = theme_manager.get_light_theme()
    elif theme_name == "cyber":
        theme = theme_manager.get_cyber_theme()
    else:
        theme = theme_manager.get_dark_theme()

    # Apply base styles
    css = CustomCSS.get_base_styles(theme)
    st.markdown(css, unsafe_allow_html=True)

    # Add accessibility enhancements
    accessibility = AccessibilityHelper()
    st.markdown(accessibility.add_aria_labels(), unsafe_allow_html=True)
    st.markdown(accessibility.add_keyboard_navigation(), unsafe_allow_html=True)

    return theme

def create_dashboard_navigation():
    """Create enhanced navigation between dashboards"""

    st.sidebar.markdown("---")
    st.sidebar.markdown("### 🚀 **Dashboard Ecosystem**")

    dashboards = {
        "🏠 Enhanced Dashboard": {"port": 8502, "status": "online", "description": "Main monitoring dashboard"},
        "🔬 Research Intelligence": {"port": 8506, "status": "online", "description": "Advanced analytics hub"},
        "🤖 Agent Fleet Manager": {"port": 8505, "status": "partial", "description": "Multi-agent coordination"},
        "⚡ Resource Optimizer": {"port": 8503, "status": "online", "description": "Infrastructure management"},
        "📊 Metrics Server": {"port": 8080, "status": "online", "description": "Raw telemetry data"}
    }

    for name, info in dashboards.items():
        with st.sidebar.expander(name):
            status_badge = ComponentEnhancer.create_status_badge(
                info["status"],
                info["status"].title()
            )
            st.markdown(status_badge, unsafe_allow_html=True)
            st.write(info["description"])
            st.write(f"**Port:** {info['port']}")

            if st.button(f"Open {name}", key=f"nav_{info['port']}"):
                st.info(f"Opening {name} on port {info['port']}")

def create_system_status_overview():
    """Create enhanced system status overview"""

    st.markdown("### 🌐 **System Status Overview**")

    # System components with status
    components = [
        {"name": "Research Engine", "status": "online", "uptime": "99.9%", "load": 67},
        {"name": "Agent Fleet", "status": "partial", "uptime": "98.7%", "load": 82},
        {"name": "Resource Pool", "status": "online", "uptime": "99.5%", "load": 45},
        {"name": "Knowledge Base", "status": "online", "uptime": "99.8%", "load": 23},
        {"name": "Security Layer", "status": "online", "uptime": "100%", "load": 12}
    ]

    cols = st.columns(len(components))

    for i, component in enumerate(components):
        with cols[i]:
            ComponentEnhancer.create_metric_card(
                title=component["name"],
                value=component["uptime"],
                delta=f"Load: {component['load']}%",
                icon="🟢" if component["status"] == "online" else "🟡"
            )

# Example usage function
def demo_enhanced_ui():
    """Demonstrate enhanced UI components"""

    # Apply theme
    theme = apply_theme("dark")

    # Enhanced header
    ComponentEnhancer.create_enhanced_header(
        "AI Orchestration Dashboard",
        "Advanced monitoring and control for autonomous research systems"
    )

    # Create navigation
    create_dashboard_navigation()

    # System status
    create_system_status_overview()

    # Enhanced charts example
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[1, 2, 3, 4], y=[10, 11, 12, 13], mode='lines+markers'))
    fig = ComponentEnhancer.create_enhanced_plotly_chart(fig, theme)
    st.plotly_chart(fig, use_container_width=True)

if __name__ == "__main__":
    demo_enhanced_ui()