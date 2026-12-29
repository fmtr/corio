---
weight: 460
---

# rand
`from corio import rand`

`rand.prob(p)` returns a boolean draw with probability `p`. At the endpoints, `rand.prob(0)` is always false and `rand.prob(1)` is always true.

Use `rand.rand_log10(lower, upper)` to sample within a nonnegative range on a logarithmic scale. Fractional ranges such as `0.0` to `0.01` are supported. Negative bounds raise `ValueError`, even when both bounds are equal.

