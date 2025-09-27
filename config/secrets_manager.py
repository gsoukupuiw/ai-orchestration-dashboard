#!/usr/bin/env python3
"""
Secure Secrets Management System
Centralized secrets management with environment variable support
"""

import os
import json
import logging
from typing import Dict, Optional, Any
from dataclasses import dataclass
from pathlib import Path
import uuid
import hashlib
from datetime import datetime

logger = logging.getLogger(__name__)

@dataclass
class SecretConfig:
    """Configuration for a secret"""
    key: str
    env_var: str
    default_dev: Optional[str] = None
    required: bool = True
    description: str = ""

class SecretsManager:
    """Centralized secrets management"""

    def __init__(self):
        self.secrets: Dict[str, SecretConfig] = {}
        self._setup_default_secrets()
        self._loaded_secrets: Dict[str, str] = {}

    def _setup_default_secrets(self):
        """Setup default secret configurations"""
        self.secrets.update({
            # Database secrets
            "qdrant_api_key": SecretConfig(
                key="qdrant_api_key",
                env_var="QDRANT_API_KEY",
                default_dev=self._generate_secure_key("qdrant"),
                description="Qdrant vector database API key"
            ),
            "redis_password": SecretConfig(
                key="redis_password",
                env_var="REDIS_PASSWORD",
                default_dev=self._generate_secure_key("redis"),
                description="Redis cache password"
            ),
            "neo4j_password": SecretConfig(
                key="neo4j_password",
                env_var="NEO4J_PASSWORD",
                default_dev=self._generate_secure_key("neo4j"),
                description="Neo4j graph database password"
            ),
            "neo4j_username": SecretConfig(
                key="neo4j_username",
                env_var="NEO4J_USERNAME",
                default_dev="neo4j",
                description="Neo4j graph database username"
            ),

            # AI Service secrets
            "openai_api_key": SecretConfig(
                key="openai_api_key",
                env_var="OPENAI_API_KEY",
                required=False,
                description="OpenAI API key for AI services"
            ),
            "anthropic_api_key": SecretConfig(
                key="anthropic_api_key",
                env_var="ANTHROPIC_API_KEY",
                required=False,
                description="Anthropic API key for Claude services"
            ),

            # System secrets
            "litellm_master_key": SecretConfig(
                key="litellm_master_key",
                env_var="LITELLM_MASTER_KEY",
                default_dev=self._generate_secure_key("litellm"),
                description="LiteLLM proxy master key"
            ),
            "system_secret_key": SecretConfig(
                key="system_secret_key",
                env_var="SYSTEM_SECRET_KEY",
                default_dev=self._generate_secure_key("system"),
                description="System-wide secret key for internal auth"
            ),

            # Security secrets
            "jwt_secret": SecretConfig(
                key="jwt_secret",
                env_var="JWT_SECRET",
                default_dev=self._generate_secure_key("jwt"),
                description="JWT token signing secret"
            ),
            "encryption_key": SecretConfig(
                key="encryption_key",
                env_var="ENCRYPTION_KEY",
                default_dev=self._generate_secure_key("encryption", length=32),
                description="Data encryption key"
            )
        })

    def _generate_secure_key(self, prefix: str, length: int = 32) -> str:
        """Generate a secure random key"""
        timestamp = str(datetime.now().timestamp())
        random_uuid = str(uuid.uuid4())
        combined = f"{prefix}-{timestamp}-{random_uuid}"

        # Create a hash for deterministic but secure key
        hash_obj = hashlib.sha256(combined.encode())
        key = hash_obj.hexdigest()[:length]

        return f"{prefix}_{key}"

    def load_secrets(self) -> Dict[str, str]:
        """Load all secrets from environment or defaults"""
        if self._loaded_secrets:
            return self._loaded_secrets

        missing_required = []

        for secret_key, config in self.secrets.items():
            # Try to get from environment
            value = os.getenv(config.env_var)

            if value:
                self._loaded_secrets[secret_key] = value
                logger.info(f"Loaded secret '{secret_key}' from environment")
            elif config.default_dev and self._is_development():
                self._loaded_secrets[secret_key] = config.default_dev
                logger.warning(f"Using development default for secret '{secret_key}'")
            elif config.required:
                missing_required.append(config.env_var)
            else:
                logger.info(f"Optional secret '{secret_key}' not configured")

        if missing_required:
            logger.error(f"Missing required secrets: {missing_required}")
            raise ValueError(f"Missing required environment variables: {', '.join(missing_required)}")

        return self._loaded_secrets

    def get_secret(self, key: str) -> Optional[str]:
        """Get a specific secret value"""
        if not self._loaded_secrets:
            self.load_secrets()

        return self._loaded_secrets.get(key)

    def get_database_config(self) -> Dict[str, Any]:
        """Get database connection configuration"""
        return {
            "qdrant": {
                "url": "http://localhost:6333",
                "api_key": self.get_secret("qdrant_api_key")
            },
            "redis": {
                "host": "localhost",
                "port": 6379,
                "password": self.get_secret("redis_password")
            },
            "neo4j": {
                "uri": "bolt://localhost:7687",
                "username": self.get_secret("neo4j_username"),
                "password": self.get_secret("neo4j_password")
            }
        }

    def get_ai_service_config(self) -> Dict[str, Any]:
        """Get AI service configuration"""
        return {
            "openai_api_key": self.get_secret("openai_api_key"),
            "anthropic_api_key": self.get_secret("anthropic_api_key"),
            "litellm_master_key": self.get_secret("litellm_master_key")
        }

    def _is_development(self) -> bool:
        """Check if running in development mode"""
        return os.getenv("ENVIRONMENT", "development").lower() in ["development", "dev", "local"]

    def generate_env_template(self) -> str:
        """Generate environment template file"""
        template_lines = [
            "# AI Orchestration Platform - Environment Configuration",
            "# Copy this file to .env and configure your secrets",
            "",
            "# Environment (development, staging, production)",
            "ENVIRONMENT=development",
            ""
        ]

        for config in self.secrets.values():
            template_lines.extend([
                f"# {config.description}",
                f"{config.env_var}={'your_secret_here' if config.required else '# optional'}",
                ""
            ])

        return "\n".join(template_lines)

    def validate_secrets(self) -> Dict[str, Any]:
        """Validate all configured secrets"""
        validation_results = {
            "timestamp": datetime.now().isoformat(),
            "total_secrets": len(self.secrets),
            "loaded_secrets": 0,
            "missing_required": [],
            "missing_optional": [],
            "validation_status": "UNKNOWN"
        }

        try:
            loaded = self.load_secrets()
            validation_results["loaded_secrets"] = len(loaded)

            for secret_key, config in self.secrets.items():
                if secret_key not in loaded:
                    if config.required:
                        validation_results["missing_required"].append({
                            "key": secret_key,
                            "env_var": config.env_var,
                            "description": config.description
                        })
                    else:
                        validation_results["missing_optional"].append({
                            "key": secret_key,
                            "env_var": config.env_var,
                            "description": config.description
                        })

            # Determine validation status
            if validation_results["missing_required"]:
                validation_results["validation_status"] = "FAILED"
            elif validation_results["missing_optional"]:
                validation_results["validation_status"] = "PARTIAL"
            else:
                validation_results["validation_status"] = "SUCCESS"

        except Exception as e:
            validation_results["validation_status"] = "ERROR"
            validation_results["error"] = str(e)

        return validation_results

