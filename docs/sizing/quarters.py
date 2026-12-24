"""The no-sales quarter's dark part, worked out from registered values: P(a stocked pair is dark every day of a quarter)
by measured quarter, cold and warm. A Monte Carlo on A7.15's rates and A7.14's durations; no world, no truth."""
import sys, math, random, statistics
sys.path[:0]=["generation","tests"]
import pc_guard; pc_guard.require("a sizing")
import realism_bundle
by=realism_bundle.load().constant("group10_floors","void_episodes")(); s=by[0]["sigma"]; med=5
Q=[12,13,14,13]*3; edges=[0]
for q in Q: edges.append(edges[-1]+7*q)
rng=random.Random(20261221); N=400000
def run(pre):
    hit=[0]*12; dark=[0.0]*3
    for _ in range(N):
        iv=[]
        spans=([( -pre, 0, by[0])] if pre else [])+[(364*t,364*(t+1),by[t]) for t in range(3)]
        for a,b,e in spans:
            mu=e["per_door_sku"]*(b-a)/364; n=0; L=math.exp(-mu); p=rng.random()
            while p>L: n+=1; p*=rng.random()
            for _ in range(n):
                st=rng.randrange(a,b); d=max(1,round(rng.lognormvariate(math.log(med),s)))
                if st+d>0: iv.append((max(0,st),st+d))
        iv.sort(); m=[]
        for a,b in iv:
            if m and a<=m[-1][1]: m[-1][1]=max(m[-1][1],b)
            else: m.append([a,b])
        for k in range(12):
            if any(a<=edges[k] and b>=edges[k+1] for a,b in m): hit[k]+=1
    return [h/N for h in hit]
for name,pre in (("cold",0),("warm",728)):
    h=run(pre); print(name,"by quarter %:",[round(100*x,2) for x in h],"by year %:",[round(100*statistics.fmean(h[4*y:4*y+4]),2) for y in range(3)])
