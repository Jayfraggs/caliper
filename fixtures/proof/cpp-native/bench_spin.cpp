#include <benchmark/benchmark.h>
#include <chrono>
#include <cstdint>

static void BM_ProofSpin(benchmark::State& state) {
    for (auto _ : state) {
        auto start = std::chrono::steady_clock::now();
        uint64_t acc = 0;
        while (std::chrono::steady_clock::now() - start < std::chrono::milliseconds(1)) {
            acc = (acc + 1) & 0xffffULL;
        }
        benchmark::DoNotOptimize(acc);
    }
}

BENCHMARK(BM_ProofSpin);
BENCHMARK_MAIN();
