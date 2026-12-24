import json,sys,collections,statistics as st
g=collections.defaultdict(list)
for l in open(sys.argv[1]):
    r=json.loads(l)
    if r['ok']: g[r['name']].append(r)
    else: print('BAD',r['name'],r['rep'],r.get('error'))
for n in sorted(g):
    R=g[n]; f=lambda k,q:[r[k][q] for r in R if k in r and q in r[k]]
    s=f"{n:24s} n={len(R)} Pi4 {st.mean(r['mbit']['pi4'] for r in R):6.1f} Mb "
    for k in ('loop','pose','image'):
        if f(k,'lost'): s+=f"| {k} lost {st.mean(f(k,'lost')):5.2f}% p50 {st.median(f(k,'p50')):6.2f} p99 {st.median(f(k,'p99')):6.2f} max {max(f(k,'max')):6.1f} >5ms {st.mean(f(k,'over5')):5.1f}% "
    print(s)
