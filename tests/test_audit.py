import copy
import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / '.agents/skills/bitfield-pack-unpack-evidence-audit/scripts/audit.py'
spec = importlib.util.spec_from_file_location('audit', SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def field(name, lsb, width, signed, value):
    return dict(name=name, lsb=lsb, width=width, signed=signed, value=value)

def independent_word(word_width, fields):
    digits = ['0'] * word_width
    for f in fields:
        # Independent arithmetic and binary-string placement, not mask/OR.
        v = f['value'] if f['value'] >= 0 else 2 ** f['width'] + f['value']
        rendered = format(v, '0%db' % f['width'])
        start = word_width - f['lsb'] - f['width']
        digits[start:start + f['width']] = rendered
    return int(''.join(digits), 2)

def example(word_width, fields):
    return dict(word_width=word_width, fields=fields,
                evidence=dict(packed_word=independent_word(word_width, fields),
                              decoded_values={f['name']: f['value'] for f in fields}))

class AuditTests(unittest.TestCase):
    def assert_pass(self, root):
        result = mod.audit(root)
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(result['expected_packed_word'], root['evidence']['packed_word'])
        self.assertEqual(result['expected_decoded_values'], root['evidence']['decoded_values'])
        self.assertEqual(result['issues'], [])

    def test_exhaustive_small_single_slices(self):
        count = 0
        for word_width in range(1, 9):
            for lsb in range(word_width):
                for width in range(1, word_width - lsb + 1):
                    for signed in (False, True):
                        start = -(2 ** (width - 1)) if signed else 0
                        for value in range(start, start + 2 ** width):
                            self.assert_pass(example(word_width, [field('f', lsb, width, signed, value)]))
                            count += 1
        self.assertEqual(count, 3872)

    def test_exhaustive_pair(self):
        for a,b in itertools.product(range(-4,4), range(8)):
            self.assert_pass(example(8,[field('a',1,3,True,a),field('b',5,3,False,b)]))

    def test_seeded_disjoint_layout(self):
        rng = random.Random(4100)
        for i in range(1500):
            w = rng.randint(1,256)
            cursor = 0
            fs = []
            while cursor < w:
                cursor += rng.randrange(4)
                if cursor >= w:
                    break
                width = rng.randint(1,min(32,w-cursor))
                signed = rng.choice((True,False))
                low = -(2**(width-1)) if signed else 0
                fs.append(field('f%d'%len(fs),cursor,width,signed,rng.randrange(low,low+2**width)))
                cursor += width
            if not fs:
                fs = [field('f',0,1,False,1)]
            rng.shuffle(fs)
            self.assert_pass(example(w,fs))

    def test_full_width_boundaries(self):
        for width in (1,2,63,64,65,127,128,255,256):
            for signed in (True,False):
                low=-(2**(width-1)) if signed else 0
                high=low+2**width-1
                for value in {low,high,0}:
                    self.assert_pass(example(width,[field('big',0,width,signed,value)]))

    def test_status_precedence_and_exact_diagnostics(self):
        root=example(8,[field('b',4,4,True,-3),field('a',0,3,False,5)])
        root['evidence']={'packed_word':212,'decoded_values':{'b':-2}}
        result=mod.audit(root)
        self.assertEqual(result['status'],'FAIL')
        self.assertEqual(result['issues'],[
            {'kind':'packed_word_mismatch','expected':213,'observed':212},
            {'kind':'decoded_value_mismatch','field':'b','expected':-3,'observed':-2},
            {'kind':'missing_decoded_value','field':'a'}])
        del root['evidence']
        self.assertEqual(mod.audit(root)['status'],'REVIEW')
        self.assertEqual(len(mod.audit(root)['issues']),3)

    def test_invalid_contract(self):
        base=example(8,[field('a',0,3,False,5),field('b',4,4,True,-3)])
        cases=[]
        for key,val in [('word_width',0),('word_width',257),('word_width',True),('fields',[]),('fields',{}),('evidence',None),('extra',1)]:
            x=copy.deepcopy(base); x[key]=val; cases.append(x)
        for key,val in [('name','a b'),('name','é'),('name','a'*65),('name',True),('lsb',-1),('lsb',8),('lsb',True),('width',0),('width',9),('width',True),('signed',0),('value',8),('value',-1),('value',True),('extra',1)]:
            x=copy.deepcopy(base);x['fields'][0][key]=val;cases.append(x)
        for key,val in [('lsb',2),('name','a'),('value',-9),('value',8)]:
            x=copy.deepcopy(base);x['fields'][1][key]=val;cases.append(x)
        for val in [-1,256,True,221]:
            x=copy.deepcopy(base);x['evidence']['packed_word']=val;cases.append(x)
        for vals in [{'a':True},{'a':8},{'b':-9},{'unknown':0},[]]:
            x=copy.deepcopy(base);x['evidence']['decoded_values']=vals;cases.append(x)
        for x in cases:
            with self.subTest(x=x), self.assertRaises(mod.Invalid):
                mod.audit(x)

    def cli(self, raw):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'evidence.json';p.write_bytes(raw)
            proc=subprocess.run([sys.executable,str(SCRIPT),str(p)],capture_output=True,check=False)
            self.assertEqual(p.read_bytes(),raw)
            self.assertEqual(len(list(Path(d).iterdir())),1)
            self.assertEqual(proc.stderr,b'')
            return proc.returncode,json.loads(proc.stdout)

    def test_reject_special_input_paths(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            source=folder/'source.json';source.write_text('{}')
            paths=[folder,folder/'missing']
            if hasattr(os,'mkfifo'):
                pipe=folder/'pipe';os.mkfifo(pipe);paths.append(pipe)
            try:
                link=folder/'link';link.symlink_to(source);paths.append(link)
            except (OSError,NotImplementedError):
                pass
            for path in paths:
                proc=subprocess.run([sys.executable,str(SCRIPT),str(path)],capture_output=True,timeout=2)
                self.assertEqual(proc.returncode,3)
                self.assertEqual(json.loads(proc.stdout)['status'],'INVALID')

    def test_cli_examples_and_invalid_json(self):
        for name,code,status in [('pass',0,'PASS'),('fail',1,'FAIL'),('review',2,'REVIEW')]:
            raw=(ROOT/'examples'/f'{name}.json').read_bytes()
            self.assertEqual(self.cli(raw)[0],code)
            self.assertEqual(self.cli(raw)[1]['status'],status)
        for raw in [b'{"word_width":1,"word_width":2}',b'{"x":{"y":1,"y":1}}',b'{"x":1.0}',b'{"x":NaN}',b'{"x":Infinity}',b'[',b'\xff',b' '*65537,b'['*2000+b'0'+b']'*2000,b'9'*81]:
            code,result=self.cli(raw)
            self.assertEqual((code,result['status']),(3,'INVALID'))
            self.assertIsNone(result['expected_packed_word'])

if __name__ == '__main__':
    unittest.main()
