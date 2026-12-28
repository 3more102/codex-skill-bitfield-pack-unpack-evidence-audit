# Bitfield pack/unpack evidence audit — Codex skill

An offline standard-library checker for concrete integer evidence in explicitly declared bit layouts. Install by copying `.agents/skills/bitfield-pack-unpack-evidence-audit` into the desired repository's `.agents/skills/` directory.

Run:

```sh
python3 .agents/skills/bitfield-pack-unpack-evidence-audit/scripts/audit.py examples/pass.json
python3 -m unittest discover -s tests -v
```

PASS checks a specific numeric example only; REVIEW indicates missing evidence; FAIL identifies mismatches; INVALID identifies structurally invalid input. No network, external dependency, file overwrite, simulator, byte-order inference, or live Codex runtime invocation is involved. See the skill's schema reference for precise semantics.
