use std::env;
use std::fs::{self, OpenOptions};
use std::hint::black_box;
use std::io::{BufRead, BufReader, Write};
use std::path::Path;
use std::process::Command;
use std::thread;
use std::time::{Duration, Instant};

fn bump_counter(counter_file: &str) -> usize {
    if counter_file.is_empty() {
        return 1;
    }
    let p = Path::new(counter_file);
    if let Some(parent) = p.parent() {
        let _ = fs::create_dir_all(parent);
    }
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(p) {
        let _ = writeln!(f, "1");
    }
    if let Ok(rf) = fs::File::open(p) {
        return BufReader::new(rf)
            .lines()
            .map_while(Result::ok)
            .filter(|l| !l.trim().is_empty())
            .count();
    }
    1
}

fn spin_ms(duration_ms: f64) -> u64 {
    let start = Instant::now();
    let target = Duration::from_secs_f64((duration_ms.max(0.0)) / 1000.0);
    let mut acc: u64 = 0;
    loop {
        let elapsed = start.elapsed();
        acc = acc.wrapping_add((elapsed.as_nanos() & 0xffff) as u64);
        if elapsed >= target {
            break;
        }
    }
    black_box(acc)
}

#[inline(never)]
fn proof_hot(duration_ms: f64) -> u64 {
    let start = Instant::now();
    let target = Duration::from_secs_f64(duration_ms.max(0.0) / 1000.0);
    let mut acc: u64 = 0;
    loop {
        let elapsed = start.elapsed();
        acc = acc.wrapping_add((elapsed.as_nanos() & 0xffff) as u64);
        if elapsed >= target {
            break;
        }
    }
    black_box(acc)
}

#[inline(never)]
fn proof_cold(duration_ms: f64) -> u64 {
    let start = Instant::now();
    let target = Duration::from_secs_f64(duration_ms.max(0.0) / 1000.0);
    let mut acc: u64 = 0;
    loop {
        let elapsed = start.elapsed();
        acc = acc.wrapping_add((elapsed.as_nanos() & 0xffff) as u64);
        if elapsed >= target {
            break;
        }
    }
    black_box(acc)
}

fn main() {
    let mode = env::var("CALIPER_PROOF_MODE")
        .unwrap_or_else(|_| "spin".to_string())
        .trim()
        .to_ascii_lowercase();
    if mode == "sleep-child" {
        thread::sleep(Duration::from_secs(300));
        return;
    }

    let spin_val: f64 = env::var("CALIPER_PROOF_SPIN_MS")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(100.0);
    let alloc_mb: usize = env::var("CALIPER_PROOF_ALLOC_MB")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(64);
    let counter_file = env::var("CALIPER_PROOF_COUNTER_FILE").unwrap_or_default();
    let crash_after: usize = env::var("CALIPER_PROOF_CRASH_AFTER")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(1);
    let pids_file = env::var("CALIPER_PROOF_PIDS_FILE").unwrap_or_else(|_| {
        if counter_file.is_empty() {
            String::new()
        } else {
            format!("{counter_file}.pids")
        }
    });

    let count = bump_counter(&counter_file);

    match mode.as_str() {
        "counter" => {}
        "fail" => {
            eprintln!("caliper-proof: deliberate failure");
            std::process::exit(1);
        }
        "crash" => {
            if count >= crash_after {
                panic!("caliper-proof: deliberate crash at attempt {count}");
            }
            let _ = black_box(spin_ms(spin_val));
        }
        "hang" => {
            let exe = env::current_exe().expect("current_exe");
            let child = Command::new(exe)
                .env("CALIPER_PROOF_MODE", "sleep-child")
                .spawn()
                .expect("spawn grandchild");
            if !pids_file.is_empty() {
                let p = Path::new(&pids_file);
                if let Some(parent) = p.parent() {
                    let _ = fs::create_dir_all(parent);
                }
                let payload = format!(
                    "{{\"parent_pid\":{},\"grandchild_pid\":{}}}\n",
                    std::process::id(),
                    child.id()
                );
                let _ = fs::write(p, payload);
            }
            thread::sleep(Duration::from_secs(300));
        }
        "alloc" => {
            let size = alloc_mb.max(1) * 1024 * 1024;
            let mut buf = vec![0u8; size];
            let mut i = 0;
            while i < size {
                buf[i] = ((i / 4096) & 0xff) as u8;
                i += 4096;
            }
            black_box(buf[0].wrapping_add(buf[size - 1]));
            thread::sleep(Duration::from_millis(50));
        }
        "hot" => {
            let total = spin_val.max(200.0);
            let t0 = Instant::now();
            let h = proof_hot(total * 0.8);
            let t1 = Instant::now();
            let c = proof_cold(total * 0.2);
            let t2 = Instant::now();
            black_box(h ^ c);
            println!(
                "{{\"hot_ms\":{:.3},\"cold_ms\":{:.3}}}",
                t1.duration_since(t0).as_secs_f64() * 1000.0,
                t2.duration_since(t1).as_secs_f64() * 1000.0
            );
        }
        _ => {
            let _ = black_box(spin_ms(spin_val));
        }
    }
}
