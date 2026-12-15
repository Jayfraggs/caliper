import time


def test_sleep_bench(benchmark):
    benchmark(time.sleep, 0.002)
