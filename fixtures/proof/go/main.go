package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

var sink int64

func bumpCounter(counterFile string) int {
	if counterFile == "" {
		return 1
	}
	_ = os.MkdirAll(filepath.Dir(counterFile), 0o755)
	f, err := os.OpenFile(counterFile, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return 1
	}
	_, _ = f.WriteString("1\n")
	_ = f.Close()

	rf, err := os.Open(counterFile)
	if err != nil {
		return 1
	}
	defer rf.Close()
	n := 0
	sc := bufio.NewScanner(rf)
	for sc.Scan() {
		if strings.TrimSpace(sc.Text()) != "" {
			n++
		}
	}
	return n
}

func spinMS(durationMS float64) int64 {
	start := time.Now()
	target := time.Duration(durationMS * float64(time.Millisecond))
	var acc int64
	for {
		elapsed := time.Since(start)
		acc = (acc + (elapsed.Nanoseconds() & 0xffff)) & 0x7fffffff
		if elapsed >= target {
			break
		}
	}
	return acc
}

//go:noinline
func proof_hot(durationMS float64) int64 {
	start := time.Now()
	target := time.Duration(durationMS * float64(time.Millisecond))
	var acc int64
	for {
		elapsed := time.Since(start)
		acc = (acc + (elapsed.Nanoseconds() & 0xffff)) & 0x7fffffff
		if elapsed >= target {
			break
		}
	}
	return acc
}

//go:noinline
func proof_cold(durationMS float64) int64 {
	start := time.Now()
	target := time.Duration(durationMS * float64(time.Millisecond))
	var acc int64
	for {
		elapsed := time.Since(start)
		acc = (acc + (elapsed.Nanoseconds() & 0xffff)) & 0x7fffffff
		if elapsed >= target {
			break
		}
	}
	return acc
}

func envFloat(key string, fallback float64) float64 {
	v := strings.TrimSpace(os.Getenv(key))
	if v == "" {
		return fallback
	}
	f, err := strconv.ParseFloat(v, 64)
	if err != nil {
		return fallback
	}
	return f
}

func envInt(key string, fallback int) int {
	v := strings.TrimSpace(os.Getenv(key))
	if v == "" {
		return fallback
	}
	i, err := strconv.Atoi(v)
	if err != nil {
		return fallback
	}
	return i
}

func main() {
	mode := strings.ToLower(strings.TrimSpace(os.Getenv("CALIPER_PROOF_MODE")))
	if mode == "" {
		mode = "spin"
	}
	if mode == "sleep-child" {
		time.Sleep(300 * time.Second)
		return
	}

	spinVal := envFloat("CALIPER_PROOF_SPIN_MS", 100)
	allocMB := envInt("CALIPER_PROOF_ALLOC_MB", 64)
	counterFile := os.Getenv("CALIPER_PROOF_COUNTER_FILE")
	crashAfter := envInt("CALIPER_PROOF_CRASH_AFTER", 1)
	pidsFile := os.Getenv("CALIPER_PROOF_PIDS_FILE")
	if pidsFile == "" && counterFile != "" {
		pidsFile = counterFile + ".pids"
	}

	count := bumpCounter(counterFile)

	switch mode {
	case "counter":
		return
	case "fail":
		fmt.Fprintln(os.Stderr, "caliper-proof: deliberate failure")
		os.Exit(1)
	case "crash":
		if count >= crashAfter {
			panic(fmt.Sprintf("caliper-proof: deliberate crash at attempt %d", count))
		}
		sink ^= spinMS(spinVal)
	case "hang":
		exe, err := os.Executable()
		if err != nil {
			exe = os.Args[0]
		}
		cmd := exec.Command(exe)
		cmd.Env = append(os.Environ(), "CALIPER_PROOF_MODE=sleep-child")
		if err := cmd.Start(); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		if pidsFile != "" {
			_ = os.MkdirAll(filepath.Dir(pidsFile), 0o755)
			payload, _ := json.Marshal(map[string]int{
				"parent_pid":     os.Getpid(),
				"grandchild_pid": cmd.Process.Pid,
			})
			_ = os.WriteFile(pidsFile, append(payload, '\n'), 0o644)
		}
		time.Sleep(300 * time.Second)
	case "alloc":
		if allocMB < 1 {
			allocMB = 1
		}
		size := allocMB * 1024 * 1024
		buf := make([]byte, size)
		for i := 0; i < size; i += 4096 {
			buf[i] = byte((i / 4096) & 0xff)
		}
		sink ^= int64(buf[0]) + int64(buf[size-1])
		time.Sleep(50 * time.Millisecond)
	case "hot":
		total := spinVal
		if total < 200 {
			total = 200
		}
		t0 := time.Now()
		h := proof_hot(total * 0.8)
		t1 := time.Now()
		c := proof_cold(total * 0.2)
		t2 := time.Now()
		sink ^= h ^ c
		out, _ := json.Marshal(map[string]float64{
			"hot_ms":  float64(t1.Sub(t0).Nanoseconds()) / 1e6,
			"cold_ms": float64(t2.Sub(t1).Nanoseconds()) / 1e6,
		})
		fmt.Println(string(out))
	default:
		sink ^= spinMS(spinVal)
	}
	if sink == -1 {
		fmt.Println(sink)
	}
}
