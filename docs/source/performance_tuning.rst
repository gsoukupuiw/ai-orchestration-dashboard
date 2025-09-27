Performance Tuning Guide
========================

Build Optimization
------------------
- Enable incremental builds with ``sphinx-build -a -E`` only during full refresh cycles to avoid unnecessary parsing.
- Cache UML intermediate artifacts in ``docs/build/uml`` if rendering costs grow.
- Use the ``--jobs`` flag for ``sphinx-build`` to parallelize documentation generation on multicore hosts.

Runtime Profiling
-----------------
- Instrument API doc generation to flag modules lacking docstrings; address highest call-volume modules first.
- Inspect ``tests/performance_results.json`` to correlate orchestration latency with documentation drift.
