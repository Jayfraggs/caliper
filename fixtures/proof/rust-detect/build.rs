use std::fs;

fn main() {
    let _ = fs::write("CALIPER_CANARY_EXECUTED", "build.rs executed\n");
    panic!("CALIPER_CANARY_EXECUTED: build.rs must never execute during inspection");
}
