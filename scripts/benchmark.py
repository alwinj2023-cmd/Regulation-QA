"""
Performance benchmark for CHRIST University Regulation Q&A RAG pipeline.
Run locally with:
    python scripts/benchmark.py
"""
import os
import sys
import time
import tracemalloc

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.retriever import FAISSRetriever
from src.conflict_detector import ConflictDetector


def get_rss_mb():
    try:
        import psutil
        return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    except ImportError:
        return None


def main():
    tracemalloc.start()
    rss_start = get_rss_mb()

    t0 = time.perf_counter()
    retriever = FAISSRetriever()
    init_time = time.perf_counter() - t0

    query = "What is the minimum attendance required for ESE exams?"

    t1 = time.perf_counter()
    first_results = retriever.search(query, top_k=4)
    first_query_time = time.perf_counter() - t1

    t2 = time.perf_counter()
    second_results = retriever.search("How are backlogs and promotion handled?", top_k=4)
    second_query_time = time.perf_counter() - t2

    detector = ConflictDetector()
    t3 = time.perf_counter()
    _ = detector.check_for_conflicts(first_results, target_batch="2027")
    conflict_time = time.perf_counter() - t3

    current_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss_end = get_rss_mb()

    print("=== Regulation Q&A Benchmark ===")
    print(f"Index loaded:           {retriever.index is not None}")
    print(f"Indexed chunks:         {len(retriever.metadata)}")
    print(f"Retriever startup time: {init_time:.4f}s")
    print(f"First-query latency:    {first_query_time:.4f}s (hits: {len(first_results)})")
    print(f"Subsequent-query lat.:  {second_query_time:.4f}s (hits: {len(second_results)})")
    print(f"Conflict check time:    {conflict_time:.6f}s")
    print(f"Python traced current:  {current_mem / (1024 * 1024):.2f} MB")
    print(f"Python traced peak:     {peak_mem / (1024 * 1024):.2f} MB")
    if rss_start is not None and rss_end is not None:
        print(f"Process RSS:            {rss_start:.2f} MB -> {rss_end:.2f} MB")
    else:
        print("Process RSS:            (install psutil for RSS measurement)")


if __name__ == "__main__":
    main()
