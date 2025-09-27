#!/usr/bin/env python3
"""
Simple Authentication Test
Test Qdrant and Neo4j authentication directly
"""

import os

def test_qdrant_auth():
    """Test Qdrant authentication"""
    print("Testing Qdrant authentication...")

    try:
        from qdrant_client import QdrantClient

        # Test with API key (disable SSL for local testing)
        client = QdrantClient(
            host="localhost",
            port=6333,
            api_key="secure_qdrant_key_123",
            https=False  # Use HTTP instead of HTTPS
        )

        # Simple health check
        collections = client.get_collections()
        print(f"SUCCESS: Qdrant authentication working, found {len(collections.collections)} collections")
        return True

    except Exception as e:
        print(f"FAILED: Qdrant authentication error: {e}")
        return False

def test_neo4j_auth():
    """Test Neo4j authentication"""
    print("Testing Neo4j authentication...")

    try:
        from neo4j import GraphDatabase

        # Test with credentials
        driver = GraphDatabase.driver(
            "bolt://localhost:7687",
            auth=("neo4j", "testpass123")
        )

        # Test simple query
        with driver.session() as session:
            result = session.run("RETURN 'Hello Neo4j' as message")
            record = result.single()
            message = record["message"]

        driver.close()
        print(f"SUCCESS: Neo4j authentication working, response: {message}")
        return True

    except Exception as e:
        print(f"FAILED: Neo4j authentication error: {e}")
        return False

def test_redis_auth():
    """Test Redis authentication"""
    print("Testing Redis authentication...")

    try:
        import redis

        # Test with password (using current container password)
        r = redis.Redis(
            host='localhost',
            port=6379,
            password='redis_secure_123',  # Using current container password
            decode_responses=True
        )

        # Test ping
        result = r.ping()
        print(f"SUCCESS: Redis authentication working, ping: {result}")
        return True

    except Exception as e:
        print(f"FAILED: Redis authentication error: {e}")
        return False

def main():
    """Test all authentication systems"""
    print("Testing authentication systems...")

    qdrant_ok = test_qdrant_auth()
    neo4j_ok = test_neo4j_auth()
    redis_ok = test_redis_auth()

    print(f"\nAuthentication Test Results:")
    print(f"Qdrant: {'PASS' if qdrant_ok else 'FAIL'}")
    print(f"Neo4j: {'PASS' if neo4j_ok else 'FAIL'}")
    print(f"Redis: {'PASS' if redis_ok else 'FAIL'}")

    overall_success = qdrant_ok and neo4j_ok and redis_ok
    print(f"Overall: {'PASS' if overall_success else 'FAIL'}")

    return overall_success

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)