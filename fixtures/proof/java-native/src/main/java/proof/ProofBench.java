package proof;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.infra.Blackhole;

public class ProofBench {
    @Benchmark
    @BenchmarkMode(Mode.AverageTime)
    @OutputTimeUnit(TimeUnit.MICROSECONDS)
    public void proofSpin(Blackhole bh) {
        long deadline = System.nanoTime() + 1_000_000L;
        long acc = 0L;
        while (System.nanoTime() < deadline) {
            acc = (acc + 1L) & 0xffffL;
        }
        bh.consume(acc);
    }
}
