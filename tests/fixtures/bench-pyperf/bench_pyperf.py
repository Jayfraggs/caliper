import time
import pyperf

runner = pyperf.Runner()
runner.bench_func("sleep_2ms", time.sleep, 0.002)
