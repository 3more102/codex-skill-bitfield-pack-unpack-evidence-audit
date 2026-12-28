---
name: bitfield-pack-unpack-evidence-audit
description: Audit concrete numeric register or packed-payload evidence against explicitly declared, disjoint signed/unsigned bit slices. Use for checking pack/unpack examples, trace values, register-map unit tests, and RTL/software serialization evidence; not for inferring an undocumented layout, proving HDL, or auditing byte order.
---

# Bitfield pack/unpack evidence audit

1. Obtain the actual bit layout and the intended **mathematical** values. LSB offsets are numbered from bit 0; signed fields use two's complement. Do not infer width or signedness from observed numbers.
2. Obtain independently recorded packed word and decoded values. Do not create the observations by running the same calculation being audited. If absent, omit them; the tool reports REVIEW.
3. Translate the declarations and observations into the strict JSON schema in [references/schema.md](references/schema.md). Undeclared bits are required to be zero; if your protocol defines reserved nonzero bits, this checker is not suitable without declaring them.
4. Run `python3 <skill-directory>/scripts/audit.py input.json`. Inspect the JSON status and issues as well as the exit code. INVALID indicates bad declarations/evidence syntax or unsupported nonzero undeclared bits; FAIL means contradictory provided evidence; REVIEW means incomplete evidence; only PASS indicates all supplied observations match the declared mathematical example.
5. Explain the discrepancies against the source of the observations. Do not claim that a passing numeric sample proves a serializer, RTL, byte order, or physical hardware. Keep input evidence read-only and use separate files for any remediation.

