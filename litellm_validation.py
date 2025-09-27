#!/usr/bin/env python3
"""
LiteLLM Validation Script
Validates LiteLLM configuration and basic functionality
"""

import logging
import yaml
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def validate_litellm_config():
    """Validate LiteLLM configuration files"""
    logger.info("🔍 Validating LiteLLM configuration...")

    config_files = [
        "config/litellm_config.yaml",
        "config/litellm_minimal.yaml"
    ]

    validation_results = {}

    for config_file in config_files:
        try:
            config_path = Path(config_file)
            if not config_path.exists():
                logger.error(f"❌ Config file not found: {config_file}")
                validation_results[config_file] = False
                continue

            # Try to parse YAML
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)

            # Basic validation
            if 'model_list' in config and len(config['model_list']) > 0:
                logger.info(f"✅ {config_file} is valid - {len(config['model_list'])} models configured")
                validation_results[config_file] = True
            else:
                logger.error(f"❌ {config_file} has no models configured")
                validation_results[config_file] = False

        except Exception as e:
            logger.error(f"❌ Failed to validate {config_file}: {e}")
            validation_results[config_file] = False

    # Check LiteLLM installation
    try:
        import litellm
        # Try to get version, but don't fail if not available
        try:
            version = getattr(litellm, '__version__', 'unknown')
            logger.info(f"✅ LiteLLM package installed - version: {version}")
        except:
            logger.info("✅ LiteLLM package installed - version unknown")
        validation_results['litellm_package'] = True
    except Exception as e:
        logger.error(f"❌ LiteLLM package not available: {e}")
        validation_results['litellm_package'] = False

    # Summary
    passed = sum(validation_results.values())
    total = len(validation_results)

    logger.info(f"📊 LiteLLM Validation Results: {passed}/{total} checks passed")

    for check, result in validation_results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"  {status} {check}")

    success_rate = passed / total * 100
    logger.info(f"📈 Success rate: {success_rate:.1f}%")

    # Consider it successful if config files are valid and package is installed
    basic_success = validation_results.get('litellm_package', False) and any(
        validation_results.get(f, False) for f in config_files
    )

    if basic_success:
        logger.info("✅ LiteLLM basic configuration validated")
        logger.info("📝 Note: Full proxy testing requires API keys and may have encoding issues on Windows")
    else:
        logger.error("❌ LiteLLM configuration validation failed")

    return basic_success

if __name__ == "__main__":
    success = validate_litellm_config()

    if success:
        logger.info("🎉 LiteLLM validation passed!")
    else:
        logger.error("❌ LiteLLM validation failed")