"""Continuation of the SA88 mission study. Keep old development and confirmation records immutable."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from functools import lru_cache
import ctypes as ct
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from scipy.optimize import brentq

import endurance as e
import endurance_check as check
from endurance import Layout, OUT, ps, pack, am, m, a

HOT_FACTOR = math.sqrt(ps.COOL/ps.HOT)
PAST = ("first", "retest", "retained", "local", "trimmed", "finalists")


def read(name):
    return json.loads((OUT/("endurance_"+name+".json")).read_text(encoding="utf-8"))


def save(name, **data):
    ps.save(OUT/("endurance_"+name+".json"),dict(**e.EVIDENCE,budget_usd=0,**data))


def diagnostic_comparison(source, d):
    """A historical score can establish a lead only in its own model."""
    x=Layout(**d["layout"])
    return dict(source=source,kg=d["comparison_kg"],incumbent=d["incumbent"],status=d["status"],
                stretch_status=d["vs_centered"]["both"]["status"],
                stretch_gap_s=d["vs_centered"]["both"]["descriptive_gap_s"],
                provisional=not x.cross or x.cross!="debit" or (x.cu,x.fe,x.friction)!=(6.5,.50,.03),
                seconds=[min(e.case_seconds(q).values()) for q in d["conditions"].values()],
                eligibility=[q["defects"] for q in d["conditions"].values()],
                comparisons={key:{k:v for k,v in rec.items() if k in
                   ("status","raw_gain","reason","stressed_gain","delta_l1","delta_l2","uncertainty","min_gain")}
                   for key,rec in d["vs_H"].items()})


def repair():
    """Score earlier experiments in place in memory, leaving their frozen bytes untouched."""
    e.configure()
    check.read_inputs()
    history={}
    for source in PAST:
        trials=read(source)["trials"]
        old={k:d["status"] for k,d in trials.items()}
        e.score_batch(trials)
        batch={}
        for name,d in trials.items():
            if name in e.PREVIOUS:
                continue
            r=diagnostic_comparison(source,d)
            r["archived_status"]=old[name]
            r["key"]=name
            batch[name]=r
        print(source,len(batch),"rejections to H shortlist",
              sum(r["archived_status"]=="REJECTED" and r["status"]=="SHORTLIST" for r in batch.values()))
        history[source]=batch
    assert history["finalists"]["extra_debit"]["status"]=="SHORTLIST"
    rated=read("rated")["trials"]
    e.score_batch(rated,"candidate")
    comparisons={key:dict(vs_104=d["vs_candidate"],vs_H=d["vs_H"],
                           stretch_gap_s=d["vs_centered"]["both"].get("descriptive_gap_s"))
                 for key,d in rated.items()}
    save("rescored",history=history,rated=comparisons,stretch_kg=e.centered_installation(),
         note="Historical screening against original H, and separate corrected comparison against 104. No sweep row counts as an attempt.")


def original_controls():
    """Unchanged H and centered time references plus conventional drive with the common installation costs."""
    return {"H":e.ORIGINAL,"centered":e.PRIOR,
            "H_reinstalled":replace(e.ORIGINAL,esc=1.2,kit=1.,series=94)}


def full_mass_control():
    e.configure()
    for n in [101,96,95,94]:
        x=replace(e.ORIGINAL,esc=1.2,kit=1.,series=n)
        print(n,e.cost(x)["kg"])


@lru_cache(None)
def engine():
    """Compile one project-local solver for this interpreter. No named simulation suite binary is used."""
    import os
    from numpy.ctypeslib import ndpointer
    src=Path(__file__).with_name("flight_kernel.rs")
    ext="dll" if os.name=="nt" else ("dylib" if sys.platform=="darwin" else "so")
    lib=Path(sys.prefix)/("flight_kernel."+ext)
    if not lib.exists() or lib.stat().st_mtime<src.stat().st_mtime:
        if Path(sys.prefix).resolve() != (src.parent/".venv").resolve():
            raise RuntimeError("Run in the project .venv")
        subprocess.run(["rustc","--edition","2021","--crate-type","cdylib","-C","opt-level=3",
                        "-C","target-cpu=native","-C","panic=abort",str(src),"-o",str(lib)],check=True)
    obj=ct.CDLL(str(lib))
    arr=ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
    obj.flight.argtypes=[ct.c_size_t,ct.c_size_t,arr,arr,ct.c_double,ct.c_double,ct.c_int,arr]
    obj.flight.restype=None
    obj.rotor.argtypes=[ct.c_size_t,ct.c_size_t,arr,ct.c_int,ct.c_size_t,arr,arr]
    obj.rotor.restype=None
    return obj


@lru_cache(None)
def table():
    """The same SA88 scaling and discharge lookup, with no new fits."""
    cell=check.cell
    ecm=cell.ECM()
    tab=ecm.tab.copy()
    tab[:,:,:2]+=np.interp(ecm.soc,pack.SOC_DV,pack.CELLS["SA88"]["dv"])[None,:,None]
    return len(ecm.T),len(ecm.soc),np.r_[ecm.T,ecm.soc,tab.ravel()]


def parameters(x,q,proto,*,aux=500.,resistance=1.,volts=0.,bus=290.88,wire_factor=1.):
    """Independently construct all branch powers from whole-vehicle loads.

    The inputs are individual series cells. One loss removes an entire pack.
    The second implementation does not use the project mission row transformations.
    """
    cell=check.cell
    th=cell.fitted_heat().th
    base=pack.CELLS["SA88"]
    amb,extra=pack.housing_heat("stack",x.packs,x.packs*x.series,1)
    vmin=max(2.88,290.88/x.series)+volts
    out=[]
    for i,name in enumerate(ps.NAMES):
        assert proto["coolant_g"][i]==0 and proto["t0"][i]==25
        fault=name in ("motor out","pack out")
        h,l,d=q["hot_W" if proto["t_air"][i]==35 else "mild_W"]
        oh,od=q["fault_W"] if name=="motor out" else (h,d)
        n=x.packs*x.series
        live=n-x.series*(name=="pack out")
        out.append([proto["r_ext"][i]*wire_factor,cell.CAPACITY_AH*3600*proto["q"][i],
            pack.SPREAD["r"],pack.SPREAD["q"],amb*th["G_amb"],proto["t_air"][i],
            (th["C_cell"]*base["heat"]+extra)/3,max(vmin,bus/x.series),
            th["R_joint"]*base["copper"],th["G_ax"],proto["r_takeoff"][i]*resistance,proto["r"][i]*resistance,
            (h+aux)/n,(l+aux)/n,(oh+aux)/live,(od+aux)/live,(1.10*oh+aux)/live,fault])
    return np.asarray(out,float)


def paths(jobs,*,dt=1.25,spacing=5.,quick=False,workers=6):
    """One control and one mesh for all job rows. Shortcuts are never final evidence."""
    if any(abs(np.rint(t/dt)-t/dt)>1.e-9 for t in (15.,60.,75.,105.,180.,spacing)) or 75%spacing>1.e-8:
        raise ValueError("Time step must resolve all phase boundaries and checkpoints")
    lib=engine()
    nt,ns,data=table()
    def simulate(p):
        output=np.zeros(5)
        lib.flight(nt,ns,data,p,dt,spacing,int(quick),output)
        if not np.isfinite(output).all() or output[0]==-999.:
            raise ArithmeticError(output)
        first,why,v,tries,stop=output
        last=5.*math.floor((first-spacing)/5.+1.e-10)
        return dict(first_rejected_s=first,planned_s=last if last>=180. else 0.,
                    limit=("none","voltage","current","heat","energy")[int(why)],last_endpoint_cell_V=v,
                    branches=int(tries)-int(v>0.),prefix_limit_s=stop)
    with ThreadPoolExecutor(workers) as pool:
        rows=list(pool.map(simulate,[p for _,cases in jobs for p in cases]))
    result={}
    for j,(key,_) in enumerate(jobs):
        by=dict(zip(ps.NAMES,rows[6*j:6*j+6]))
        times={k:v["planned_s"] for k,v in by.items()}
        binding=min(times,key=times.get)
        result[key]=dict(by_case=by,planned_s=times[binding],cases_s=times,
                         limiting_case=binding,limit=by[binding]["limit"])
    return result


def independent_replay():
    start=time.perf_counter()
    proto=e.configure()
    check.read_inputs()
    data=read("rated")["trials"]
    x=original_controls()["H_reinstalled"]
    d=e.trial(x)
    reference=ps.score_rows([("conventional",w,e.row_for(x,q,proto)) for w,q in d["conditions"].items()],
                            dt=.625,mark=5.)
    for w,q in d["conditions"].items():
        q["time"]=reference["conventional"][w]
        q["time"]["floor_after_wire_V"]=x.series*q["time"]["floor_after_wire_V"]/ps.NS
    data["conventional"]=d
    cases=[]
    for key,t in data.items():
        for w,q in t["conditions"].items():
            cases.append(((key,w),parameters(Layout(**t["layout"]),q,proto)))
    for name in ("102s_hot",):
        q=read("limits")["cases"][name]["tests"]["ordinary"]
        cases.append(((name,"envelope"),parameters(Layout(**data["light_debit"]["layout"]),q,proto)))
    results={}
    for dt,spacing in ((1.25,5.),(.625,.625)):
        t=time.perf_counter()
        answer=paths(cases,dt=dt,spacing=spacing)
        print("Dense",dt,"time %.2f"%(time.perf_counter()-t),flush=True)
        for (key,w),r in answer.items():
            model=(data[key]["conditions"][w] if key in data else read("limits")["cases"][key]["tests"]["ordinary"])
            primary=e.case_seconds(model)
            diffs={n:r["cases_s"][n]-primary[n] for n in ps.NAMES}
            r["delta_s"]=diffs
            if max(map(abs,diffs.values()))>5.:
                raise ArithmeticError((key,w,diffs))
            results.setdefault(key,{}).setdefault(w,{})[str(dt)]=r
            print(key,w,r["planned_s"],r["limiting_case"],r["limit"],list(diffs.values()),flush=True)
    save("independent",paths=results,conventional=d,seconds=time.perf_counter()-start)


def copper():
    """Electrical diagnosis and an optimistic, weight-paid uniform wire replacement."""
    start=time.perf_counter()
    proto=e.configure()
    history=read("rated")["trials"]
    jobs=[]
    details={}
    for key in ("candidate","balanced_debit","light_debit","102s_hot"):
        d=history["light_debit" if key=="102s_hot" else key]
        hardware=d["hardware"]
        x=Layout(**d["layout"])
        q=d["conditions"]["envelope"]
        slack=hardware["margin_kg"]
        if key=="102s_hot":
            z=read("limits")["cases"][key]
            slack=z["margin_kg"]
            q=z["tests"]["ordinary"]
        wire=hardware["components_kg"]["wiring"]
        for name,price,res,paid in (("stock",1.,1.,0.), ("double_copper",.5,1.,wire),
                  ("all_slack",wire/(wire+slack),1.,slack), ("zero_wire",0.,1.,0.),
                  ("cell_minus_10",1.,.90,0.),("cell_plus_10",1.,1.10,0.)):
            row=parameters(x,q,proto,resistance=res,wire_factor=price)
            jobs.append(((key,name),row))
            details.setdefault(key,{})[name]=dict(wire_factor=price,resistance=res,extra_kg=paid,
                 spare_kg=slack-paid,comparison_eligible=bool(name in ("stock","all_slack")))
        # A capacity/current sharing mismatch is a diagnostic without a design credit.
        for pct in (.02,.05):
            row=parameters(x,q,proto)
            row[ps.NAMES.index("pack out"),14:17]*=1.+pct
            name=f"excess_after_loss_{pct}"
            jobs.append(((key,name),row))
            details[key][name]=dict(excess_W_fraction=pct,comparison_eligible=False)
    z=paths(jobs,dt=.625,spacing=.625)
    for (key,name),val in z.items():
        details[key][name].update(val)
    for key,v in details.items():
        print(key,{k:r["planned_s"] for k,r in v.items()})
    save("conduction",cases=details,seconds=time.perf_counter()-start)


def yaw_scan(phase=26.25, step=.25, ns=13,n=48):
    """All possible center headings modulo 90 degrees. Each retains the full heading uncertainty."""
    from scipy.ndimage import maximum_filter1d
    angles=np.arange(-45.,45.,step)
    y,s=np.meshgrid(angles-phase/2,np.linspace(1.35,1.65,ns))
    xyz=a.positions(phase,y.ravel())
    peak=max(float(a.interaction(phase,t)) for t in ("area","contracted"))
    w=[]
    for rho,v in zip(e.WEATHER,e.DUTY):
        blend,field=a.airloads(xyz,.4,.01,rho,v,s.reshape(-1,1),n=n)
        values=(1-blend[0])*peak**2+blend[0]*field.reshape(len(s),len(angles),3).max(0)
        w.append(maximum_filter1d(values,2*int(round(15/step))+1,axis=0,mode="wrap"))
    return angles,np.array(w).transpose(1,0,2)


def yaw_test():
    start=time.perf_counter()
    proto=e.configure()
    design=read("rated")["trials"]["candidate"]
    x=Layout(**design["layout"])
    t=design["conditions"]["envelope"]
    angles,ws=yaw_scan()
    mid=np.argmin(abs(angles))
    np.testing.assert_allclose(ws[mid],t["wake"],atol=1.e-5)
    print("heading center, min, best",ws[mid],ws.min(axis=0),angles[ws.argmin(axis=0)],flush=True)
    np.savez_compressed(OUT/"endurance_headings.npz",yaw=angles,wake=ws)
    rows={}
    for i in np.unique([mid,ws[:,0,1].argmin(),ws[:,0,2].argmin()]):
        y=replace(x,yaw_offset=angles[i])
        q=e.loads(y,design["hardware"],"envelope",sections=96,hover_points=read("rated")["hover_used"])
        rows[str(angles[i])]=(y,q)
    runs=paths([(k,parameters(x,q,proto)) for k,(x,q) in rows.items()],dt=.625,spacing=.625)
    metrics={k:dict(bus_W=q["bus_W"],time=runs[k]) for k,(_,q) in rows.items()}
    print({k:[z["time"]["planned_s"],z["bus_W"][1]] for k,z in metrics.items()})
    save("yaw",offsets=metrics,min_wake=ws.min(axis=0),center=ws[mid],seconds=time.perf_counter()-start)

def min_motor(torque, ratio):
    u=torque/(ratio*m.TORQUE_NM_KG[1])
    return np.maximum(u,m.SMALL_KG**.25*u**.75)


def drive_intervals(d, points, hot=False, step=.01):
    """Optimistic phase-by-phase relaxation of drive and wiring at one fixed propeller.

    A ratio interval is charged the least gear mass at its left endpoint.
    Across the interval give away the smallest torque-limited motor (right)
    and let motor mass vary continuously *between* flight points. Minimize
    A/k**(5/3)+B*k, further relaxing A and B to separate endpoint minima.
    """
    x=Layout(**d["layout"])
    h=d["hardware"]
    c=h["components_kg"]
    fixed=h["kg"]-c["battery"]-1.1*c["motors"]-c["gears"]
    lo=np.r_[1.,np.linspace(2.,8.,round(6/step)+1)[:-1]]
    hi=np.r_[1.,lo[2:],8.]
    factor=HOT_FACTOR if hot else 1.
    gear=np.where(lo==1.,0.,c["gears"]*(lo/x.ratio)**.09899*factor**.78137)
    rating=h["shaft_rating_W"]*factor
    tor=max(v["shaft_W"]*30/np.pi/v["rpm"] for v in points.values())
    for q in d["conditions"].values():
        w=np.array(q["rpm"])*np.pi/30/x.ratio
        tor=max(tor,np.max(np.array(q["parts_W"]["shaft"])/w)/e.N)
    friction=np.where(lo==1.,0.,x.friction*rating*(a.D/2)/x.tip)
    req=tor*h["peak"]+friction
    kg=min_motor(req,hi)
    rows=[]
    for p in [5,6]:
        for ns in range(84,108):
            bat=e.battery(p,ns)
            spare=280.-fixed-bat["kg"]-gear-1.1*e.N*kg
            ok=spare>=0
            if not ok.any():
                continue
            upper=kg+spare/(1.1*e.N)
            wire=e.N*.1*(x.esc+kg)
            costs={}
            for regime,q in d["conditions"].items():
                shaft=np.array(q["parts_W"]["shaft"])[0]
                omega=np.array(q["rpm"])[0]*np.pi/30/x.ratio
                load=shaft+e.N*friction[:,None]*omega
                A=x.cu*load**2/(e.N*(omega*hi[:,None])**2)
                B=e.N*x.fe*omega*lo[:,None]
                k=np.clip(((5/3)*A/B)**(3/8),kg[:,None],np.maximum(kg,upper)[:,None])
                total=load+A/k**(5/3)+B*k
                costs[regime]=total[ok].min(0)
            # Feasible witness to retest both time and efficiency.  Use the
            # highest allowed g where a motor can pay for all peak torques.
            j=int(np.flatnonzero(ok)[-1])
            rows.append(dict(packs=p,series=ns,relaxed_W=costs,
                spare_kg=float(max(spare)),wire_factor=float(np.min((wire/(wire+np.maximum(spare,0)))[ok])),
                best_ratio=float(hi[j]),min_kg=float(kg[j]),ratio_bins=int(ok.sum()),
                direct=bool(ok[0]),min_ratio=float(lo[ok].min())))
    return rows


def fixed_drive():
    start=time.perf_counter()
    proto=e.configure()
    source=read("rated")
    d=source["trials"]["candidate"]
    x=Layout(**d["layout"])
    z={}
    jobs=[]
    for hot in (False,True):
        label="hot" if hot else "reference"
        rows=drive_intervals(d,source["hover_used"],hot)
        for r in rows:
            y=replace(x,packs=r["packs"],series=r["series"])
            for name,w in r["relaxed_W"].items():
                q=dict(hot_W=w,mild_W=w,fault_W=w[[0,2]])
                # A pack-loss flight is necessary for every flight. Ignore all
                # other branches for this relaxed comparison and report only it.
                for kind,wire in [("stock",1.),("joint",r["wire_factor"])]:
                    k=(label,y.packs,y.series,name,kind)
                    jobs.append((k,parameters(y,q,proto,wire_factor=wire)))
        z[label]=rows
    result=paths(jobs,quick=True)
    for label,rows in z.items():
        for r in rows:
            r["screen_s"]={name:{kind:result[(label,r["packs"],r["series"],name,kind)]["cases_s"]["pack out"]
                    for kind in ("stock","joint")} for name in e.MEASURES}
        print(label,len(rows),[(p,max(v["series"] for v in rows if v["packs"]==p)) for p in {u["packs"] for u in rows}])
        print(max(rows,key=lambda r:r["screen_s"]["envelope"]["joint"]))
    # Test a buildable continuous motor choice plus a second slightly heavier one.
    exact={}
    for label,rows in z.items():
        for r in sorted(rows,key=lambda r:r["screen_s"]["envelope"]["joint"],reverse=True)[:3]:
            for more in (.0001,.008):
                y=replace(x,packs=r["packs"],series=r["series"],motor=r["min_kg"]+more,ratio=r["best_ratio"])
                h=e.cost(y,hover_points=source["hover_used"])
                if label=="hot":
                    inc=h["components_kg"]["gears"]*(HOT_FACTOR**.78137-1.)
                    h["shaft_rating_W"]*=HOT_FACTOR
                    h["kg"]+=inc
                    h["components_kg"]["gears"]+=inc
                    h["margin_kg"]-=inc
                if h["margin_kg"]<0:
                    continue
                tag=f"{label}_{y.packs}_{y.series}_{more}"
                t=exact[tag]=dict(layout=asdict(y),hardware=h,conditions={})
                for regime in e.MEASURES:
                    q=repower(d["conditions"][regime],y,h)
                    t["conditions"][regime]=q
    todo=[((k,w),parameters(Layout(**t["layout"]),q,proto)) for k,t in exact.items() for w,q in t["conditions"].items()]
    all_out=paths(todo,dt=.625,spacing=2.5)
    for (key,w),out in all_out.items():
        exact[key]["conditions"][w]["time"]=out
    for key,t in exact.items():
        print(key,round(t["hardware"]["margin_kg"],4),[q["time"]["planned_s"] for q in t["conditions"].values()])
    save("drive",ratio_relaxation=z,trials=exact,seconds=time.perf_counter()-start)


def repower(q,x,h,ref_ratio=8.):
    """Reuse the converged blade forces, change only the drive and battery."""
    shaft=np.array(q["parts_W"]["shaft"])
    omega=np.array(q["rpm"])*np.pi/30/ref_ratio
    rate=x.ratio*omega
    box=0.*omega if x.ratio==1 else e.N*h["shaft_rating_W"]*omega*(a.D/2)/x.tip
    gear=x.friction*box
    c=x.cu/(e.N*x.motor**(5/3)*rate**2)
    cu=c*(shaft+gear)**2
    fe=e.N*x.fe*x.motor*rate
    total=shaft+gear+cu+fe
    tr=h["trim"]
    factor=1+((tr["induced"]-1)*shaft[1,0]+(tr["heat"]-1)*c[1,0]*shaft[1,0]**2)/total[1,0]
    load=dict(hot_W=total[0],mild_W=total[1],fault_W=total[0,[0,2]]*factor)
    dg=box[0]*max(m.GEAR_LOSS[2]-x.friction,0.)
    tor=(h["peak"]*shaft+gear)/(e.N*omega)
    margins=dict(torque_margin_Nm=h["capacity_Nm"]-np.max(tor),
            esc_margin_W=h["rating_W"]-np.max(tor*omega*np.sqrt(h["peak"])))
    return dict(**load,**am.metrics(load,a.REFERENCE),parts_W=dict(shaft=shaft,gear=gear,copper=cu,iron=fe),
            rpm=rate*30/np.pi,linear_J=(dg*(1+2*c[0]*(shaft[0]+gear[0])))@ps.LOADS,
            quadratic_J=(c[0]*dg**2)@ps.LOADS,**margins,defects={k:v for k,v in margins.items() if v<0})

def controls():
    """Dependency test. Change just one phase of delivered power in each job.

    Require the same 110% landing and the same after-loss powers in all
    eligible studies. Selective reductions here are inverse requirements.
    """
    proto=e.configure()
    begin=time.perf_counter()
    rated=read("rated")
    d=rated["trials"]["candidate"]
    x=Layout(**d["layout"])
    q=d["conditions"]["envelope"]
    test={}
    for i,name in enumerate(("hover","loiter","divert","all")):
        for delta in [.0,.01,.02,.03,.05,.10,.15,.25]:
            scales=np.ones(3)
            scales[i if i<3 else slice(None)]-=delta
            z=dict(hot_W=q["hot_W"]*scales,mild_W=q["mild_W"]*scales,fault_W=q["fault_W"]*scales[[0,2]])
            test[name,delta]=parameters(x,z,proto)
    faults=ps.NAMES.index("pack out")
    a0=parameters(x,q,proto)
    for ns in (105,106,107):
        test["unpaid_series",ns]=parameters(replace(x,series=ns),q,proto)
    for excess in (0,.02,.05):
        r=a0.copy()
        r[faults,14:17]*=1.+excess
        test["loss_imbalance",excess]=r
    work=paths(list(test.items()),dt=.625,spacing=5.)
    output={}
    for (name,delta),val in work.items():
        output.setdefault(name,{})[str(delta)]=dict(s=val["planned_s"],limiting=val["limiting_case"],
            next=min(v for k,v in val["cases_s"].items() if k!=val["limiting_case"]))
    for k,r in output.items():
        print(k,[v["s"] for v in r.values()],flush=True)
    # Cross-check R2 at the best attainable hot-rated string count with
    # all further available mass allocated to copper as in R1.
    joint={}
    jobs=[]
    for key,t in read("drive")["trials"].items():
        if key not in ("reference_5_104_0.0001","hot_5_103_0.0001","hot_5_103_0.008"):
            continue
        w=t["hardware"]["components_kg"]["wiring"]
        wire=w/(w+t["hardware"]["margin_kg"])
        joint[key]=dict(extra_kg=t["hardware"]["margin_kg"],wire_factor=wire,conditions={})
        for weather,r in t["conditions"].items():
            jobs.append(((key,weather),parameters(Layout(**t["layout"]),r,proto,wire_factor=wire)))
    for (key,weather),val in paths(jobs,dt=.625,spacing=.625).items():
        joint[key]["conditions"][weather]=val
        print("joint",key,weather,val["planned_s"])
    save("dependency",diagnostics=output,joint=joint,seconds=time.perf_counter()-begin)


def costs(q,base):
    return {k:float((q[k]-base[k])/e.H_LOITER) for k in ("linear_J","quadratic_J")}


def local_record():
    e.configure()
    rated=read("rated")
    d=rated["trials"]["candidate"]
    h=d["hardware"]
    x=Layout(**d["layout"])
    center=d["conditions"]["envelope"]
    c=read("conduction")
    motor=read("drive")
    yaw=read("yaw")
    extra=read("dependency")
    t=motor["trials"]["reference_5_104_0.0001"]
    m0=t["conditions"]["envelope"]
    y=replace(x,yaw_offset=-5.5)
    offset=e.loads(y,h,"envelope",sections=96,hover_points=rated["hover_used"])
    base=e.loads(x,h,"envelope",sections=96,hover_points=rated["hover_used"])
    vals=[]
    def entry(key,mechanism,forecast,time_s,spare,torque,q,baseline,elapsed,evidence,reason,reopen):
        pen=costs(q,baseline)
        gain=time_s-1515.
        vals.append(dict(id=key,level="conditional simulation",incumbent="R0",parent="R0",stage="local",
                  mechanism=mechanism,forecast=forecast,envelope_s=time_s,vs_R0_s=gain,vs_H_s=time_s-1025,
                  vs_centered_unpriced_s=time_s-1535,mass_margin_kg=spare,peak_margin_Nm=torque,
                  delta_l1_s=pen["linear_J"],delta_l2_s=pen["quadratic_J"],seconds_allowance=10.,
                  model_risk="Conditional assumptions, no physical error bound",wall_s=elapsed,
                  verdict="NO_MATERIAL_GAIN",counts=True,evidence=evidence,reason=reason,reopen=reopen))
    entry("R1","Paid conductor cross-section","Could the modeled wire drop yield 45 s?",c["cases"]["candidate"]["all_slack"]["planned_s"],
          0.,center["torque_margin_Nm"],center,center,c["seconds"],"endurance_conduction.json",
          "35 g buys no extra reported time. Double copper exceeds mass. Zero drop alone is a diagnostic.",
          "Lower resistance at equal installed mass or a much shorter protected harness.")
    entry("R2","Drive and protected series count","Free mass for two series steps and at least 45 s",
          m0["time"]["planned_s"],t["hardware"]["margin_kg"],m0["torque_margin_Nm"],m0,center,
          motor["seconds"]+extra["seconds"],["endurance_drive.json","endurance_dependency.json"],
          "Maximum count 104. Even the interval relaxation with extra copper yields 1520 s in the pack loss screen.",
          "A blade that cuts hover torque and rated power, or a substantiated different drive law.")
    entry("R3","Heading bias under fixed uncertainty","Find a common yaw that buys 45 s across loiter and divert",
          yaw["offsets"]["-5.5"]["time"]["planned_s"],h["margin_kg"],offset["torque_margin_Nm"],offset,base,
          yaw["seconds"],["endurance_yaw.json","endurance_headings.npz"],
          "Centered yaw simultaneously attains both wake minima. Bias for diversion increases loiter work.",
          "Change tier phase or wake geometry. Preserve heading and skew ranges.")
    save("ledger",incumbent="R0",attempts=vals)
    for v in vals:
        print(v["id"],v["vs_R0_s"],v["delta_l1_s"],v["delta_l2_s"],v["wall_s"])

def floor_ablation():
    """Diagnostic only. Disable the controller floor while preserving cell-side limits."""
    start=time.perf_counter()
    d=read("rated")["trials"]["candidate"]
    x=Layout(**d["layout"])
    proto=e.configure()
    jobs=[]
    for weather,q in d["conditions"].items():
        z=parameters(x,q,proto)
        for tag,volts in [("stock",2.88),("absolute_bus_only",290.88/104),("no_bus_floor",0.)]:
            p=z.copy()
            p[:,7]=volts
            jobs.append(((weather,tag),p))
        p=z.copy()
        p[ps.NAMES.index("pack out"),7]=0.
        jobs.append(((weather,"no_outage_floor"),p))
        for packs in [6,7,8,10,20]:
            p=z.copy()
            p[ps.NAMES.index("pack out"),14:17]*=.8/(1-1/packs)
            jobs.append(((weather,f"loss_of_1_in_{packs}_same_cells_no_mass"),p))
    rows={}
    for (weather,tag),r in paths(jobs,dt=.625,spacing=.625).items():
        print(weather,tag,r["planned_s"],r["limiting_case"],r["limit"])
        rows.setdefault(weather,{})[tag]=r
    save("voltage",diagnostic_only=rows,seconds=time.perf_counter()-start)

def topology():
    """Full-string isolation. Count complete strings and keep both bus floors."""
    start=time.perf_counter()
    proto=e.configure()
    d=read("rated")["trials"]["candidate"]
    x=Layout(**d["layout"])
    hw=d["hardware"]
    base=hw["kg"]-hw["components_kg"]["battery"]
    entries=[]
    jobs=[]
    for p in range(5,9):
        for ns in range(84,108):
            y=replace(x,packs=p,series=ns)
            b=e.battery(p,ns)
            kg=base+b["kg"]
            row=dict(packs=p,series=ns,kg=kg,spare=280.-kg,min_V=b["min_V"],
                     charged_V=b["full_V"],pack_kg=b["kg"],retained_cells=(p-1)*ns,
                     eligible=bool(kg<=280.),conditions={})
            entries.append(row)
            if p>6 or (kg>280. and ns not in (84,85,86,87,88,101,104,105,106)):
                continue
            for weather,q in d["conditions"].items():
                jobs.append(((len(entries)-1,weather),parameters(y,q,proto)))
    for (idx,w),t in paths(jobs,dt=1.25,spacing=5.).items():
        entries[idx]["conditions"][w]=dict(s=t["planned_s"],limit=t["limit"],case=t["limiting_case"])
    for p in range(5,9):
        group=[r for r in entries if r["packs"]==p]
        feasible=[r for r in group if r["eligible"]]
        print(p,"min mass",group[0]["kg"],"max s",feasible[-1]["series"] if feasible else None)
        for r in group:
            if r["series"] in ([101,104,105,106] if p==5 else [84,86,88,101]) and r["conditions"]:
                print(r["series"],round(r["spare"],3),[q["s"] for q in r["conditions"].values()])
    save("topology",stock_104_fixed_kg=base,rows=entries,seconds=time.perf_counter()-start)

FOIL="FX 63-137 (C)"
RADIUS=a.D/2
TARGET=1.01*280*m.G/e.N


def span_name(foil,pitch,twist,taper,bend=0.,curve=0.,collective=0.):
    return "span/"+",".join(f"{k:.12g}" for k in (pitch,twist,taper,bend,curve,collective))+"/"+foil


@lru_cache(None)
def polar_array(foil,state):
    pieces=[]
    for re,(alpha,cl,cd) in a.sections(foil,state):
        assert np.all(np.diff(alpha)>=0.)
        pieces.append(np.r_[re,len(alpha),alpha[cl.argmax()],alpha,cl,cd])
    assert len(pieces)>1
    return np.ascontiguousarray(np.concatenate(pieces),dtype=float)


def rotor(foil,state,rows,mode,n,threads=6):
    lib=engine()
    polars=polar_array(foil,state)
    z=np.ascontiguousarray(np.atleast_2d(rows),dtype=float)
    assert z.shape[1]==14 and n%2==0 and n>=4 and np.isfinite(z).all()
    out=np.full((len(z),10),np.nan)
    def run(sl):
        lib.rotor(len(z[sl]),len(polars),polars,mode,n,z[sl],out[sl])
    if threads==1 or len(z)<6:
        run(slice(None))
    else:
        idx=np.linspace(0,len(z),min(len(z),threads*3)+1,dtype=int)
        with ThreadPoolExecutor(threads) as pool:
            list(pool.map(run,[slice(i,j) for i,j in zip(idx,idx[1:])]))
    if not np.isfinite(out).all():
        raise ArithmeticError("Invalid rotor calculation")
    return out


def shaft_row(x,*,rpm=None,isolated=False):
    b=e.tested_blade(x)
    ref=x.tip*HOT_FACTOR if rpm is None else rpm*np.pi/30*RADIUS
    return np.array([ps.HOT,b["target_N"],RADIUS,0. if isolated else b["axial_m_s"],0.,
                     b["points"]["isolated"]["chord_m"],b["twist"],b["taper"],b.get("bend",0.),
                     b.get("curve",0.),*e.UNCOVERED[x.cross],ref,b["pitch75"]])


def flight_row(x,wake,i,j):
    z=shaft_row(x)
    cd,d,_,_=e.ASSUMPTIONS[x.body]
    rho,v=e.WEATHER[i],e.DUTY[i,j]
    drag=.5*rho*v*v*cd
    weight=280*m.G*(1+d)
    need=np.hypot(weight,drag)
    z[0]=rho
    z[1]=need/e.N
    z[3]=am.inflow(need*wake[i,j]/(2*rho*a.AREA),v)+v*drag/need
    z[4]=v*weight/need
    z[12]=x.tip*np.sqrt(ps.COOL/rho)
    z[13]+=e.tested_blade(x).get("collective",0.)
    return z


def rotor_check():
    e.configure()
    start=time.perf_counter()
    data=read("rated")
    d=data["trials"]["candidate"]
    x=Layout(**d["layout"])
    b=e.tested_blade(x)
    foil=FOIL
    results={}
    for mode,key,n in [(1,"isolated",96),(2,"clean",96),(2,"tripped",96),(2,"clean",6144),(2,"tripped",6144)]:
        row=shaft_row(x,isolated=mode==1)
        out=rotor(foil,"clean" if mode==1 else key,row,mode,n)[0]
        rpm=out[5]/RADIUS*30/np.pi
        print(key,n,"T,W,frac,rpm,pitch",out[[0,1,3,5,6,8]],rpm,flush=True)
        if mode==2:
            alt=check.coupled_station(x,key,n,rpm)
            assert alt["valid"] and not out[8] and not out[3]
            np.testing.assert_allclose([alt["shaft_W"],alt["thrust_N"]],out[[1,0]],atol=1.e-5)
        else:
            assert abs(b["pitch75"]-out[6])<.002
        results[key+str(n)]=out
    for regime in e.MEASURES:
        w=np.array(d["conditions"][regime]["wake"])
        for n in [24,96]:
            r=e.cross_trim(x,regime,n=n)
            for pt in r["points"]:
                i=e.WEATHER.index(pt["rho"])
                j=list(e.DUTY[i]).index(pt["v"])
                row=flight_row(x,w,i,j)
                out=rotor(foil,pt["state"],row,4,n)[0]
                rpm=out[5]/RADIUS*30/np.pi
                np.testing.assert_allclose([pt["total_N"],pt["profile_W"],pt["rpm"],1.-pt["covered"]],
                                            [out[0],out[2],rpm,out[3]],rtol=1.e-9,atol=1.e-8)
                results[str((regime,pt["state"],i,j,n))]=out
        print(regime,"cross-check passed",flush=True)
    save("rotor_validation",observations=results,seconds=time.perf_counter()-start)

def record_attempt(key,stage,mechanism,parent,forecast,incumbent,trial,wall,reason,evidence,reopen,
                   *,verdict="NO_MATERIAL_GAIN",advance=False,counts=True,extra=None):
    prev=read("ledger")
    reference="R0" if key in ("R4","R5") else prev["incumbent"]
    item=dict(id=key,level="conditional simulation",incumbent=reference,parent=parent,stage=stage,
              mechanism=mechanism,forecast=forecast,reason=reason,evidence=evidence,reopen=reopen,
              seconds_allowance=10.,model_risk="No independent physical observations or model-form error bound",
              wall_s=wall,verdict=verdict,counts=bool(counts and not advance),reset=advance,
              mass_margin_kg=trial["hardware"]["margin_kg"])
    for weather in e.MEASURES:
        if weather not in trial["conditions"]:
            continue
        q=trial["conditions"][weather]
        base=incumbent["conditions"][weather]
        t=min(e.case_seconds(q).values())
        pen=costs(q,base)
        delta=t-min(e.case_seconds(base).values())
        item[weather]=dict(seconds=t,gain_s=delta,vs_H_s=t-(1035 if weather=="nominal" else 1025),
                  vs_unpriced_centered_s=t-(1570 if weather=="nominal" else 1535),
                  peak_margin_Nm=q["torque_margin_Nm"],delta_l1_s=pen["linear_J"],delta_l2_s=pen["quadratic_J"],
                  stressed_gain_s=delta-sum(max(2*p,.5*p) for p in pen.values()),defects=q.get("defects",{}))
    if extra is not None:
        item["diagnostic"]=extra
    rows=prev["attempts"]
    if any(v["id"]==key for v in rows):
        raise ValueError("Attempt already recorded")
    rows.append(item)
    save("ledger",incumbent=key if advance else prev["incumbent"],attempts=rows)


def record_reset():
    paired=read("pair_1")
    high=read("recheck")
    trials=paired["trials"]
    now=trials["candidate"]
    before=trials["incumbent"]
    assert all(q["last"]["passed"] and not q["next"]["passed"]
               and not q["defects"] and abs(max(q["differences_s"].values(),key=abs))<=5
               for d in (now,before) for q in d["conditions"].values())
    assert all(r["status"]=="SHORTLIST" for r in now["vs_incumbent"].values())
    assert all(all(p["valid"] and abs(p["delta_W"])<.001 for p in case["hover"]) and
               all(not p["problems"] and p["section_error"]<.01 for p in case["forward"].values())
               for case in read("independent_blade_1")["results"].values())
    assert all(v["hardware"]["kg"]<=280 for v in (now,before))
    record_attempt("R4","interaction","Forward collective, charged actuation","R0",
       "Gain 45 s in both settings including mechanism cost",before,high["trials"]["collective0"],
       read("schedule")["seconds"]+float(np.load(OUT/"endurance_tune_collective.npz")["seconds"]),
       "Optimized 1 kg case gained 30/60 s, insufficient nominal. An unpaid mechanism is not evidence.",
       ["endurance_schedule.json","endurance_recheck.json"],"Known lighter pitch mechanism and failure controls.",
       verdict="INCONCLUSIVE_AFTER_RETEST",counts=False)
    record_attempt("R5","interaction","Quadratic fixed chord and twist plus tier phase and matched drive","R0",
       "Better than 3% loiter or 2% all-leg reduction without reducing safety allowances",before,now,
       paired["seconds"]+high["seconds"]+read("candidates")["seconds"]+read("independent_blade_1")["seconds"],
       "Strict paired improvement, including all individual case checks. Prices stable. Reset pending final review.",
       ["endurance_recheck.json","endurance_pair_1.json","endurance_independent_blade_1.json"],
       "Updated baseline or new data on installed mass, wake, losses or duty.",advance=True,
       verdict="INDEPENDENT_SIMULATION_GAIN",extra={"search_wall_excluded":True})

def latest_local():
    base=read("pair_1")["trials"]["candidate"]
    for key,name,pick,concept,forecast,reason,reopen in [
           ("R6","height","42","Stagger hub heights and pay for geometry","Recover at least 45 s by clearing aft wakes",
            "Best changed grade lost 25 s, with one series step lost. No lighter hardware credit for small gaps.",
            "Different frame load path, documented clearance, lower parasitic area."),
           ("R7","allocation","balanced","Redistribute circulation at minimum induced work",
            "Buy 45 s loiter and diversion time by load transfer",
            "Even ignoring positivity, loading, moments and redistribution costs gives 25 s adverse.",
            "Co-design the blade or layout, prove individual shaft load and yaw trim."),
           ("R8","rematch","104_0.0001","Match gear, motor and all extra conductor to new blade",
            "Fund two more series increments or equivalent voltage margin",
            "Upper 104 cells, near-zero torque margin buys 5 s. Relaxing phase choices does not change the screen.",
            "Lower transmission mass at same peak qualification or lower shaft torque.")]:
        doc=read(name)
        record_attempt(key,"local",concept,"R5",forecast,base,doc["trials"][pick],doc["seconds"],reason,
                       "endurance_"+name+".json",reopen)
