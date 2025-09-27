Architecture Overview
=====================

System Perspective
------------------
The AI Orchestration platform is organized into modular domains (agents, orchestration, knowledge, monitoring) that collaborate through the Model Context Protocol and shared storage abstractions.

High-Level Component Diagram
----------------------------

.. mermaid:: _static/class_diagram.mermaid
   :caption: UML class relationships extracted from the codebase

Module Summaries
----------------

.. list-table:: Python Modules
   :header-rows: 1

   * - Module
     - Summary
   * - ``integrations.unified_integration``
     - No module docstring found.
   * - ``monitoring.dashboard``
     - Streamlit monitoring dashboard for the AI orchestration platform. The dashboard auto-refreshes every five seconds,...
   * - ``scripts.initialize_system``
     - Multi-Agent AI Orchestration System - Primary Initialization Script...
   * - ``sdk.__init__``
     - Module: sdk.__init__ Purpose: Provide namespace initialization for the SDK package hierarchy. Responsibilities:...
   * - ``sdk.python.__init__``
     - Module: sdk.python.__init__ Purpose: Initialize the python SDK namespace and provide friendly re-exports for core...
   * - ``sdk.python.examples.quickstart``
     - Module: quickstart Purpose: Demonstrate synchronous and asynchronous usage of the orchestration Python SDK....
   * - ``sdk.python.orchestration_client``
     - Module: orchestration_client Purpose: Provide a production-grade Python SDK for interacting with the AI orchestration...
