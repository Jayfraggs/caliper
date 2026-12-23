import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.Locale;

public class ProofBin {
    public static volatile long SINK = 0L;

    private static int bumpCounter(String counterFile) throws IOException {
        if (counterFile == null || counterFile.isEmpty()) {
            return 1;
        }
        Path p = Path.of(counterFile);
        Path parent = p.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.writeString(
            p,
            "1\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND
        );
        List<String> lines = Files.readAllLines(p, StandardCharsets.UTF_8);
        int count = 0;
        for (String ln : lines) {
            if (!ln.trim().isEmpty()) {
                count++;
            }
        }
        return count;
    }

    private static long spinMs(double durationMs) {
        long start = System.nanoTime();
        long targetNs = (long) (Math.max(0.0, durationMs) * 1_000_000.0);
        long acc = 0L;
        while (true) {
            long elapsed = System.nanoTime() - start;
            acc = (acc + (elapsed & 0xffffL)) & 0x7fffffffL;
            if (elapsed >= targetNs) {
                break;
            }
        }
        return acc;
    }

    public static long proof_hot(double durationMs) {
        long start = System.nanoTime();
        long targetNs = (long) (Math.max(0.0, durationMs) * 1_000_000.0);
        long acc = 0L;
        while (true) {
            long elapsed = System.nanoTime() - start;
            acc = (acc + (elapsed & 0xffffL)) & 0x7fffffffL;
            if (elapsed >= targetNs) {
                break;
            }
        }
        return acc;
    }

    public static long proof_cold(double durationMs) {
        long start = System.nanoTime();
        long targetNs = (long) (Math.max(0.0, durationMs) * 1_000_000.0);
        long acc = 0L;
        while (true) {
            long elapsed = System.nanoTime() - start;
            acc = (acc + (elapsed & 0xffffL)) & 0x7fffffffL;
            if (elapsed >= targetNs) {
                break;
            }
        }
        return acc;
    }

    private static String envOr(String key, String fallback) {
        String val = System.getenv(key);
        return (val == null || val.isBlank()) ? fallback : val.trim();
    }

    public static void main(String[] args) throws Exception {
        String mode = envOr("CALIPER_PROOF_MODE", "spin").toLowerCase(Locale.ROOT);
        if (mode.equals("sleep-child")) {
            Thread.sleep(300_000L);
            return;
        }

        double spinVal = Double.parseDouble(envOr("CALIPER_PROOF_SPIN_MS", "100"));
        int allocMb = Integer.parseInt(envOr("CALIPER_PROOF_ALLOC_MB", "64"));
        String counterFile = System.getenv("CALIPER_PROOF_COUNTER_FILE");
        if (counterFile == null) {
            counterFile = "";
        }
        int crashAfter = Integer.parseInt(envOr("CALIPER_PROOF_CRASH_AFTER", "1"));
        String pidsFile = envOr(
            "CALIPER_PROOF_PIDS_FILE",
            counterFile.isEmpty() ? "" : counterFile + ".pids"
        );

        int count = bumpCounter(counterFile);

        switch (mode) {
            case "counter" -> {
                return;
            }
            case "fail" -> {
                System.err.println("caliper-proof: deliberate failure");
                System.exit(1);
            }
            case "crash" -> {
                if (count >= crashAfter) {
                    throw new RuntimeException("caliper-proof: deliberate crash at attempt " + count);
                }
                SINK ^= spinMs(spinVal);
            }
            case "hang" -> {
                String javaBin = Path.of(
                    System.getProperty("java.home"),
                    "bin",
                    System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("win")
                        ? "java.exe"
                        : "java"
                ).toString();
                ProcessBuilder pb = new ProcessBuilder(javaBin, "-cp", ".", "ProofBin");
                pb.environment().put("CALIPER_PROOF_MODE", "sleep-child");
                Process child = pb.start();
                if (!pidsFile.isEmpty()) {
                    Path pf = Path.of(pidsFile);
                    Path parent = pf.getParent();
                    if (parent != null) {
                        Files.createDirectories(parent);
                    }
                    String json = String.format(
                        Locale.ROOT,
                        "{\"parent_pid\":%d,\"grandchild_pid\":%d}%n",
                        ProcessHandle.current().pid(),
                        child.pid()
                    );
                    Files.writeString(pf, json, StandardCharsets.UTF_8);
                }
                Thread.sleep(300_000L);
            }
            case "alloc" -> {
                int size = Math.max(allocMb, 1) * 1024 * 1024;
                byte[] buf = new byte[size];
                for (int i = 0; i < size; i += 4096) {
                    buf[i] = (byte) ((i / 4096) & 0xff);
                }
                SINK ^= (buf[0] + buf[size - 1]);
                Thread.sleep(50L);
            }
            case "hot" -> {
                double total = Math.max(spinVal, 200.0);
                long t0 = System.nanoTime();
                long h = proof_hot(total * 0.8);
                long t1 = System.nanoTime();
                long c = proof_cold(total * 0.2);
                long t2 = System.nanoTime();
                SINK ^= (h ^ c);
                System.out.printf(
                    Locale.ROOT,
                    "{\"hot_ms\":%.3f,\"cold_ms\":%.3f}%n",
                    (t1 - t0) / 1e6,
                    (t2 - t1) / 1e6
                );
            }
            default -> SINK ^= spinMs(spinVal);
        }
    }
}
