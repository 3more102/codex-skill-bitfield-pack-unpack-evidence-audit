# Input and output contract

Provide a local regular file (not a symlink, directory, FIFO, or device); use a trusted directory. One UTF-8 JSON document, at most 65,536 bytes, with no duplicate keys, floats, NaN, or Infinity. No additional keys are allowed. JSON booleans are distinct from integers. A field name is a unique ASCII identifier of 1–64 characters. Integer literals are decimal; convert captured hex values beforehand. The maximum word width is 256 bits; at least one field is required. Each slice must fit within that word and be disjoint. Signed values use the exact inclusive range −2^(width−1) through 2^(width−1)−1; unsigned values use 0 through 2^width−1. Evidence values outside their declared ranges are INVALID. No signed packing convention other than two's complement is supported.

```json
{
  "word_width": 8,
  "fields": [
    {"name": "count", "lsb": 0, "width": 3, "signed": false, "value": 5},
    {"name": "offset", "lsb": 4, "width": 4, "signed": true, "value": -3}
  ],
  "evidence": {"packed_word": 213, "decoded_values": {"count": 5, "offset": -3}}
}
```

The expected packed word is 213 (0xd5): offset −3 is the four-bit pattern 1101, count 5 is 101 and the undeclared bit 3 is zero. Nonzero undeclared bits in a supplied word are INVALID, even if other fields match. A partially supplied evidence object is allowed; omit unknown observed values rather than using null. Decoded values are mathematical integers, not raw bit patterns. Unknown field names in decoded evidence are INVALID.

Stdout is one deterministic JSON line, with keys `status`, `expected_packed_word`, `expected_decoded_values`, and `issues`. INVALID sets the expected outputs to null. Issues use stable kinds: invalid_input, packed_word_mismatch, decoded_value_mismatch, missing_packed_word, missing_decoded_value. Failures take priority over missing observations, after structural validation. The exit code is 0 for PASS, 1 for FAIL, 2 for REVIEW, 3 for INVALID. Command-line syntax errors are handled by argparse. No output file is created.
