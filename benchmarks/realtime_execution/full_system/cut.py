import system, json, os, numpy as np
out=os.path.expanduser("~/res/sys/corte/r0"); c=dict(hosts=["pi4","pi5"],alpha="bus",every=4,unicast=True,cut=True)
r=system.run(c,20,out); T=r["cut_ns"]
for k in ("cmd","thr"):
    rows=[l.split() for l in open(out+"/pi4.txt") if l.startswith(k+" ")]; t=np.array([(int(l[1])-T)/1e9 for l in rows]); v=np.array([[float(x) for x in l[2:]] for l in rows if 1])
    print(k,"last",t.max())
    for a in range(-4,10,1):
        m=(t>=a)&(t<a+1); print(a, m.sum(), np.round(v[m].mean(0),4) if m.any() else "", np.round(np.abs(np.diff(v[m],axis=0)).mean(),5) if m.sum()>1 else "")
