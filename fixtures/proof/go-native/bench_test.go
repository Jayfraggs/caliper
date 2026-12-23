package proofnative

import (
	"testing"
	"time"
)

var benchSink int64

func spinMS(ms float64) int64 {
	start := time.Now()
	target := time.Duration(ms * float64(time.Millisecond))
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

func BenchmarkProofSpin(b *testing.B) {
	for i := 0; i < b.N; i++ {
		benchSink ^= spinMS(1.0)
	}
}
