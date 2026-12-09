# Model of the WotW shared eye ring: 4 slots x 2 keyed mutexes. Random interleaving of the game render thread
# and the XR thread at every mutex step. Reports whether the ring ever wedges (game never copies again).
import random, sys
K=4
class M:
    def __init__(s): s.key=0; s.owner=None
    def acq(s,who,k):
        if s.owner is None and s.key==k: s.owner=who; return True
        return False
    def rel(s,who,k): assert s.owner==who; s.owner=None; s.key=k
def run(fixed, steps, seed):
    rnd=random.Random(seed)
    slots=[dict(m=[M(),M()],seq=0,held=False) for _ in range(K)]
    st={'seq':0,'shown':None,'copied':0,'lastcopy':0}
    def game():
        cand=[s for s in slots if not s['held']]
        cand.sort(key=lambda s:s['seq'])
        if not fixed: cand=cand[:1]
        for s in cand:
            if not s['m'][0].acq('g',0): yield; continue
            yield
            if not s['m'][1].acq('g',0): s['m'][0].rel('g',0); yield; continue
            yield
            st['seq']+=1; s['seq']=st['seq']; yield
            s['m'][0].rel('g',1); yield
            s['m'][1].rel('g',1); st['copied']+=1; return
    def xr():
        sh=st['shown']
        newest=None
        for s in slots:
            if s['seq'] and not s['held'] and (sh is None or s['seq']>sh['seq']) and (newest is None or s['seq']>newest['seq']): newest=s
        yield
        for s in slots:
            if s is newest or s is sh or not s['seq'] or s['held']: continue
            if s['m'][0].acq('x',1):
                yield
                if s['m'][1].acq('x',1): s['m'][1].rel('x',0); s['m'][0].rel('x',0); s['seq']=0
                else: s['m'][0].rel('x',1 if fixed else 0)
                yield
        if newest is None: return
        if not newest['m'][0].acq('x',1): return
        yield
        if not newest['m'][1].acq('x',1): newest['m'][0].rel('x',1); return
        newest['held']=True
        if sh: sh['m'][0].rel('x',0); sh['m'][1].rel('x',0); sh['held']=False
        st['shown']=newest
    g=game(); x=xr(); frame=0
    for i in range(steps):
        try: next(g if rnd.random()<0.5 else x)
        except StopIteration as e:
            pass
        # restart finished coroutines
        for name in ('g','x'):
            pass
        try: g.send(None) if False else None
        except: pass
        # crude: recreate exhausted generators
        if g.gi_frame is None: g=game(); 
        if x.gi_frame is None: x=xr()
        if i-st.get('mark',0)>2000:
            return ('WEDGED at step %d, copies %d'%(i,st['copied']))
        if st['copied']!=st.get('lc'): st['lc']=st['copied']; st['mark']=i
    return 'ok, copies %d'%st['copied']
for fixed in (False,True):
    res=[run(fixed,200000,s) for s in range(30)]
    w=sum(r.startswith('WEDGED') for r in res)
    print('fixed' if fixed else '1.0.1', ': wedged in',w,'of 30 runs;', res[0])
