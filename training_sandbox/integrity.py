import hashlib, os
H = os.path.dirname(__file__)
FILES = ['sim.py', 'policy_engine.py', 'baseline.py', '../training_contract.json', 'scenarios.json']
def digest(): return {f: hashlib.sha256(open(os.path.join(H, f), 'rb').read()).hexdigest() for f in FILES}
def write(): open(os.path.join(H, 'baseline.sha256'), 'w').write('\n'.join(f'{v}  {k}' for k, v in digest().items()) + '\n')
def verify():
    exp = dict(l.split('  ')[::-1] for l in open(os.path.join(H, 'baseline.sha256')).read().split('\n') if l)
    cur = digest(); bad = [k for k in cur if exp.get(k) != cur[k]]
    if bad: raise RuntimeError('IMMUTABLE BASELINE MODIFIED: ' + ', '.join(bad))
    return True
if __name__ == '__main__': write(); print('baseline.sha256 written')
