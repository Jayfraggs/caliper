using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Text.Json;

internal static class Program
{
    private static long _sink;

    private static int BumpCounter(string counterFile)
    {
        if (string.IsNullOrWhiteSpace(counterFile))
        {
            return 1;
        }
        var dir = Path.GetDirectoryName(counterFile);
        if (!string.IsNullOrEmpty(dir))
        {
            Directory.CreateDirectory(dir);
        }
        File.AppendAllText(counterFile, "1\n");
        var count = 0;
        foreach (var line in File.ReadLines(counterFile))
        {
            if (!string.IsNullOrWhiteSpace(line))
            {
                count++;
            }
        }
        return count;
    }

    private static long SpinMs(double durationMs)
    {
        var sw = Stopwatch.StartNew();
        var targetTicks = (long)(Math.Max(0.0, durationMs) * Stopwatch.Frequency / 1000.0);
        long acc = 0;
        while (true)
        {
            var elapsed = sw.ElapsedTicks;
            acc = (acc + (elapsed & 0xffffL)) & 0x7fffffffL;
            if (elapsed >= targetTicks)
            {
                break;
            }
        }
        return acc;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static long ProofHot(double durationMs)
    {
        var sw = Stopwatch.StartNew();
        var targetTicks = (long)(Math.Max(0.0, durationMs) * Stopwatch.Frequency / 1000.0);
        long acc = 0;
        while (true)
        {
            var elapsed = sw.ElapsedTicks;
            acc = (acc + (elapsed & 0xffffL)) & 0x7fffffffL;
            if (elapsed >= targetTicks)
            {
                break;
            }
        }
        return acc;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static long ProofCold(double durationMs)
    {
        var sw = Stopwatch.StartNew();
        var targetTicks = (long)(Math.Max(0.0, durationMs) * Stopwatch.Frequency / 1000.0);
        long acc = 0;
        while (true)
        {
            var elapsed = sw.ElapsedTicks;
            acc = (acc + (elapsed & 0xffffL)) & 0x7fffffffL;
            if (elapsed >= targetTicks)
            {
                break;
            }
        }
        return acc;
    }

    private static string EnvOr(string key, string fallback)
    {
        var val = Environment.GetEnvironmentVariable(key);
        return string.IsNullOrWhiteSpace(val) ? fallback : val.Trim();
    }

    private static int Main()
    {
        var mode = EnvOr("CALIPER_PROOF_MODE", "spin").ToLowerInvariant();
        if (mode == "sleep-child")
        {
            Thread.Sleep(300_000);
            return 0;
        }

        var spinVal = double.Parse(EnvOr("CALIPER_PROOF_SPIN_MS", "100"), CultureInfo.InvariantCulture);
        var allocMb = int.Parse(EnvOr("CALIPER_PROOF_ALLOC_MB", "64"), CultureInfo.InvariantCulture);
        var counterFile = Environment.GetEnvironmentVariable("CALIPER_PROOF_COUNTER_FILE") ?? "";
        var crashAfter = int.Parse(EnvOr("CALIPER_PROOF_CRASH_AFTER", "1"), CultureInfo.InvariantCulture);
        var pidsFile = EnvOr(
            "CALIPER_PROOF_PIDS_FILE",
            string.IsNullOrEmpty(counterFile) ? "" : counterFile + ".pids"
        );

        var count = BumpCounter(counterFile);

        switch (mode)
        {
            case "counter":
                return 0;
            case "fail":
                Console.Error.WriteLine("caliper-proof: deliberate failure");
                return 1;
            case "crash":
                if (count >= crashAfter)
                {
                    throw new InvalidOperationException($"caliper-proof: deliberate crash at attempt {count}");
                }
                Interlocked.Exchange(ref _sink, _sink ^ SpinMs(spinVal));
                return 0;
            case "hang":
                var asmPath = typeof(Program).Assembly.Location;
                var psi = new ProcessStartInfo("dotnet", $"\"{asmPath}\"")
                {
                    UseShellExecute = false,
                };
                psi.Environment["CALIPER_PROOF_MODE"] = "sleep-child";
                var child = Process.Start(psi) ?? throw new InvalidOperationException("Failed to spawn grandchild");
                if (!string.IsNullOrEmpty(pidsFile))
                {
                    var dir = Path.GetDirectoryName(pidsFile);
                    if (!string.IsNullOrEmpty(dir))
                    {
                        Directory.CreateDirectory(dir);
                    }
                    var json = JsonSerializer.Serialize(new
                    {
                        parent_pid = Environment.ProcessId,
                        grandchild_pid = child.Id,
                    });
                    File.WriteAllText(pidsFile, json + "\n");
                }
                Thread.Sleep(300_000);
                return 0;
            case "alloc":
                var size = Math.Max(allocMb, 1) * 1024 * 1024;
                var buf = new byte[size];
                for (var i = 0; i < size; i += 4096)
                {
                    buf[i] = (byte)((i / 4096) & 0xff);
                }
                Interlocked.Exchange(ref _sink, _sink ^ (buf[0] + buf[size - 1]));
                GC.KeepAlive(buf);
                Thread.Sleep(50);
                return 0;
            case "hot":
                var total = Math.Max(spinVal, 200.0);
                var sw = Stopwatch.StartNew();
                var h = ProofHot(total * 0.8);
                var hotMs = sw.Elapsed.TotalMilliseconds;
                sw.Restart();
                var c = ProofCold(total * 0.2);
                var coldMs = sw.Elapsed.TotalMilliseconds;
                Interlocked.Exchange(ref _sink, _sink ^ (h ^ c));
                Console.WriteLine(JsonSerializer.Serialize(new { hot_ms = hotMs, cold_ms = coldMs }));
                return 0;
            default:
                Interlocked.Exchange(ref _sink, _sink ^ SpinMs(spinVal));
                return 0;
        }
    }
}
