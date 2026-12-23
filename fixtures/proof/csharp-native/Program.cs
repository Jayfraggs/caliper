using System.Diagnostics;
using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;

public class ProofBench
{
    [Benchmark]
    public long ProofSpin()
    {
        var sw = Stopwatch.StartNew();
        var target = Stopwatch.Frequency / 1000L;
        long acc = 0;
        while (sw.ElapsedTicks < target)
        {
            acc = (acc + 1) & 0xffffL;
        }
        return acc;
    }
}

public static class Program
{
    public static void Main(string[] args) => BenchmarkRunner.Run<ProofBench>(args: args);
}
