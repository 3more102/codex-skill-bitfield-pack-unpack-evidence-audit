#!/usr/bin/env python3
"""Offline bitfield evidence auditor, Python standard library only."""
import argparse
import json
import os
import re
import sys
import stat
from pathlib import Path

MAX_BYTES = 65536
MAX_WIDTH = 256
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}\Z")

class Invalid(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise Invalid(message)

def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'duplicate JSON key')
        result[key] = value
    return result

def parse_int(value):
    require(len(value.lstrip('-')) <= 80, 'integer too long')
    return int(value)

def noninteger(value):
    raise Invalid('only JSON integers are allowed')

def keys(value, required, optional=()):
    require(type(value) is dict, 'expected object')
    require(set(required) <= value.keys() <= set(required) | set(optional),
            'missing or unknown object keys')

def integer(value, low, high, label):
    require(type(value) is int and low <= value <= high, label)
    return value

def range_for(width, signed):
    return (-(1 << (width - 1)), (1 << (width - 1)) - 1) if signed else (0, (1 << width) - 1)

def audit(root):
    keys(root, ('word_width', 'fields'), ('evidence',))
    word_width = integer(root['word_width'], 1, MAX_WIDTH, 'invalid word_width')
    fields = root['fields']
    require(type(fields) is list and 1 <= len(fields) <= word_width, 'invalid fields array')
    expected = {}
    ranges = {}
    occupied = packed = 0
    for field in fields:
        keys(field, ('name', 'lsb', 'width', 'signed', 'value'))
        name = field['name']
        require(type(name) is str and NAME.fullmatch(name) is not None, 'invalid field name')
        require(name not in expected, 'duplicate field name')
        lsb = integer(field['lsb'], 0, word_width - 1, 'invalid lsb')
        width = integer(field['width'], 1, word_width - lsb, 'invalid field width')
        signed = field['signed']
        require(type(signed) is bool, 'signed must be boolean')
        low, high = range_for(width, signed)
        value = integer(field['value'], low, high, 'field value out of range')
        mask = ((1 << width) - 1) << lsb
        require(not occupied & mask, 'overlapping slices')
        occupied |= mask
        packed |= (value & ((1 << width) - 1)) << lsb
        expected[name] = value
        ranges[name] = (low, high)
    evidence = root.get('evidence', {})
    keys(evidence, (), ('packed_word', 'decoded_values'))
    decoded = evidence.get('decoded_values', {})
    keys(decoded, (), expected)
    for name, value in decoded.items():
        integer(value, *ranges[name], 'decoded value out of declared range')
    if 'packed_word' in evidence:
        observed = integer(evidence['packed_word'], 0, (1 << word_width) - 1, 'packed word outside declared width')
        require(not (observed & ~occupied), 'nonzero undeclared bits')
    failures, missing = [], []
    if 'packed_word' not in evidence:
        missing.append({'kind': 'missing_packed_word'})
    elif observed != packed:
        failures.append({'kind': 'packed_word_mismatch', 'expected': packed, 'observed': observed})
    for name in sorted(expected):
        if name not in decoded:
            missing.append({'kind': 'missing_decoded_value', 'field': name})
        elif decoded[name] != expected[name]:
            failures.append({'kind': 'decoded_value_mismatch', 'field': name,
                             'expected': expected[name], 'observed': decoded[name]})
    status = 'FAIL' if failures else 'REVIEW' if missing else 'PASS'
    return {'status': status, 'expected_packed_word': packed,
            'expected_decoded_values': expected, 'issues': failures + missing}

def read_input(path):
    # Reject pipes/devices/symlinks prior to opening, then check the opened
    # descriptor. O_NONBLOCK/NOFOLLOW also guard the check/open race on POSIX.
    require(stat.S_ISREG(path.lstat().st_mode), 'input must be a regular file')
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as handle:
        require(stat.S_ISREG(os.fstat(handle.fileno()).st_mode), 'input must be a regular file')
        raw = handle.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, 'input exceeds byte limit')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_int=parse_int,
                      parse_float=noninteger, parse_constant=noninteger)

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    args = parser.parse_args(argv)
    try:
        result = audit(read_input(args.input))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        # Keep diagnostics bounded and do not echo user-controlled input.
        message = str(exc) if isinstance(exc, Invalid) else 'cannot read or parse strict JSON'
        result = {'status': 'INVALID', 'expected_packed_word': None,
                  'expected_decoded_values': None, 'issues': [{'kind': 'invalid_input', 'message': message}]}
    print(json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False))
    return {'PASS': 0, 'FAIL': 1, 'REVIEW': 2, 'INVALID': 3}[result['status']]

if __name__ == '__main__':
    sys.exit(main())
