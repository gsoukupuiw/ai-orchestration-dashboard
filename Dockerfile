# Multi-Agent AI Orchestration System - Production Dockerfile
# =============================================================
#
# Purpose: This Dockerfile defines a multi-stage build process that constructs
#          a production-optimized container image for the orchestration system.
#          The implementation employs Alpine Linux base images to minimize
#          attack surface area while maintaining operational functionality.
#
# Architecture: The build process utilizes a three-stage pipeline:
#               1. Dependencies installation and compilation
#               2. Application artifact generation
#               3. Runtime environment configuration
#
# Security Considerations:
#   - Non-root user execution (UID 1000)
#   - Minimal base image (python:3.11-alpine)
#   - No unnecessary build tools in runtime image
#   - Explicit capability dropping via Docker runtime
#
# Version: 1.0.0
# Last Modified: September 26, 2025

# Stage 1: Python Dependencies Builder
# -------------------------------------
FROM python:3.11-alpine AS python-builder

# Install compilation dependencies required for native extensions
RUN apk add --no-cache \
    gcc \
    musl-dev \
    linux-headers \
    g++ \
    make \
    cmake \
    postgresql-dev \
    libffi-dev \
    openssl-dev \
    cargo \
    rust

# Establish working directory for dependency installation
WORKDIR /build

# Copy dependency specification
COPY requirements.txt .

# Install Python dependencies with compilation artifacts
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 2: Node.js Dependencies Builder
# --------------------------------------
FROM node:18-alpine AS node-builder

# Establish working directory
WORKDIR /build

# Copy Node.js dependency specifications
COPY package.json package-lock.json* ./

# Install Node.js dependencies with production flag
RUN npm ci --only=production

# Copy MCP server source code
COPY mcp_servers/ ./mcp_servers/

# Stage 3: Production Runtime Environment
# ----------------------------------------
FROM python:3.11-alpine

# Install runtime dependencies only
RUN apk add --no-cache \
    postgresql-client \
    nodejs \
    npm \
    curl \
    bash \
    git \
    && rm -rf /var/cache/apk/*

# Create non-root user for application execution
RUN addgroup -g 1000 orchestrator \
    && adduser -D -u 1000 -G orchestrator orchestrator

# Establish application directory structure
WORKDIR /app

# Copy Python dependencies from builder stage
COPY --from=python-builder /install /usr/local

# Copy Node.js dependencies from builder stage
COPY --from=node-builder /build/node_modules ./node_modules
COPY --from=node-builder /build/mcp_servers ./mcp_servers

# Copy application source code
COPY --chown=orchestrator:orchestrator . .

# Create necessary directories with appropriate permissions
RUN mkdir -p /app/logs /app/data /app/checkpoints /app/sandboxes/temp \
    && chown -R orchestrator:orchestrator /app

# Configure environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    NODE_ENV=production \
    LOG_LEVEL=INFO \
    AI_ORCHESTRATION_HOME=/app

# Switch to non-root user
USER orchestrator

# Health check configuration
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Expose service ports
EXPOSE 3000 8000 8080 9090 9091 9092

# Define entry point script
ENTRYPOINT ["python", "scripts/initialize_system.py"]

# Default command arguments
CMD ["--config", "/app/config/production.yaml"]