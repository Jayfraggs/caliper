use criterion::{black_box, criterion_group, criterion_main, Criterion};
use proof_rust_native::spin_ms;

fn bench_proof_spin(c: &mut Criterion) {
    c.bench_function("proof_spin", |b| b.iter(|| spin_ms(black_box(1.0))));
}

criterion_group!(benches, bench_proof_spin);
criterion_main!(benches);
