#!/usr/bin/env python3
"""
Infrastructure Connectivity Test
Validates that all deployed services are working correctly
"""

import asyncio
import httpx
import redis
import json
import time
from datetime import datetime
from qdrant_client import QdrantClient
from neo4j import GraphDatabase

async def test_qdrant():
    """Test Qdrant vector database connectivity"""
    try:
        # Test REST API
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get("http://localhost:6333/")
            if response.status_code == 200:
                data = response.json()
                version = data.get('version', 'unknown')

                # Test collections endpoint
                collections_response = await client.get("http://localhost:6333/collections")
                if collections_response.status_code == 200:
                    return {
                        "status": "healthy",
                        "version": version,
                        "collections_accessible": True,
                        "response_time_ms": response.elapsed.total_seconds() * 1000
                    }

        return {"status": "unhealthy", "error": "API endpoints not responding"}

    except Exception as e:
        return {"status": "error", "error": str(e)}

def test_neo4j():
    """Test Neo4j graph database connectivity"""
    try:
        # Test connection
        driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "testpass123"))

        # Test query
        with driver.session() as session:
            result = session.run("RETURN 'Hello Neo4j' as message")
            record = result.single()
            message = record["message"]

            # Test database info
            db_info = session.run("CALL dbms.components() YIELD name, versions, edition")
            info = list(db_info)

        driver.close()

        return {
            "status": "healthy",
            "test_query": message,
            "components": len(info),
            "connection": "successful"
        }

    except Exception as e:
        return {"status": "error", "error": str(e)}

def test_redis():
    """Test Redis cache connectivity"""
    try:
        # Connect to Redis
        r = redis.Redis(host='localhost', port=6379, password='redis_secure_123', decode_responses=True)

        # Test ping
        ping_result = r.ping()

        # Test set/get
        test_key = "connectivity_test"
        test_value = f"test_{int(time.time())}"
        r.set(test_key, test_value, ex=60)  # 60 second expiry
        retrieved_value = r.get(test_key)

        # Test info
        info = r.info('server')
        redis_version = info.get('redis_version', 'unknown')

        return {
            "status": "healthy",
            "ping": ping_result,
            "set_get_test": retrieved_value == test_value,
            "version": redis_version,
            "uptime": info.get('uptime_in_seconds', 0)
        }

    except Exception as e:
        return {"status": "error", "error": str(e)}

async def test_all_services():
    """Test connectivity to all infrastructure services"""
    print("Testing infrastructure connectivity...")

    start_time = time.time()

    # Test each service
    results = {
        "timestamp": datetime.now().isoformat(),
        "test_results": {}
    }

    # Test Qdrant (async)
    print("  Testing Qdrant...")
    qdrant_result = await test_qdrant()
    results["test_results"]["qdrant"] = qdrant_result
    print(f"    Qdrant: {qdrant_result['status']}")

    # Test Neo4j (sync)
    print("  Testing Neo4j...")
    neo4j_result = test_neo4j()
    results["test_results"]["neo4j"] = neo4j_result
    print(f"    Neo4j: {neo4j_result['status']}")

    # Test Redis (sync)
    print("  Testing Redis...")
    redis_result = test_redis()
    results["test_results"]["redis"] = redis_result
    print(f"    Redis: {redis_result['status']}")

    total_time = time.time() - start_time

    # Summary
    healthy_services = sum(1 for r in results["test_results"].values() if r["status"] == "healthy")
    total_services = len(results["test_results"])

    results["summary"] = {
        "total_services": total_services,
        "healthy_services": healthy_services,
        "success_rate": healthy_services / total_services,
        "all_healthy": healthy_services == total_services,
        "total_test_time_seconds": total_time
    }

    # Save results
    with open('infrastructure_connectivity_test.json', 'w') as f:
        json.dump(results, f, indent=2)

    # Print detailed results
    print(f"\nINFRASTRUCTURE CONNECTIVITY TEST RESULTS")
    print(f"=========================================")
    print(f"Timestamp: {results['timestamp']}")
    print(f"Total Services: {total_services}")
    print(f"Healthy Services: {healthy_services}")
    print(f"Success Rate: {results['summary']['success_rate']*100:.1f}%")
    print(f"Test Duration: {total_time:.2f}s")

    print(f"\nDETAILED RESULTS:")
    for service, result in results["test_results"].items():
        status = result["status"]
        status_symbol = "✓" if status == "healthy" else "✗"
        print(f"  {status_symbol} {service.upper()}: {status}")

        if status == "healthy":
            if service == "qdrant":
                print(f"    - Version: {result.get('version', 'unknown')}")
                print(f"    - Response time: {result.get('response_time_ms', 0):.1f}ms")
            elif service == "neo4j":
                print(f"    - Test query: {result.get('test_query', 'N/A')}")
                print(f"    - Components loaded: {result.get('components', 0)}")
            elif service == "redis":
                print(f"    - Version: {result.get('version', 'unknown')}")
                print(f"    - Uptime: {result.get('uptime', 0)}s")
                print(f"    - Set/Get test: {result.get('set_get_test', False)}")
        else:
            print(f"    - Error: {result.get('error', 'Unknown error')}")

    if results["summary"]["all_healthy"]:
        print(f"\nSUCCESS: All infrastructure services are healthy and ready!")
        print(f"Infrastructure deployment completed successfully.")
        return True
    else:
        failed_count = total_services - healthy_services
        print(f"\nPARTIAL SUCCESS: {failed_count} services failed connectivity tests")
        return False

if __name__ == "__main__":
    success = asyncio.run(test_all_services())
    exit(0 if success else 1)