# Global secrets manager instance
secrets_manager = SecretsManager()

def get_secrets_manager() -> SecretsManager:
    """Get the global secrets manager instance"""
    return secrets_manager

def load_secrets() -> Dict[str, str]:
    """Load secrets using the global manager"""
    return secrets_manager.load_secrets()

def get_secret(key: str) -> Optional[str]:
    """Get a secret using the global manager"""
    return secrets_manager.get_secret(key)

def get_database_config() -> Dict[str, Any]:
    """Get database configuration using the global manager"""
    return secrets_manager.get_database_config()

def get_ai_service_config() -> Dict[str, Any]:
    """Get AI service configuration using the global manager"""
    return secrets_manager.get_ai_service_config()

if __name__ == "__main__":
    # Generate environment template
    manager = SecretsManager()

    # Create .env template
    template = manager.generate_env_template()
    with open(".env.template", "w") as f:
        f.write(template)

    print("Generated .env.template file")

    # Validate current secrets
    results = manager.validate_secrets()
    print(f"\nSecrets validation: {results['validation_status']}")
    print(f"Loaded: {results['loaded_secrets']}/{results['total_secrets']} secrets")

    if results["missing_required"]:
        print(f"Missing required secrets: {len(results['missing_required'])}")
        for secret in results["missing_required"]:
            print(f"  - {secret['env_var']}: {secret['description']}")