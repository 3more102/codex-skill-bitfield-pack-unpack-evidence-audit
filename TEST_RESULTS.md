# Verification scope

Executed with CPython 3 on Linux, using only the standard library. The 8 unittest methods passed. Positive oracle coverage: 3,872 exhaustive small single-slice examples, 64 signed/unsigned pair examples, 1,500 seeded disjoint layouts (seed 4100), and 44 full-width/boundary examples, totaling 5,480 concrete pack/decode comparisons. The independent expected packed word uses binary-string slice placement rather than the implementation's mask/OR approach. Additional tests cover status precedence, malformed declarations, reserved nonzero bits, strict JSON parsing, special paths (including nonblocking FIFO rejection on Linux), and CLI input preservation/no generated files.

This is evidence for the offline checker tested; no hardware, RTL solver, live Codex agent invocation, or platform-wide compatibility claim is made.
