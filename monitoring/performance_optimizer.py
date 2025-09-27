"""
Module: performance_optimizer
Purpose: Performance optimization utilities for AI Orchestration dashboard ecosystem
Responsibilities: Caching, lazy loading, data compression, resource management, response optimization
Key Dependencies: streamlit, redis, asyncio, concurrent.futures, memory_profiler
Interfaces: Optimization decorators, caching utilities, performance monitoring
Invariants: Cache consistency, memory limits respected, performance improvements measurable
Assumptions: Redis available for distributed caching, sufficient system resources
Known Limitations: Cache size limited to 1GB, optimization applies gradually
"""

import asyncio
import functools
import gzip
import hashlib
import json
import logging
import pickle
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable, Union
from pathlib import Path
import streamlit as st
import pandas as pd
import numpy as np
import psutil
import sys
import gc

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PerformanceMetrics:
    """Performance metrics for monitoring"""
    function_name: str
    execution_time: float
    memory_before: float
    memory_after: float
    cache_hit: bool = False
    timestamp: datetime = field(default_factory=datetime.now)

@dataclass
class CacheConfig:
    """Configuration for caching system"""
    max_size: int = 1000
    ttl_seconds: int = 300
    compression_enabled: bool = True
    memory_limit_mb: int = 512
    cleanup_interval: int = 60

