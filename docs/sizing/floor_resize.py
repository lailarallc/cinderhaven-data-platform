"""Ruling 20261221-0230 conditions 1-6: A5.29's minimum run sized at seed 0, offline rerun of seed_costing.simulate on the
harness DB's world. Options: as is; A every run (launch builds too) raised to its mode's minimum; B one run per unbroken
held-back stretch, covering it, at the minimum or more (and A's raise elsewhere). Reads costing inputs; prints costing
figures only (the anchors' own counts are truth-derived and are not printed). From a worktree."""
import sys, json, inspect, collections as C; sys.path[:0]=["tests","generation"]
import pc_guard; pc_guard.require("a sizing")
from datetime import timedelta
from decimal import Decimal
import harness, psycopg2, psycopg2.extras
v=harness.harness_values(); harness.guard(v)
import seed_costing as sc, seed_config as cfg, realism_bundle
mode={p["sku"]:p["mode"] for p in cfg.ALL_PRODUCTS}
FLOOR={s:cfg.A529_MIN_RUN_UNITS[m] for s,m in mode.items()}
with psycopg2.connect(harness.dsn(v),connect_timeout=5) as conn:
    cur=conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    products, demand, shipped, ubm, outs, slug, stores, sales = sc.load_inputs(cur)
bundle=realism_bundle.load(); prices=sc.bill_prices(products, shipped, sc.cost_path(bundle))
base=inspect.getsource(sc.simulate)
def sub1(s,a,b): assert s.count(a)==1,a; return s.replace(a,b)
# every snapshot carries next week's need, for condition 2
base=sub1(base,"snaps.append((w, sku, on_hand, incoming, avg_daily))","snaps.append((w, sku, on_hand, incoming, avg_daily, need[wi + 1] if wi + 1 < len(need) else 0))")
A=sub1(base,"            if size:\n","            if size:\n                size = max(size, FLOOR[sku])\n")
A=sub1(A,"max(1, sum(need[start:start + LAUNCH_BUILD_WEEKS]))","max(FLOOR[sku], sum(need[start:start + LAUNCH_BUILD_WEEKS]))")
B=sub1(A,"            elif wi in suppress:\n                size = max(0, short)\n",
 "            elif wi in suppress:\n"
 "                end = wi\n"
 "                while end + 1 in suppress:\n"
 "                    end += 1\n"
 "                whole = sum(need[wi + 1:end + lead_weeks + 2]) - on_hand - incoming\n"
 "                size = max(whole, FLOOR[sku]) if short > 0 else 0\n")
ns=dict(vars(sc)); ns["FLOOR"]=FLOOR
fns={}
for name,src in (("as is",base),("A",A),("B",B)):
    exec(src.replace("def simulate(","def sim_x("),ns); fns[name]=ns["sim_x"]
Y=lambda d: d.year-2023
out={}
for name,f in fns.items():
    runs,lots,balances,snaps,issues=f(products, demand, sales, outs, slug, None)
    r={}
    r["runs"]=len(runs); r["under_min_incl_launch"]=sum(x[5]<FLOOR[x[1]] for x in runs); r["under_10k"]=sum(x[5]<10000 for x in runs)
    sh=C.defaultdict(lambda:[0,0,0])
    for w,s,oh,inc,avg,nxt in snaps:
        y=Y(w)
        if 0<=y<=2: sh[y][0]+=1; sh[y][1]+=(oh==0); sh[y][2]+=(oh<nxt)
    r["is_stockout_share"]={f"y{y+1}":round(sh[y][1]/sh[y][0],4) for y in range(3)}
    r["under_a_week_cover_share"]={f"y{y+1}":round(sh[y][2]/sh[y][0],4) for y in range(3)}
    exp={lc:e for lc,s,rid,day,e,u in lots}
    r["units_sold_past_expiry"]=sum(n for lc,s,x,n in issues if x["sold_on"]>exp[lc])
    left=0
    for s,end in cfg.DISCONTINUED.items():
        rows=[x for x in snaps if x[1]==s and x[0]>=end]
        if rows: left+=min(rows)[2]
    r["units_left_at_discontinuation"]=left
    ye={}
    for y in (2023,2024,2025):
        last=max(w for w,*_ in snaps if w.year==y)
        ye[y]=sum(oh+inc for w,s,oh,inc,*_ in snaps if w==last)
    r["year_end_on_hand_plus_transit"]=ye
    goods={x[0]:Decimal(str(sc.goods_billed(prices,x)))/x[5] for x in runs}
    cost={lc:goods[rid] for lc,s,rid,*_ in lots}
    cg=C.defaultdict(Decimal)
    for lc,s,x,n in issues: cg[x["sold_on"].year]+=cost[lc]*n
    r["cogs_by_year_$M"]={y:round(float(cg[y])/1e6,3) for y in (2023,2024,2025)}
    co=[x for x in runs if mode[x[1]]=="co" and x[5]<4000]
    r["copack_fee_runs_under_4000"]=len(co); r["fee_dollars_at_draw_mean"]=375*len(co)
    out[name]=r; print(name, json.dumps(r, default=str))
json.dump(out,open(sys.argv[1],"w"),indent=1,default=str)
