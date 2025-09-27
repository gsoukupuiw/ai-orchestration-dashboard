#!/usr/bin/env python3
"""
Test Authentication Fixes
Verify that Qdrant and Neo4j authentication are working
"""

import asyncio
import logging
import os
from knowledge_base.hybrid_knowledge_base import VectorStore, GraphStore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_qdrant_auth():
    """Test Qdrant authentication"""
    print("Testing Qdrant authentication...")

    try:
        # Test with API key
        vector_store = VectorStore(api_key="secure_qdrant_key_123")

        # Try to initialize collection (this will test connectivity)
        await vector_store.initialize_collection()

        print("SUCCESS: Qdrant authentication working")
        return True

    except Exception as e:
        print(f"FAILED: Qdrant authentication error: {e}")
        return False

def test_neo4j_auth():
    """Test Neo4j authentication"""
    print("Testing Neo4j authentication...")

    try:
        # Test with credentials
        graph_store = GraphStore(
            uri="bolt://localhost:7687",
            user="neo4j",
            password="testpass123"
        )

        # Test simple query
        results = graph_store.search("test", top_k=1)

        print("SUCCESS: Neo4j authentication working")
        return True

    except Exception as e:
        print(f"FAILED: Neo4j authentication error: {e}")
        # Check if it's the parameter issue
        if "multiple values for argument" in str(e):
            print("DETECTED: Parameter passing issue in Neo4j queries")
        return False

async def main():
    """Test all authentication systems"""
    print("Testing authentication fixes...")

    qdrant_ok = await test_qdrant_auth()
    neo4j_ok = test_neo4j_auth()

    print(f"\nAuthentication Test Results:")
    print(f"Qdrant: {'PASS' if qdrant_ok else 'FAIL'}")
    print(f"Neo4j: {'PASS' if neo4j_ok else 'FAIL'}")

    overall_success = qdrant_ok and neo4j_ok
    print(f"Overall: {'PASS' if overall_success else 'FAIL'}")

    return overall_success

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)