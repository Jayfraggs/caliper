pub fn spin_ms(duration_ms: f64) -> u64 {
    let start = std::time::Instant::now();
    let target = std::time::Duration::from_secs_f64(duration_ms.max(0.0) / 1000.0);
    let mut acc: u64 = 0;
    loop {
        let elapsed = start.elapsed();
        acc = acc.wrapping_add((elapsed.as_nanos() & 0xffff) as u64);
        if elapsed >= target {
            break;
        }
    }
    std::hint::black_box(acc)
}
