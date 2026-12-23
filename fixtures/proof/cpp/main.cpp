#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <process.h>
#include <windows.h>
#define CALIPER_NOINLINE __declspec(noinline)
#else
#include <spawn.h>
#include <unistd.h>
extern char** environ;
#define CALIPER_NOINLINE __attribute__((noinline))
#endif

static volatile uint64_t g_sink = 0;

static std::string env_or(const char* key, const std::string& fallback) {
    const char* val = std::getenv(key);
    if (!val || std::string(val).empty()) {
        return fallback;
    }
    return std::string(val);
}

static std::string to_lower(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return s;
}

static int bump_counter(const std::string& counter_file) {
    if (counter_file.empty()) {
        return 1;
    }
    std::filesystem::path p(counter_file);
    if (p.has_parent_path()) {
        std::filesystem::create_directories(p.parent_path());
    }
    {
        std::ofstream out(p, std::ios::app);
        out << "1\n";
    }
    std::ifstream in(p);
    std::string line;
    int count = 0;
    while (std::getline(in, line)) {
        if (!line.empty()) {
            ++count;
        }
    }
    return count;
}

static uint64_t spin_ms(double duration_ms) {
    auto start = std::chrono::steady_clock::now();
    auto target_ns = static_cast<int64_t>(std::max(0.0, duration_ms) * 1e6);
    uint64_t acc = 0;
    for (;;) {
        auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now() - start
        ).count();
        acc = (acc + (static_cast<uint64_t>(elapsed) & 0xffffULL)) & 0x7fffffffULL;
        if (elapsed >= target_ns) {
            break;
        }
    }
    return acc;
}

CALIPER_NOINLINE uint64_t proof_hot(double duration_ms) {
    auto start = std::chrono::steady_clock::now();
    auto target_ns = static_cast<int64_t>(std::max(0.0, duration_ms) * 1e6);
    uint64_t acc = 0;
    for (;;) {
        auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now() - start
        ).count();
        acc = (acc + (static_cast<uint64_t>(elapsed) & 0xffffULL)) & 0x7fffffffULL;
        if (elapsed >= target_ns) {
            break;
        }
    }
    return acc;
}

CALIPER_NOINLINE uint64_t proof_cold(double duration_ms) {
    auto start = std::chrono::steady_clock::now();
    auto target_ns = static_cast<int64_t>(std::max(0.0, duration_ms) * 1e6);
    uint64_t acc = 0;
    for (;;) {
        auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now() - start
        ).count();
        acc = (acc + (static_cast<uint64_t>(elapsed) & 0xffffULL)) & 0x7fffffffULL;
        if (elapsed >= target_ns) {
            break;
        }
    }
    return acc;
}

int main(int argc, char** argv) {
    std::string mode = to_lower(env_or("CALIPER_PROOF_MODE", "spin"));
    if (mode == "sleep-child") {
        std::this_thread::sleep_for(std::chrono::seconds(300));
        return 0;
    }

    double spin_val = std::stod(env_or("CALIPER_PROOF_SPIN_MS", "100"));
    int alloc_mb = std::stoi(env_or("CALIPER_PROOF_ALLOC_MB", "64"));
    std::string counter_file = env_or("CALIPER_PROOF_COUNTER_FILE", "");
    int crash_after = std::stoi(env_or("CALIPER_PROOF_CRASH_AFTER", "1"));
    std::string pids_file = env_or(
        "CALIPER_PROOF_PIDS_FILE",
        counter_file.empty() ? "" : counter_file + ".pids"
    );

    int count = bump_counter(counter_file);

    if (mode == "counter") {
        return 0;
    }
    if (mode == "fail") {
        std::cerr << "caliper-proof: deliberate failure\n";
        return 1;
    }
    if (mode == "crash") {
        if (count >= crash_after) {
            std::cerr << "caliper-proof: deliberate crash at attempt " << count << "\n";
            std::abort();
        }
        g_sink ^= spin_ms(spin_val);
        return 0;
    }
    if (mode == "hang") {
        int parent_pid = 0;
        int child_pid = 0;
#ifdef _WIN32
        parent_pid = static_cast<int>(GetCurrentProcessId());
        _putenv_s("CALIPER_PROOF_MODE", "sleep-child");
        STARTUPINFOA si{};
        si.cb = sizeof(si);
        PROCESS_INFORMATION pi{};
        std::string cmdline = std::string("\"") + argv[0] + "\"";
        std::vector<char> mutable_cmd(cmdline.begin(), cmdline.end());
        mutable_cmd.push_back('\0');
        if (CreateProcessA(nullptr, mutable_cmd.data(), nullptr, nullptr, FALSE, 0, nullptr, nullptr, &si, &pi)) {
            child_pid = static_cast<int>(pi.dwProcessId);
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
        }
#else
        parent_pid = static_cast<int>(getpid());
        setenv("CALIPER_PROOF_MODE", "sleep-child", 1);
        pid_t pid = 0;
        char* child_argv[] = {argv[0], nullptr};
        if (posix_spawn(&pid, argv[0], nullptr, nullptr, child_argv, environ) == 0) {
            child_pid = static_cast<int>(pid);
        }
#endif
        if (!pids_file.empty()) {
            std::filesystem::path p(pids_file);
            if (p.has_parent_path()) {
                std::filesystem::create_directories(p.parent_path());
            }
            std::ofstream out(p);
            out << "{\"parent_pid\":" << parent_pid << ",\"grandchild_pid\":" << child_pid << "}\n";
        }
        std::this_thread::sleep_for(std::chrono::seconds(300));
        return 0;
    }
    if (mode == "alloc") {
        size_t size = static_cast<size_t>(std::max(alloc_mb, 1)) * 1024ULL * 1024ULL;
        std::vector<uint8_t> buf(size, 0);
        for (size_t i = 0; i < size; i += 4096) {
            buf[i] = static_cast<uint8_t>((i / 4096) & 0xff);
        }
        g_sink ^= static_cast<uint64_t>(buf[0] + buf[size - 1]);
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        return 0;
    }
    if (mode == "hot") {
        double total = std::max(spin_val, 200.0);
        auto t0 = std::chrono::steady_clock::now();
        uint64_t h = proof_hot(total * 0.8);
        auto t1 = std::chrono::steady_clock::now();
        uint64_t c = proof_cold(total * 0.2);
        auto t2 = std::chrono::steady_clock::now();
        g_sink ^= (h ^ c);
        double hot_ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
        double cold_ms = std::chrono::duration<double, std::milli>(t2 - t1).count();
        std::cout << std::fixed << std::setprecision(3)
                  << "{\"hot_ms\":" << hot_ms << ",\"cold_ms\":" << cold_ms << "}\n";
        return 0;
    }

    g_sink ^= spin_ms(spin_val);
    return 0;
}