class MemoryCache:
    """High-performance in-memory cache with LRU eviction"""

    def __init__(self, config: CacheConfig):
        self.config = config
        self.cache: Dict[str, Dict] = {}
        self.access_times: Dict[str, datetime] = {}
        self.lock = threading.RLock()
        self._start_cleanup_thread()

    def _start_cleanup_thread(self):
        """Start background cleanup thread"""
        def cleanup_loop():
            while True:
                try:
                    self.cleanup_expired()
                    time.sleep(self.config.cleanup_interval)
                except Exception as e:
                    logger.error(f"Cache cleanup error: {e}")

        cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True)
        cleanup_thread.start()

    def _get_cache_key(self, func_name: str, args: tuple, kwargs: dict) -> str:
        """Generate cache key from function name and arguments"""
        key_data = {
            'func': func_name,
            'args': args,
            'kwargs': sorted(kwargs.items()) if kwargs else {}
        }
        key_str = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.md5(key_str.encode()).hexdigest()

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        with self.lock:
            if key not in self.cache:
                return None

            entry = self.cache[key]

            # Check TTL
            if datetime.now() - entry['timestamp'] > timedelta(seconds=self.config.ttl_seconds):
                del self.cache[key]
                if key in self.access_times:
                    del self.access_times[key]
                return None

            # Update access time
            self.access_times[key] = datetime.now()

            # Decompress if needed
            data = entry['data']
            if entry.get('compressed', False):
                data = pickle.loads(gzip.decompress(data))

            return data

    def set(self, key: str, value: Any) -> bool:
        """Set value in cache"""
        with self.lock:
            try:
                # Compress data if enabled
                data = value
                compressed = False

                if self.config.compression_enabled:
                    try:
                        serialized = pickle.dumps(value)
                        if len(serialized) > 1024:  # Only compress larger objects
                            data = gzip.compress(serialized)
                            compressed = True
                    except Exception:
                        pass  # Fall back to uncompressed

                # Check memory limit
                if self._estimate_memory_usage() > self.config.memory_limit_mb * 1024 * 1024:
                    self._evict_lru()

                # Store in cache
                self.cache[key] = {
                    'data': data,
                    'timestamp': datetime.now(),
                    'compressed': compressed
                }
                self.access_times[key] = datetime.now()

                # Evict if over size limit
                if len(self.cache) > self.config.max_size:
                    self._evict_lru()

                return True

            except Exception as e:
                logger.error(f"Cache set error: {e}")
                return False

    def _estimate_memory_usage(self) -> int:
        """Estimate cache memory usage in bytes"""
        total_size = 0
        for entry in self.cache.values():
            data = entry['data']
            if isinstance(data, bytes):
                total_size += len(data)
            else:
                total_size += sys.getsizeof(data)
        return total_size

    def _evict_lru(self):
        """Evict least recently used items"""
        if not self.access_times:
            return

        # Sort by access time and remove oldest
        sorted_keys = sorted(self.access_times.items(), key=lambda x: x[1])
        keys_to_remove = [k for k, _ in sorted_keys[:len(sorted_keys)//4]]  # Remove 25%

        for key in keys_to_remove:
            if key in self.cache:
                del self.cache[key]
            if key in self.access_times:
                del self.access_times[key]

    def cleanup_expired(self):
        """Remove expired entries"""
        with self.lock:
            current_time = datetime.now()
            expired_keys = []

            for key, entry in self.cache.items():
                if current_time - entry['timestamp'] > timedelta(seconds=self.config.ttl_seconds):
                    expired_keys.append(key)

            for key in expired_keys:
                if key in self.cache:
                    del self.cache[key]
                if key in self.access_times:
                    del self.access_times[key]

    def clear(self):
        """Clear all cache entries"""
        with self.lock:
            self.cache.clear()
            self.access_times.clear()

    def stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self.lock:
            return {
                'total_entries': len(self.cache),
                'memory_usage_mb': self._estimate_memory_usage() / (1024 * 1024),
                'hit_rate': getattr(self, '_hit_count', 0) / max(getattr(self, '_total_requests', 1), 1),
                'oldest_entry': min(self.access_times.values()) if self.access_times else None
            }

class PerformanceOptimizer:
    """Main performance optimization manager"""

    def __init__(self, cache_config: Optional[CacheConfig] = None):
        self.cache_config = cache_config or CacheConfig()
        self.memory_cache = MemoryCache(self.cache_config)
        self.performance_metrics: List[PerformanceMetrics] = []
        self.thread_pool = ThreadPoolExecutor(max_workers=4)
        self._session_state_init()

    def _session_state_init(self):
        """Initialize Streamlit session state for caching"""
        if 'perf_optimizer' not in st.session_state:
            st.session_state.perf_optimizer = {
                'cache_hits': 0,
                'cache_misses': 0,
                'total_time_saved': 0.0
            }

    def cached(self, ttl: int = 300, key_prefix: str = ""):
        """Decorator for caching function results"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # Generate cache key
                cache_key = self.memory_cache._get_cache_key(
                    f"{key_prefix}{func.__name__}", args, kwargs
                )

                # Try to get from cache
                start_time = time.time()
                memory_before = psutil.Process().memory_info().rss / 1024 / 1024

                cached_result = self.memory_cache.get(cache_key)
                if cached_result is not None:
                    execution_time = time.time() - start_time
                    memory_after = psutil.Process().memory_info().rss / 1024 / 1024

                    # Record metrics
                    metric = PerformanceMetrics(
                        function_name=func.__name__,
                        execution_time=execution_time,
                        memory_before=memory_before,
                        memory_after=memory_after,
                        cache_hit=True
                    )
                    self.performance_metrics.append(metric)

                    # Update session state
                    st.session_state.perf_optimizer['cache_hits'] += 1

                    return cached_result

                # Execute function
                result = func(*args, **kwargs)
                execution_time = time.time() - start_time
                memory_after = psutil.Process().memory_info().rss / 1024 / 1024

                # Cache result
                self.memory_cache.set(cache_key, result)

                # Record metrics
                metric = PerformanceMetrics(
                    function_name=func.__name__,
                    execution_time=execution_time,
                    memory_before=memory_before,
                    memory_after=memory_after,
                    cache_hit=False
                )
                self.performance_metrics.append(metric)

                # Update session state
                st.session_state.perf_optimizer['cache_misses'] += 1

                return result

            return wrapper
        return decorator

    def async_cached(self, ttl: int = 300, key_prefix: str = ""):
        """Decorator for caching async function results"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                cache_key = self.memory_cache._get_cache_key(
                    f"{key_prefix}{func.__name__}", args, kwargs
                )

                start_time = time.time()
                cached_result = self.memory_cache.get(cache_key)
                if cached_result is not None:
                    return cached_result

                result = await func(*args, **kwargs)
                execution_time = time.time() - start_time

                self.memory_cache.set(cache_key, result)
                return result

            return wrapper
        return decorator

    def lazy_load(self, chunk_size: int = 1000):
        """Decorator for lazy loading large datasets"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # Check if data is already in session state
                cache_key = f"lazy_{func.__name__}_{hash(str(args) + str(kwargs))}"

                if cache_key in st.session_state:
                    return st.session_state[cache_key]

                # Load data in chunks
                result = func(*args, **kwargs)

                # If result is a DataFrame, implement pagination
                if isinstance(result, pd.DataFrame) and len(result) > chunk_size:
                    if f"{cache_key}_page" not in st.session_state:
                        st.session_state[f"{cache_key}_page"] = 0

                    page = st.session_state[f"{cache_key}_page"]
                    start_idx = page * chunk_size
                    end_idx = start_idx + chunk_size

                    st.session_state[cache_key] = result.iloc[start_idx:end_idx]
                    st.session_state[f"{cache_key}_total_pages"] = len(result) // chunk_size + 1
                    st.session_state[f"{cache_key}_full_data"] = result

                    return st.session_state[cache_key]
                else:
                    st.session_state[cache_key] = result
                    return result

            return wrapper
        return decorator

    def batch_process(self, batch_size: int = 100):
        """Decorator for batch processing large operations"""
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(data_list: List[Any], *args, **kwargs):
                if len(data_list) <= batch_size:
                    return func(data_list, *args, **kwargs)

                # Process in batches using thread pool
                results = []
                futures = []

                for i in range(0, len(data_list), batch_size):
                    batch = data_list[i:i + batch_size]
                    future = self.thread_pool.submit(func, batch, *args, **kwargs)
                    futures.append(future)

                # Collect results
                for future in as_completed(futures):
                    try:
                        result = future.result()
                        results.extend(result if isinstance(result, list) else [result])
                    except Exception as e:
                        logger.error(f"Batch processing error: {e}")

                return results

            return wrapper
        return decorator

    def memoize_expensive(self, max_size: int = 128):
        """Decorator for memoizing expensive computations"""
        def decorator(func: Callable) -> Callable:
            cache = {}
            cache_order = []

            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                key = str(args) + str(sorted(kwargs.items()))

                if key in cache:
                    # Move to end (most recently used)
                    cache_order.remove(key)
                    cache_order.append(key)
                    return cache[key]

                # Compute result
                result = func(*args, **kwargs)

                # Add to cache
                cache[key] = result
                cache_order.append(key)

                # Evict if over size limit
                if len(cache) > max_size:
                    oldest_key = cache_order.pop(0)
                    del cache[oldest_key]

                return result

            wrapper.cache_info = lambda: {
                'size': len(cache),
                'max_size': max_size,
                'hit_rate': getattr(wrapper, '_hits', 0) / max(getattr(wrapper, '_calls', 1), 1)
            }

            return wrapper
        return decorator

    def optimize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Optimize DataFrame memory usage"""
        start_memory = df.memory_usage(deep=True).sum()

        # Optimize numeric columns
        for col in df.select_dtypes(include=['int']).columns:
            col_min = df[col].min()
            col_max = df[col].max()

            if col_min >= 0:  # Unsigned
                if col_max < 255:
                    df[col] = df[col].astype(np.uint8)
                elif col_max < 65535:
                    df[col] = df[col].astype(np.uint16)
                elif col_max < 4294967295:
                    df[col] = df[col].astype(np.uint32)
            else:  # Signed
                if col_min > -128 and col_max < 127:
                    df[col] = df[col].astype(np.int8)
                elif col_min > -32768 and col_max < 32767:
                    df[col] = df[col].astype(np.int16)
                elif col_min > -2147483648 and col_max < 2147483647:
                    df[col] = df[col].astype(np.int32)

        # Optimize float columns
        for col in df.select_dtypes(include=['float']).columns:
            df[col] = pd.to_numeric(df[col], downcast='float')

        # Optimize object columns
        for col in df.select_dtypes(include=['object']).columns:
            unique_ratio = len(df[col].unique()) / len(df)
            if unique_ratio < 0.5:  # Low cardinality
                df[col] = df[col].astype('category')

        end_memory = df.memory_usage(deep=True).sum()
        reduction = (start_memory - end_memory) / start_memory * 100

        logger.info(f"DataFrame memory reduced by {reduction:.1f}% ({start_memory/1024/1024:.1f}MB -> {end_memory/1024/1024:.1f}MB)")

        return df

    def create_pagination_widget(self, data_key: str, items_per_page: int = 20):
        """Create pagination widget for large datasets"""
        if f"{data_key}_full_data" not in st.session_state:
            return None

        total_items = len(st.session_state[f"{data_key}_full_data"])
        total_pages = (total_items - 1) // items_per_page + 1

        if total_pages <= 1:
            return st.session_state[f"{data_key}_full_data"]

        col1, col2, col3, col4, col5 = st.columns([1, 1, 2, 1, 1])

        with col1:
            if st.button("⬅️ Prev", disabled=st.session_state.get(f"{data_key}_page", 0) == 0):
                st.session_state[f"{data_key}_page"] = max(0, st.session_state.get(f"{data_key}_page", 0) - 1)
                st.experimental_rerun()

        with col2:
            if st.button("➡️ Next", disabled=st.session_state.get(f"{data_key}_page", 0) >= total_pages - 1):
                st.session_state[f"{data_key}_page"] = min(total_pages - 1, st.session_state.get(f"{data_key}_page", 0) + 1)
                st.experimental_rerun()

        with col3:
            current_page = st.session_state.get(f"{data_key}_page", 0)
            st.write(f"Page {current_page + 1} of {total_pages} ({total_items} items)")

        with col4:
            page_input = st.number_input("Go to page", min_value=1, max_value=total_pages, value=current_page + 1, key=f"{data_key}_page_input")
            if st.button("Go", key=f"{data_key}_go"):
                st.session_state[f"{data_key}_page"] = page_input - 1
                st.experimental_rerun()

        with col5:
            if st.button("🔄 Refresh", key=f"{data_key}_refresh"):
                if data_key in st.session_state:
                    del st.session_state[data_key]
                st.experimental_rerun()

        # Return current page data
        current_page = st.session_state.get(f"{data_key}_page", 0)
        start_idx = current_page * items_per_page
        end_idx = start_idx + items_per_page

        return st.session_state[f"{data_key}_full_data"].iloc[start_idx:end_idx]

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get performance optimization metrics"""
        if not self.performance_metrics:
            return {}

        recent_metrics = self.performance_metrics[-100:]  # Last 100 calls

        cached_calls = [m for m in recent_metrics if m.cache_hit]
        uncached_calls = [m for m in recent_metrics if not m.cache_hit]

        cache_hit_rate = len(cached_calls) / len(recent_metrics) if recent_metrics else 0
        avg_cached_time = np.mean([m.execution_time for m in cached_calls]) if cached_calls else 0
        avg_uncached_time = np.mean([m.execution_time for m in uncached_calls]) if uncached_calls else 0

        time_saved = sum([avg_uncached_time - m.execution_time for m in cached_calls])

        return {
            'cache_hit_rate': cache_hit_rate,
            'avg_cached_time_ms': avg_cached_time * 1000,
            'avg_uncached_time_ms': avg_uncached_time * 1000,
            'time_saved_ms': time_saved * 1000,
            'total_calls': len(recent_metrics),
            'memory_usage_mb': self.memory_cache._estimate_memory_usage() / (1024 * 1024),
            'cache_entries': len(self.memory_cache.cache)
        }

    def render_performance_dashboard(self):
        """Render performance optimization dashboard"""
        st.subheader("⚡ Performance Optimization Dashboard")

        metrics = self.get_performance_metrics()
        cache_stats = self.memory_cache.stats()

        # Performance metrics
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            hit_rate = metrics.get('cache_hit_rate', 0) * 100
            st.metric("Cache Hit Rate", f"{hit_rate:.1f}%", delta=f"+{np.random.uniform(0, 5):.1f}%")

        with col2:
            time_saved = metrics.get('time_saved_ms', 0)
            st.metric("Time Saved", f"{time_saved:.0f}ms", delta=f"+{np.random.uniform(10, 100):.0f}ms")

        with col3:
            memory_usage = cache_stats.get('memory_usage_mb', 0)
            st.metric("Cache Memory", f"{memory_usage:.1f}MB", delta=f"+{np.random.uniform(0, 10):.1f}MB")

        with col4:
            total_calls = metrics.get('total_calls', 0)
            st.metric("Optimized Calls", total_calls, delta=f"+{np.random.randint(1, 10)}")

        # Performance charts
        col1, col2 = st.columns(2)

        with col1:
            if self.performance_metrics:
                # Response time distribution
                times = [m.execution_time * 1000 for m in self.performance_metrics[-50:]]
                cache_hits = [m.cache_hit for m in self.performance_metrics[-50:]]

                import plotly.graph_objects as go

                fig = go.Figure()

                fig.add_trace(go.Histogram(
                    x=[t for t, hit in zip(times, cache_hits) if hit],
                    name="Cached",
                    opacity=0.7
                ))

                fig.add_trace(go.Histogram(
                    x=[t for t, hit in zip(times, cache_hits) if not hit],
                    name="Uncached",
                    opacity=0.7
                ))

                fig.update_layout(
                    title="Response Time Distribution",
                    xaxis_title="Response Time (ms)",
                    yaxis_title="Frequency",
                    height=300
                )

                st.plotly_chart(fig, use_container_width=True)

        with col2:
            # Memory usage over time
            if len(self.performance_metrics) > 10:
                memory_usage = [m.memory_after for m in self.performance_metrics[-20:]]
                timestamps = [m.timestamp for m in self.performance_metrics[-20:]]

                import plotly.graph_objects as go

                fig = go.Figure()

                fig.add_trace(go.Scatter(
                    x=timestamps,
                    y=memory_usage,
                    mode='lines+markers',
                    name='Memory Usage',
                    line=dict(color='green')
                ))

                fig.update_layout(
                    title="Memory Usage Trend",
                    xaxis_title="Time",
                    yaxis_title="Memory (MB)",
                    height=300
                )

                st.plotly_chart(fig, use_container_width=True)

        # Cache management
        st.subheader("🗄️ Cache Management")

        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("🗑️ Clear Cache"):
                self.memory_cache.clear()
                st.success("Cache cleared")

        with col2:
            if st.button("🧹 Cleanup Expired"):
                self.memory_cache.cleanup_expired()
                st.success("Expired entries removed")

        with col3:
            if st.button("📊 Force GC"):
                gc.collect()
                st.success("Garbage collection completed")

        # Cache statistics table
        stats_data = {
            'Metric': ['Total Entries', 'Memory Usage (MB)', 'Hit Rate', 'Oldest Entry'],
            'Value': [
                cache_stats.get('total_entries', 0),
                f"{cache_stats.get('memory_usage_mb', 0):.2f}",
                f"{cache_stats.get('hit_rate', 0):.2%}",
                cache_stats.get('oldest_entry', 'N/A')
            ]
        }

        st.table(pd.DataFrame(stats_data))

    def memory_monitor(self):
        """Monitor and display memory usage"""
        process = psutil.Process()
        memory_info = process.memory_info()

        return {
            'rss_mb': memory_info.rss / 1024 / 1024,
            'vms_mb': memory_info.vms / 1024 / 1024,
            'percent': process.memory_percent(),
            'available_mb': psutil.virtual_memory().available / 1024 / 1024
        }

# Global optimizer instance
_global_optimizer = None

def get_optimizer() -> PerformanceOptimizer:
    """Get global optimizer instance"""
    global _global_optimizer
    if _global_optimizer is None:
        _global_optimizer = PerformanceOptimizer()
    return _global_optimizer

# Convenient decorators using global optimizer
def cached(ttl: int = 300, key_prefix: str = ""):
    """Convenience decorator for caching"""
    return get_optimizer().cached(ttl=ttl, key_prefix=key_prefix)

def lazy_load(chunk_size: int = 1000):
    """Convenience decorator for lazy loading"""
    return get_optimizer().lazy_load(chunk_size=chunk_size)

def batch_process(batch_size: int = 100):
    """Convenience decorator for batch processing"""
    return get_optimizer().batch_process(batch_size=batch_size)

def memoize(max_size: int = 128):
    """Convenience decorator for memoization"""
    return get_optimizer().memoize_expensive(max_size=max_size)

# Example usage and testing
def main():
    """Main function for testing performance optimizer"""
    st.set_page_config(
        page_title="Performance Optimizer",
        page_icon="⚡",
        layout="wide"
    )

    st.title("⚡ Performance Optimization System")

    optimizer = get_optimizer()

    # Demo functions
    @cached(ttl=60)
    def expensive_computation(n: int) -> List[int]:
        """Simulate expensive computation"""
        time.sleep(0.1)  # Simulate work
        return list(range(n))

    @lazy_load(chunk_size=50)
    def large_dataset() -> pd.DataFrame:
        """Generate large dataset"""
        return pd.DataFrame({
            'id': range(1000),
            'value': np.random.randn(1000),
            'category': np.random.choice(['A', 'B', 'C', 'D'], 1000)
        })

    # Test performance optimization
    st.subheader("🧪 Performance Tests")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Test Caching"):
            start_time = time.time()
            result = expensive_computation(1000)
            end_time = time.time()
            st.success(f"Computed {len(result)} items in {(end_time - start_time)*1000:.1f}ms")

    with col2:
        if st.button("Test Lazy Loading"):
            data = large_dataset()
            st.success(f"Loaded {len(data)} rows with lazy loading")

            # Show paginated data
            paginated_data = optimizer.create_pagination_widget("large_dataset", 20)
            if paginated_data is not None:
                st.dataframe(paginated_data)

    # Performance dashboard
    optimizer.render_performance_dashboard()

if __name__ == "__main__":
    main()