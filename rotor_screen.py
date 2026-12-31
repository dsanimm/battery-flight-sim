"""Matched physical blade, drive and protected string screens. Finalists use endurance.py."""
from dataclasses import asdict, replace
from functools import lru_cache
import json
import math
import time

import numpy as np

import endurance_search as s
from endurance_search import e, a, m, ps, am, pack, OUT, Layout, RADIUS, TARGET, HOT_FACTOR, FOIL

N=e.N
STATES=("clean","tripped")
FEATURES=("phase","tip","loading","twist","taper","bend","curve","collective","gear")
COUNT=np.arange(84,108)


def bank(**axes):
    default=dict(phase=26.25,tip=123.,loading=.11,twist=14.,taper=.60,bend=0.,curve=0.,collective=0.,gear=8.)
    if set(axes)-set(FEATURES):
        raise ValueError(axes.keys())
    return np.stack(np.broadcast_arrays(*[np.atleast_1d(axes.get(k,v)).astype(float) for k,v in default.items()]),axis=1)


@lru_cache(None)
def phase_data(phase,exact):
    geom=a.geometry_budget(phase)
    k=max(float(a.interaction(phase,t)) for t in ("area","contracted"))
    vin=(k-1/k)*np.sqrt(TARGET/(2*a.DISC*ps.HOT))
    if exact:
        env=e.flow("stretch",phase,0.,"envelope")
    else:
        angles,skew=np.meshgrid(np.linspace(-15.,15.,31)-phase/2,np.linspace(1.35,1.65,4))
        xyz=a.positions(phase,angles.ravel())
        rows=[]
        for rho,v in zip(e.WEATHER,e.DUTY):
            blend,field=a.airloads(xyz,.4,.01,rho,v,skew.reshape(-1,1),n=24)
            rows.append((1.-blend[0])*k*k+blend[0]*field.max(0))
        env=np.array(rows)
    nominal=e.flow("stretch",phase,0.,"nominal")
    return vin,geom["right_angle_fork_extra_kg"],np.stack([nominal,env])


def phases(angles,exact=False):
    un,ix=np.unique(angles,return_inverse=True)
    z=[phase_data(p,exact) for p in un]
    return tuple(np.array(col)[ix] for col in zip(*z))


def solve_hoist(foil,rows,n=48,pitch=None):
    phi,tip,load,tw,ta,be,cu,_,_=rows.T
    vin,_,_=phases(phi)
    chord=TARGET*np.pi*RADIUS/(3*ps.COOL*a.DISC*tip**2*load)
    # The quadratic shape conserves area. Reject negative chord even at the edge.
    z=np.clip(-.5*ta/np.where(cu!=0,cu,1),-.375,.375)
    positive=1.-.375*abs(ta)+cu*(.375**2-.046875)>0
    positive &= 1.+ta*z+cu*(z*z-.046875)>0
    if not positive.all():
        raise ValueError("Chord must stay positive")
    specs=np.column_stack(np.broadcast_arrays(ps.HOT,TARGET,RADIUS,0.,0.,chord,tw,ta,be,cu,-.25,.08,
                                               tip*HOT_FACTOR,0. if pitch is None else pitch))
    iso=s.rotor(foil,"clean",specs,1 if pitch is None else 0,n)
    specs[:,13]=iso[:,6]
    specs[:,3]=vin
    points=[iso]+[s.rotor(foil,state,specs,2,n) for state in STATES]
    obs=np.stack(points,axis=1)
    ok=(obs[:,:,3]==0.)&(obs[:,:,8]==0.)&(np.abs(obs[:,:,0]-TARGET)<.01)
    return dict(observations=obs,specs=specs,valid=ok.all(1),states=ok)


def moving(foil,rows,specs,wake,regime,i,n,fast=True,covered="debit",cda=.4,forces=None):
    """Same profile floor and first crossing as the dense Python quadrature.
    Independent adverse maxima for speed and drag, shared manufactured geometry.
    """
    rho,v=e.WEATHER[i],e.DUTY[i]
    phi,tip,load,tw,ta,be,cu,delta,_=rows.T
    w=wake[:,regime,i]
    ref=tip*np.sqrt(ps.COOL/rho)
    z=ps.Design(tip=ref,loading=load,cda=np.broadcast_to(cda,tip.shape),profile=.008,induced=1.08,
                download=.01,wake=w.T)
    parts,_,_=ps.aero(z,rho,v[:,None])
    out=[]
    for j in (1,2):
        drag=.5*rho*v[j]**2*cda
        weight=N*TARGET
        if forces is not None:
            weight,drag=forces[:,i,j].T
        need=np.hypot(weight,drag)
        if forces is not None:
            # The rotor still uses the same chord and dimensional profile polar.
            # Scale the thrust coefficient in both profile floors to actual lift.
            slow=m.slowing(ref,load,weight/(2*rho*a.AREA),v[j],drag/weight)
            u=ref*slow
            vi=am.inflow(need*w[:,j]/(2*rho*a.AREA),v[j])
            parts[0,j]=1.10*1.08*need*vi
            parts[1,j]=1.10*need*u*.008*m._drag(load/slow**2)/m._drag(.09)*(1.+4.65*(v[j]/u)**2)/(8.*load/slow**2)
            parts[2,j]=1.10*drag*v[j]
        r=specs.copy()
        r[:,0]=rho
        r[:,1]=need/N
        r[:,3]=am.inflow(need*w[:,j]/(2*rho*a.AREA),v[j])+v[j]*drag/need
        r[:,4]=v[j]*weight/need
        r[:,10:12]=e.UNCOVERED[covered]
        r[:,12]=ref
        r[:,13]+=delta
        vals=[]
        for name in STATES[:1+regime]:
            q=s.rotor(foil,name,r,5 if fast else 4,n)
            speed=q[:,5]
            load_now=load*(ref/speed)**2
            floor=need/N*speed*.008*m._drag(load_now)/m._drag(.09)*(1.+4.65*(v[j]/speed)**2)/(8.*load_now)
            work=np.maximum(parts[1,j],1.1*N*np.maximum(q[:,2],floor))
            shaft=parts[0,j]+work+parts[2,j]
            bad=(q[:,0]<need/N-1.e-8)|(q[:,0]>need/N*1.01)|(q[:,8]>0.)
            vals.append(np.column_stack([shaft,speed/RADIUS,bad,q[:,3],q[:,7],work]))
        out.append(np.maximum.reduce(vals))
    return np.stack(out,axis=1)


def hover_sizing(rows,observations,*,hot=False):
    """Return arrays in kg, W and Nm. Rating is fixed before any flight scenario."""
    phase,tip,load,_,_,_,_,_,gear=rows.T
    _,fork,we=phases(phase)
    peak=m.THRUST_MARGIN
    w=tip/RADIUS
    blade_scale=(1.01/1.05*(ps.D["vtip"]/tip)**2*.09/load)**.9959*(tip/ps.D["vtip"])**.6682
    blades=ps.MASS["rotor"]*np.maximum(1.,blade_scale)
    rough=observations[:,1:]
    ref=ps.Design(tip=tip,loading=load,cda=np.full_like(tip,.4),profile=.008,induced=1.08,
                  download=.01,wake=we[:,1,0,0][None,:])
    p=ps.aero(ref,ps.COOL,np.zeros((1,1)))[0].sum(0)[0]/N*peak**1.5
    observed=rough[:,:,1]*peak**1.5/HOT_FACTOR
    speed_ratio=rough[:,:,5]/(tip[:,None]*HOT_FACTOR)
    rating=np.maximum(p,(observed/np.minimum(1.,speed_ratio)).max(1))
    rpm=w*np.sqrt(peak)*30/np.pi
    gear_equiv=np.maximum(rating**.78137,(observed**.78137*speed_ratio**(-.70787)).max(1))
    if hot:
        rating=rating*HOT_FACTOR
        gear_equiv=gear_equiv*HOT_FACTOR**.78137
    gears=np.where(gear>1,N*.87*.4536*95.7634*gear_equiv/745.7**.78137*(gear*rpm)**.09899/rpm**.80686,0.)
    friction=np.where(gear>1,.03*rating/w,0.)
    torque=(rough[:,:,1]*RADIUS/rough[:,:,5]).max(1)*peak+friction
    fixed=(sum(ps.MASS[k] for k in ("pilot","body","systems","parachute","booms"))+
           fork+1.+blades+N*1.1*1.2+gears)
    return dict(blades=blades,gears=gears,rating=rating,friction=friction,torque=torque,base=fixed)


def drive(rows,hoist,fwd,*,hot=False,kit=0.,kg=None,series=None,reserve=.005,margin=.025):
    d=hover_sizing(rows,hoist,hot=hot)
    gear=rows[:,-1]
    h=hoist[:,1:]
    torque=np.maximum(d["torque"],np.max(fwd[:,:,0]/(N*fwd[:,:,1])*m.THRUST_MARGIN,axis=1)+d["friction"])
    if kg is None:
        kg=np.ceil(s.min_motor(torque,gear)*1000.)/1000.+reserve
    total=d["base"]+N*1.1*kg+kit
    weights=np.array([e.battery(5,ns)["kg"] for ns in COUNT])
    if series is None:
        series=np.maximum(84,83+np.searchsorted(weights,280.-margin-total,side="right"))
    kg_all=total+weights[series-84]
    hover_rate=gear[:,None]*h[:,:,5]/RADIUS
    each=h[:,:,1]+d["friction"][:,None]*h[:,:,5]/RADIUS
    dc=each+6.5*(each/hover_rate)**2/kg[:,None]**(5/3)+.5*kg[:,None]*hover_rate
    top=h[np.arange(len(h)),dc.argmax(1)]
    shaft=np.column_stack([top[:,1]*N,fwd[:,:,0]])
    omega=np.column_stack([top[:,5]/RADIUS,fwd[:,:,1]])
    rate=gear[:,None]*omega
    loss=N*d["friction"][:,None]*omega
    copper=6.5*(shaft+loss)**2/(N*kg[:,None]**(5/3)*rate**2)
    iron=N*.5*kg[:,None]*rate
    power=shaft+loss+iron+copper
    cap=gear*kg*m.TORQUE_NM_KG[1]*np.minimum(1.,(kg/m.SMALL_KG)**(1/3))
    return dict(**d,kg=kg,kg_all=kg_all,series=series,margin=280.-kg_all,torque_margin=cap-torque,
                shaft=shaft,omega=omega,gear_loss=loss,cu=copper,fe=iron,power=power,failed=(fwd[:,:,2]>0).any(1))


def check_drive():
    e.configure()
    rated=s.read("rated")
    d=rated["trials"]["candidate"]
    x=Layout(**d["layout"])
    rows=bank()
    _,_,w=phases(rows[:,0],True)
    t=solve_hoist(FOIL,rows,n=6144,pitch=e.tested_blade(x)["pitch75"])
    f=moving(FOIL,rows,t["specs"],w,1,0,96,False)
    # The legacy pitch was set at 96 stations. The isolated reference
    # at the original speed loses 0.283 N under refinement. It is not the
    # installed datum. Check its original trim and both actual loaded roots.
    assert solve_hoist(FOIL,rows,n=96,pitch=e.tested_blade(x)["pitch75"])["valid"].all()
    assert t["states"][:,1:].all() and abs(t["observations"][0,0,0]-TARGET)<.3
    y=drive(rows,t["observations"],f,kg=np.array([x.motor]),series=np.array([104]))
    q=e.loads(x,d["hardware"],"envelope",sections=96,hover_points=rated["hover_used"])
    print("rating",y["rating"][0],"mass",y["kg_all"][0],"power",y["power"],q["hot_W"],"Nm",y["torque_margin"])
    np.testing.assert_allclose(y["kg_all"][0],d["hardware"]["kg"],atol=.00001)
    np.testing.assert_allclose(y["power"][0],q["hot_W"],atol=.002)
    np.testing.assert_allclose(y["torque_margin"][0],q["torque_margin_Nm"],atol=.00001)

def pack_screen(power,series,proto):
    """Necessary adverse outage test, matched full hot power, 1.25 s development only."""
    from concurrent.futures import ThreadPoolExecutor
    lib=s.engine()
    nt,ns,cal=s.table()
    tab=np.empty((len(power),18))
    for p in np.unique(series):
        ix=series==p
        t=s.parameters(Layout(series=int(p)),dict(hot_W=np.ones(3),mild_W=np.ones(3),fault_W=np.ones(2)),proto)
        tab[ix]=t[ps.NAMES.index("pack out")]
    assert (tab[:,17]==1).all()
    h,l,d=power.T
    tab[:,12:17]=(np.column_stack([h/5,l/5,h/4,d/4,1.10*h/4])+500./np.array([5,5,4,4,4]))/series[:,None]
    out=np.zeros((len(tab),5))
    def group(block):
        for j in block:
            lib.flight(nt,ns,cal,tab[j],1.25,5.,1,out[j])
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(group,np.array_split(np.arange(len(tab)),30)))
    if (out[:,0]<-100).any() or not np.isfinite(out).all():
        raise ValueError("Invalid branch screen")
    return np.maximum(out[:,0]-5.,0.)

def schedule():
    """Cost inversion for changing collective between hover and the two high-speed legs."""
    proto=e.configure()
    start=time.perf_counter()
    data=s.read("rated")["trials"]["candidate"]
    x=Layout(**data["layout"])
    delta=np.linspace(-2.,7.,91)
    rows=bank(collective=delta)
    _,_,w=phases(rows[:,0],True)
    single=solve_hoist(FOIL,bank(),6144,e.tested_blade(x)["pitch75"])
    obs=np.repeat(single["observations"],len(rows),0)
    specs=np.repeat(single["specs"],len(rows),0)
    results={}
    for i,key in enumerate(e.MEASURES):
        f=moving(FOIL,rows,specs,w,i,0,48,False)
        h=obs.copy()
        if not i:
            h[:,2]=h[:,1]
        fixed=np.full(len(rows),x.motor)
        for kg in (0.,.25,.50,1.,1.5,2.,3.):
            # Restore the larger of the two hover gear requirements in both flight conditions.
            q=drive(rows,obs,f,kg=fixed,kit=kg,margin=.0)
            z=q["power"]
            if not i:
                z[:,0]=data["conditions"][key]["hot_W"][0]
            able=~q["failed"]&(q["torque_margin"]>=0)&(q["margin"]>=0)
            t=pack_screen(z,q["series"],proto)
            results.setdefault(str(kg),{})[key]=dict(s=t,power=z,margin_Nm=q["torque_margin"],kg=q["kg_all"],
                        series=q["series"],within=able,unknown_weight=f[:,:,4],rpm=f[:,:,1]*30/np.pi)
    for kg,case in results.items():
        y=case["envelope"]
        allow=case["nominal"]["within"] & y["within"]
        key=np.where(allow,np.minimum(y["s"]-1515,case["nominal"]["s"]-1620),-1.e9)
        j=int(key.argmax())
        print(kg,"delta",delta[j],"raw min",key[j],"nom/adv",case["nominal"]["s"][j],y["s"][j],
               "ns",y["series"][j],"power",y["power"][j]+500,"nm",y["margin_Nm"][j],flush=True)
    s.save("schedule",extra_collective_deg=delta,incremental_total_kit_kg=results,
           caveat="Inverse requirements only. No mechanism, actuator power, control transients or safety proof.",seconds=time.perf_counter()-start)

def distributed(count,variant,seed):
    """Quasi-random development bank. No withheld confirmation conditions."""
    from scipy.stats import qmc
    z=qmc.Sobol(d=9,seed=seed).random_base2(count).T
    phi=np.round(36*z[0])*1.25
    tip=100.+60.*z[1]
    load=.08+.03*(1.-z[2]**2)
    if variant=="extended":
        load=.11+.057*z[2]
        tip=90.+54.*z[1]
    elif variant=="old":
        load=np.full_like(load,.11)
        tip=112.+25.*z[1]
    elif variant=="active":
        tip=114.+27.*z[1]
    elif variant!="ordinary":
        raise ValueError(variant)
    return bank(phase=phi,tip=tip,loading=load,twist=5.+23.*z[3],taper=-.25+1.6*z[4],
                bend=(z[5]-.5)*58 if variant!="old" else 0.,curve=(z[6]-.5)*5 if variant!="old" else 0.,
                collective=1.+4.*z[7] if variant=="active" else 0.,gear=np.where(z[8]>.17,8.,5.+3.*z[8]/.17))


def examine(rows,foil,proto,*,nh=48,nf=12,exact=False,kit=0.,reserve=.007,margin=.025,hot=False,verbose=False):
    """Adverse power screen with a necessary pack-out test, never a complete mission."""
    initial=len(rows)
    ct=TARGET/(ps.COOL*a.DISC*rows[:,1]**2)
    rows=rows[ct<=m.CT_MAX]
    if not len(rows):
        return {}
    hover=solve_hoist(foil,rows,n=nh)
    h=hover["observations"]
    ok=hover["valid"]
    pre=hover_sizing(rows,h,hot=hot)
    weight=pre["base"]+1.1*N*(s.min_motor(pre["torque"],rows[:,-1])+reserve)+kit
    ok &= weight+e.battery(5,96)["kg"]<=280.
    if verbose:
        print(initial,len(rows),hover["valid"].sum(),ok.sum(),flush=True)
    if not ok.any():
        return {}
    h=h[ok]
    specs=hover["specs"][ok]
    rows=rows[ok]
    _,_,wake=phases(rows[:,0],exact)
    f=moving(foil,rows,specs,wake,1,0,nf,not exact)
    d=drive(rows,h,f,hot=hot,kit=kit,reserve=reserve,margin=margin)
    use=(~d["failed"])&(d["torque_margin"]>=-1.e-7)&(d["margin"]>=0.)
    if not use.any():
        return {}
    gain=pack_screen(d["power"][use],d["series"][use],proto)
    # Smooth cost to distinguish ties on the five-second screen.
    linear=np.array([.015,.067,.010])
    gross=d["power"][use]+500.
    smooth=1515.-(gross-np.array([37910,23515,24949]))@linear+23.*(d["series"][use]-104)
    return dict(inputs=rows[use],observation=h[use],angles=specs[use,13],travel=f[use],wake=wake[use],
                times=gain,smooth=smooth,foil=np.full(len(gain),foil),
                **{k:v[use] for k,v in d.items()})


def collect(parts):
    useful=[v for v in parts if v]
    return {k:np.concatenate([d[k] for d in useful]) for k in useful[0]} if useful else {}


def subset(d,ix):
    return {k:v[ix] for k,v in d.items()}


def rank(d,n=3,label="all"):
    if not d:
        print(label,"no survivors",flush=True)
        return
    ix=np.lexsort((d["smooth"],d["times"]))[::-1]
    print(label,len(ix),"best",d["times"][ix[0]],"over 1555",sum(d["times"]>=1555),flush=True)
    for j in ix[:n]:
        print(d["foil"][j],np.round(d["inputs"][j],4),d["series"][j],
            np.round(d["power"][j]+500.,1),"spare, torque",round(d["margin"][j],3),round(d["torque_margin"][j],2),
            "s",d["times"][j],flush=True)


def screen(variant="ordinary",count=11,seed=21703):
    start=time.perf_counter()
    proto=e.configure()
    bank_rows=distributed(count,variant,seed)
    names=list(json.loads(a.POLARS.read_text(encoding="utf8"))["airfoils"])
    batches=[]
    for foil in names:
        z=examine(bank_rows,foil,proto,kit=1. if variant=="active" else 0.)
        rank(z,1,foil)
        if z:
            batches.append(z)
        print("elapsed",round(time.perf_counter()-start,2),flush=True)
    d=collect(batches)
    if not d:
        raise ValueError("No viable blades")
    np.savez_compressed(OUT/("endurance_"+variant+".npz"),**d,seconds=time.perf_counter()-start,
                        inputs_per_foil=len(bank_rows),seed=seed)
    rank(d)

def read_bank(name):
    with np.load(OUT/("endurance_"+name+".npz"),allow_pickle=False) as z:
        return {k:z[k] for k in z if z[k].ndim>0}


def select(rows,count=12):
    """Keep each foil and useful mass & power alternatives, not just the time leader."""
    indices=[]
    for foil in np.unique(rows["foil"]):
        j=np.flatnonzero(rows["foil"]==foil)
        indices.extend(j[np.lexsort((rows["smooth"][j],rows["times"][j]))[::-1][:count]])
        for vec in (rows["times"]+np.minimum(1.,rows["margin"])*30.,
                    -rows["power"][:,1],-rows["power"][:,0]):
            indices.extend(j[np.argsort(vec[j])[-max(1,count//3):]])
    return subset(rows,np.unique(indices))


def refine(names,count=12):
    proto=e.configure()
    start=time.perf_counter()
    for name in names:
        d=select(read_bank(name),count=count)
        batches=[]
        for foil in np.unique(d["foil"]):
            inputs=d["inputs"][d["foil"]==foil]
            z=examine(inputs,foil,proto,nh=512,nf=36,kit=1. if name=="active" else 0.)
            if z:
                batches.append(z)
        table=collect(batches)
        if not table:
            print(name,"no valid rows")
            continue
        rank(table,3,name)
        np.savez_compressed(OUT/("endurance_"+name+"_refined.npz"),**table,seconds=time.perf_counter()-start)


def real_layout(d,j,*,kit=0.):
    phi,tip,load,tw,ta,be,cu,delta,g=d["inputs"][j]
    blade=s.span_name(str(d["foil"][j]),d["angles"][j],tw,ta,be,cu,delta)
    return Layout(phase=float(phi),tip=float(tip),loading=float(load),ratio=float(g),motor=float(d["kg"][j]),
                  series=int(d["series"][j]),kit=1.+kit,blade=blade,cross="debit")


def first(d):
    return int(np.lexsort((d["smooth"],d["times"]))[-1])

def tune(name="taper",seed=84735,rounds=6,n=512):
    """Localized mutation of force distributions. No weather holdout is read."""
    rng=np.random.default_rng(seed)
    proto=e.configure()
    start=time.perf_counter()
    hot=name=="hot"
    active=name=="collective"
    foil=FOIL
    if name=="alternative":
        foil="SH3055"
    stems=["active"] if active else ["old_refined","ordinary_refined","extended_refined"]
    ref=collect([read_bank(stem) for stem in stems])
    ix=np.flatnonzero(ref["foil"]==foil)
    bank0=ref["inputs"][ix[np.argsort(-ref["times"][ix])[:35]]]
    all_z=[]
    for it in range(rounds):
        init=bank0[rng.integers(0,len(bank0),n)]
        sigma=np.array([3.,4.,.009,3.,.33,9.,.85,.75,.50])*(1.-.75*it/rounds)
        trial=init+sigma*rng.normal(size=(n,9))
        trial[:,0]=np.round(np.clip(trial[:,0],0,45)*(.8 if it<2 else 2.))/ (.8 if it<2 else 2.)
        trial[:,1]=np.clip(trial[:,1],96.,157.)
        trial[:,2]=np.clip(trial[:,2],.08,.155 if name=="broader" else .11)
        if not active and name!="broader":
            trial[:n//2,2]=.11
        trial[:,3]=np.clip(trial[:,3],0.,28.)
        trial[:,4]=np.clip(trial[:,4],0.,2.3)
        trial[:,5]=np.clip(trial[:,5],-45.,55.)
        trial[:,6]=np.clip(trial[:,6],-4.,4.)
        trial[:,7]=np.clip(trial[:,7],.5,6.) if active else 0.
        trial[:,8]=np.clip(trial[:,8],5.,8.)
        trial[:3*n//4,8]=8.
        if name=="taper":
            trial[:,5:7]=0.
        # Keep a finite end chord throughout the active span.
        z=np.linspace(-.375,.375,41)
        plan=1.+trial[:,4,None]*z+trial[:,6,None]*(z*z-.046875)
        trial=trial[plan.min(1)>.16]
        z=examine(trial,foil,proto,kit=1. if active else 0.,hot=hot,
                  nh=64 if it<rounds-2 else 144,nf=16,reserve=.006,margin=.040)
        if not z:
            continue
        all_z.append(z)
        table=collect(all_z)
        ix=np.lexsort((table["smooth"],table["times"]))[::-1]
        save=np.argsort(-table["times"]-np.minimum(table["margin"],.6)*40.)[:12]
        picks=list(ix[:22])+list(save)
        for ns in [101,102,103,104,105]:
            q=ix[table["series"][ix]==ns]
            picks.extend(q[:3])
        bank0=table["inputs"][picks]
        print(name,it,len(z["inputs"]),z["times"].max(),round(time.perf_counter()-start,1),flush=True)
    if not all_z:
        raise ValueError(name)
    raw=collect(all_z)
    best=select(raw,60)
    ranked=examine(best["inputs"],foil,proto,kit=1. if active else 0.,hot=hot,
                   nh=1024,nf=48,reserve=.006,margin=.04)
    rank(ranked,2,name)
    if ranked:
        np.savez_compressed(OUT/("endurance_tune_"+name+".npz"),**ranked,seconds=time.perf_counter()-start,
                            seed=seed,unique_screened=len(np.unique(raw["inputs"],axis=0)),n=n,rounds=rounds)

def forward(x,regime,n):
    """Independent accelerated quadrature for the four forward states."""
    assert n%2==0
    w=e.flow(x.body,x.phase,x.yaw_offset,regime)
    foil=x.blade.split("/")[-1].split("|")[0]
    cd,down,profile,induced=e.ASSUMPTIONS[x.body]
    out=np.zeros((2,2))
    rate=out.copy()
    points=[]
    for i,(density,v) in enumerate(zip(e.WEATHER,e.DUTY)):
        ref=x.tip*np.sqrt(ps.COOL/density)
        base=ps.Design(tip=ref,profile=profile,induced=induced,cda=cd,download=down,wake=w[i],loading=x.loading)
        parts,_,_=ps.aero(base,density,v)
        for j in (1,2):
            z=s.flight_row(x,w,i,j)
            for state in (STATES[:1] if regime=="nominal" else STATES):
                q=s.rotor(foil,state,z,4,n)[0]
                now=x.loading*(ref/q[5])**2
                floor=z[1]*q[5]*profile*m._drag(now)/m._drag(.09)*(1.+4.65*(v[j]/q[5])**2)/(8.*now)
                extra=max(0.,N*1.1*max(q[2],floor)-parts[1,j])
                out[i,j-1]=max(out[i,j-1],extra)
                rate[i,j-1]=max(rate[i,j-1],q[5]/RADIUS)
                points.append(dict(rho=density,v=v[j],state=state,total_N=q[0],target_N=z[1],
                   residual_N=q[0]-z[1],covered=1.-q[3],covered_work_fraction=1.-q[7],
                   profile_W=q[2],floor_W=floor,extra_shaft_W=extra,rpm=q[5]/RADIUS*30/np.pi,
                   feasible=bool(0<=q[0]-z[1]<.01*z[1] and q[8]==0)))
    return dict(omega=rate,extra_W=out,points=points,valid=all(p["feasible"] for p in points),
                min_residual_N=min(p["residual_N"] for p in points))


def loaded(x,n):
    z=s.shaft_row(x)
    points={}
    for state in STATES:
        obs=s.rotor(x.blade.split("/")[-1].split("|")[0],state,z,2,n)[0]
        points[state]=dict(shaft_W=obs[1],profile_W=obs[2],rpm=obs[5]/RADIUS*30/np.pi,thrust_N=obs[0],
            n=n,valid=bool(obs[3]==0 and obs[8]==0 and abs(obs[0]-z[1])<.01),min_Re=obs[9],
            bad=int(obs[8]),uncovered_fraction=obs[3],max_residual=obs[4])
    return points


def hardware(x,points,hot=False):
    h=e.cost(x,hover_points=points)
    inc=h["components_kg"]["gears"]*(HOT_FACTOR**.78137-1.)
    h["estimated_hot_increment_kg"]=inc
    if hot:
        h["shaft_rating_W"]*=HOT_FACTOR
        h["components_kg"]["gears"]+=inc
        h["kg"]+=inc
        h["margin_kg"]-=inc
    return h


def build(x,*,sections=80,meshes=(512,3072),hot=False,regimes=e.MEASURES,independent=False):
    turns=[loaded(x,n) for n in meshes]
    points={state:max((v[state] for v in turns),key=lambda z:z["shaft_W"]) for state in STATES}
    h=hardware(x,points,hot)
    failed={}
    for by in turns:
        for state,p in by.items():
            installed=e.translate_hover(x,h,p)
            if not p["valid"]:
                failed["unresolved_"+state]=p["bad"]+p["uncovered_fraction"]
            for k in ("rated_shaft_margin_W","torque_margin_Nm"):
                if installed[k]<-1.e-5:
                    failed[k]=installed[k]
    d=dict(layout=asdict(x),hardware=h,mesh=turns,points=points,conditions={},hot_rating=hot)
    for regime in regimes:
        trim=e.cross_trim(x,regime,sections) if independent else forward(x,regime,sections)
        q=e.loads(x,h,regime,sections=sections,hover_points=points,forward=trim)
        q.update(regime=regime,forward=trim)
        q["defects"]=e.defects(x,h,q,sections=sections,forward=trim) | failed
        d["conditions"][regime]=q
    return d

def timed(trials,*,dt=1.25,spacing=5.,proto=None):
    proto=e.configure() if proto is None else proto
    todo=[((k,w),s.parameters(Layout(**d["layout"]),q,proto))
          for k,d in trials.items() for w,q in d["conditions"].items()]
    answer=s.paths(todo,dt=dt,spacing=spacing)
    for (k,w),r in answer.items():
        trials[k]["conditions"][w]["time"]=r


def finalists(names,*,each=3,sections=64):
    start=time.perf_counter()
    e.configure()
    controls=s.read("rated")["trials"]
    trials={}
    for name in names:
        d=read_bank("tune_"+name)
        j=first(d)
        top=d["times"][j]
        choices=[j]
        for score in (d["times"]+32*np.minimum(.8,d["margin"]),
                      d["times"]+np.where(d["inputs"][:,0]>=15.,30.,0.),
                      d["times"]-np.maximum(0,d["power"][:,1]-21825.)*.08):
            choices.append(int(np.argmax(score)))
        for k,ix in enumerate(dict.fromkeys(choices)):
            if k>=each:
                break
            x=real_layout(d,ix,kit=1. if name=="collective" else 0.)
            z=build(x,sections=sections,meshes=(1024,4096),hot=name=="hot")
            trials[name+str(k)]=z
        print("assembled",name,len(trials),round(time.perf_counter()-start,1),flush=True)
    timed(trials)
    group={"H":controls["H"],"centered":controls["centered"],"R0":controls["candidate"],**trials}
    e.score_batch(group,"R0")
    for k,t in trials.items():
        u=t["conditions"]
        print(k,round(t["hardware"]["margin_kg"],3),*[q["time"]["planned_s"] for q in u.values()],
             t["status"],[q["defects"] for q in u.values()],flush=True)
    s.save("candidates",trials=trials,seconds=time.perf_counter()-start,sections=sections)

def recheck(*,source="candidates",names=None,label="recheck",sections=128):
    """Dense replay of promising, near-miss and diverse candidates on development cases."""
    start=time.perf_counter()
    proto=e.configure()
    rated=s.read("rated")["trials"]
    initial=s.read(source)["trials"]
    if names is None:
        names=[k for k,t in initial.items() if t["status"]=="SHORTLIST" or k in
               ("hot0","hot2","shape1","taper0","taper2","broader3","collective0","alternative3")]
    result={}
    for name in names:
        x=Layout(**initial[name]["layout"])
        d=build(x,sections=sections,meshes=(1024,4096,12288,24576),hot=initial[name]["hot_rating"])
        result[name]=d
        print(name,round(d["hardware"]["margin_kg"],4),d["conditions"]["envelope"]["defects"],
              round(time.perf_counter()-start,1),flush=True)
    timed(result,dt=.625,spacing=2.5,proto=proto)
    trials={"H":rated["H"],"centered":rated["centered"],"R0":rated["candidate"],**result}
    e.score_batch(trials,"R0")
    for k,t in result.items():
        print(k,t["status"],[r["time"]["planned_s"] for r in t["conditions"].values()],
              [round(t["vs_R0"][w].get("stressed_gain",-1),2) for w in e.MEASURES],flush=True)
    s.save(label,trials=result,sections=sections,seconds=time.perf_counter()-start)

# Prospective deterministic comparison. Each new sequence has one frozen
# candidate, a newly specified disturbance block and a single referee query.
def evidence_files(sequence):
    root="endurance_pair_"+str(sequence)
    return (OUT/(root+".yaml"),OUT/("FREEZE-"+root+".json"),OUT/(root+".json"),OUT/(root+"_work.json"))


def freeze(sequence,source,selection,prior,seed):
    import yaml
    import subprocess
    from pathlib import Path
    e.configure()
    s.check.read_inputs()
    domain,manifest,final,work=evidence_files(sequence)
    if manifest.exists() or final.exists() or work.exists():
        raise FileExistsError("Sequence already frozen")
    ref=s.read("rated")["trials"]["candidate"]
    entry=s.read(source)["trials"][selection]
    if entry["hot_rating"] or entry["layout"]["cross"]!="debit":
        raise ValueError("Wrong comparison model")
    pack=yaml.safe_load(s.check.DOMAIN.read_text())
    pack["domain"]="sa88_fixed_pitch_"+str(sequence)
    pack["incumbent_pin"]=prior+" on complete mounted weight, all primary cases"
    layout=entry["layout"]
    pack["design_vars"]={k:[layout[k]]*2 for k in ("series","motor","ratio","tip","phase","loading")}
    pack["scale_closures"]={k:0 for k in pack["design_vars"]}
    cases={"nominal":{},"envelope":{},"offgrid":dict(flow=f"paired/{seed}/full"),
           "mild_skew":dict(flow=f"paired/{seed+1}/inner",resistance=1.047,extra_V=.013,aux=523.),
           "edge":dict(flow=f"paired/{seed+2}/edge",resistance=1.091,extra_V=.024,aux=541.),
           "bus":dict(flow=f"paired/{seed}/full",bus=315.,aux=517.,resistance=1.062)}
    before=ref["layout"] if prior=="R0" else s.read(prior)["trials"]["candidate"]["layout"]
    pack["paired_protocol"]=dict(campaign="sa88-fixed-span-"+str(sequence),finalist=selection,prior=prior,
        layouts={"H":asdict(e.ORIGINAL),"centered":asdict(e.PRIOR),"conventional":asdict(s.original_controls()["H_reinstalled"]),
                 "incumbent":before,"candidate":layout},
        source=source,regimes=cases,seed=seed,mesh=[1024,4096,12288,24576],
        forward=320,dt=.625,step_report_s=5.,tolerance_s=10.,price_cap=.045,
        needed="Strict raw and price-stressed gain above 2% after 10 s in each of nominal and envelope and no case regression after allowance. Require no case regressions on additional paired stresses. Retain 17% separately.",
        fresh="Each airflow set uses 1024 scrambled Sobol pairs. Maximum over the two overlap laws and both surface states in the specified heading range, skew 1.35 to 1.65. Primary nominal remains clean.",
        numerical="Python project solver and independent Rust midpoint, all six branches each at 5 s and new pair dense endings at .625 s. Resolve the limiting branch by continuous independent integration. Check the two primary blade calculations independently, retain higher installed loads across mesh.",
        accounting="Standard coefficients, existing heavy battery, flight cost and reserves. Reference-density gear price. Hot gear sensitivity separate. No use of favorable drive law or new physical observations.")
    domain.write_text(yaml.safe_dump(pack,sort_keys=False),encoding="utf8")
    cli=Path.home()/".agents/skills/sim-agent/scripts/sim_agent_skill.py"
    subprocess.run(["python",str(cli),"freeze","--pack",str(domain),"--adapter","rotor_screen:build_experiment",
              "--engine","simple","--seeds",str(seed),"--alpha","0.10","--budget-hours","2.0",
              "--pass-criterion",pack["paired_protocol"]["needed"],
              "--falsify-criterion","Reject on failed feasibility, regression, insufficient gain, missing result or unresolved discrepancy.",
              "--out",str(manifest)],check=True)
    f=json.loads(manifest.read_text())
    f.update(inputs=s.check.hashes(),evaluator="External deterministic NumPy and Rust comparison with a continuous limiting-branch cross-check.",**e.EVIDENCE)
    ps.save(manifest,f)
    print("Validated",validated(sequence)["campaign"])


def validated(sequence):
    from pathlib import Path
    import subprocess, yaml
    domain,manifest,_,_=evidence_files(sequence)
    cli=Path.home()/".agents/skills/sim-agent/scripts/sim_agent_skill.py"
    result=subprocess.run(["python",str(cli),"validate","--pack",str(domain),"--freeze",str(manifest)],
                          text=True,capture_output=True)
    if result.returncode or not json.loads(result.stdout)["valid"]:
        raise ValueError(result.stdout+result.stderr)
    if s.check.hashes()!=json.loads(manifest.read_text())["inputs"]:
        raise ValueError("Frozen numerical data changed")
    return yaml.safe_load(domain.read_text())["paired_protocol"]


def build_experiment(pack_spec,seed):
    if seed!=pack_spec["seed"]:
        raise ValueError(seed)
    proto=e.configure()
    flow=list(dict.fromkeys(v.get("flow",w) for w,v in pack_spec["regimes"].items()))
    designs={k:Layout(**x) for k,x in pack_spec["layouts"].items()}
    trials={}
    runs=[]
    for k,x in designs.items():
        if x.blade:
            t=build(x,sections=pack_spec["forward"],meshes=pack_spec["mesh"],regimes=flow)
        else:
            t=e.trial(x,legacy=k in e.PREVIOUS,levels=flow)
        aerodynamic=t["conditions"]
        t["conditions"]={}
        for w,args in pack_spec["regimes"].items():
            z=dict(aerodynamic[args.get("flow",w)])
            options={a:b for a,b in args.items() if a!="flow"}
            row=e.row_for(x,z,proto,**options)
            z["actual_floor_V"]=row["v_min"][0]*x.series
            z["aux_W"]=options.get("aux",500.)
            z["actual_bus_W"]=np.array(z["bus_W"])+z["aux_W"]-500.
            z["actual_duty_kWh"]=z["normal_kWh"]+(z["aux_W"]-500.)*1680/3.6e6
            z["actual_pass_17"]=bool((z["actual_bus_W"]<=a.CAP).all() and z["actual_duty_kWh"]<=a.ENERGY_CAP)
            z["power_headroom_W"]=a.CAP-z["actual_bus_W"]
            runs.append((k,w,row))
            t["conditions"][w]=z
        trials[k]=t
        print("built",k,round(t["hardware"]["kg"],5),flush=True)
    return trials,runs,designs

def paired(sequence):
    """First and only exposure to a frozen set. Cache work before long time integrations."""
    start=time.perf_counter()
    _,_,final,work=evidence_files(sequence)
    if final.exists() or work.exists():
        raise FileExistsError("Only finish the locked work already opened")
    spec=validated(sequence)
    ref=s.check.referee(spec,consume=True)
    ps.save(work,dict(**e.EVIDENCE,accounting=ref,spec=spec,step="authorized"))
    finish(sequence,spec,start)


def finish(sequence,spec=None,start=None):
    _,_,final,work=evidence_files(sequence)
    if final.exists() or not work.exists():
        raise ValueError("No pending run")
    if spec is None:
        spec=validated(sequence)
    if start is None:
        start=time.perf_counter()
    proto=e.configure()
    ledger=json.loads(work.read_text(encoding="utf8"))
    assert spec==ledger["spec"] and ledger["accounting"]["receipt"]["confirmation_budget_used"]==1
    if ledger["step"]=="authorized":
        trials,runs,designs=build_experiment(spec,spec["seed"])
        ledger.update(step="built",trials=trials)
        ps.save(work,ledger)
    trials=ledger["trials"]
    jobs=[]
    runs=[]
    for key,t in trials.items():
        x=Layout(**t["layout"])
        for name,q in t["conditions"].items():
            options={k:v for k,v in spec["regimes"][name].items() if k!="flow"}
            row=e.row_for(x,q,proto,**options)
            runs.append((key,name,row))
            opts=dict(options)
            if "extra_V" in opts:
                opts["volts"]=opts.pop("extra_V")
            jobs.append(((key,name),s.parameters(x,q,proto,**opts)))
    if ledger["step"]=="built":
        print("paired electrical checks",len(runs),flush=True)
        primary=ps.score_rows(runs,dt=spec["dt"],mark=5.)
        for k,w,row in runs:
            q=trials[k]["conditions"][w]
            q["time"]=primary[k][w]
            q["time"]["floor_after_wire_V"]=q["actual_floor_V"]
        ledger.update(step="python",project_s=time.perf_counter()-start)
        ps.save(work,ledger)
    if ledger["step"]=="python":
        rust=s.paths(jobs,dt=spec["dt"],spacing=5.)
        dense=s.paths([(k,p) for k,p in jobs if k[0] in ("incumbent","candidate")],dt=spec["dt"],spacing=spec["dt"])
        for k,w,row in runs:
            q=trials[k]["conditions"][w]
            q["independent"]=rust[k,w]
            if (k,w) in dense:
                q["dense"]=dense[k,w]
            q["differences_s"]={n:q["time"]["cases_s"][n]-q.get("dense",q["independent"])["cases_s"][n] for n in ps.NAMES}
            print(k,w,q["time"]["planned_s"],q["time"]["limiting_case"],list(q["differences_s"].values()),flush=True)
        ledger.update(step="rust",rust_s=time.perf_counter()-start)
        ps.save(work,ledger)
    if ledger["step"]=="rust":
        for k,w,row in runs:
            if k not in ("incumbent","candidate"):
                continue
            q=trials[k]["conditions"][w]
            x=Layout(**trials[k]["layout"])
            t=q["time"]
            if t["limiting_case"] in ("pack out","motor out"):
                kwargs=dict(name=t["limiting_case"],extra_w=q["aux_W"]-500.,rtol=2.e-8)
                cap=min(t["planned_s"],q["dense"]["planned_s"])
                last=s.check.independent_fork(x,q,row,cap,**kwargs)
                if not last["passed"]:
                    cap-=5.
                    last=s.check.independent_fork(x,q,row,cap,**kwargs)
                q["checked_s"]=cap
                q["last"]=last
                q["next"]=s.check.independent_fork(x,q,row,cap+5.,**kwargs)
                print("independent",k,w,cap,last["passed"],q["next"]["passed"],flush=True)
        ledger.update(step="continuous",continuous_s=time.perf_counter()-start)
        ps.save(work,ledger)
    # The external referee checks inclusion, never declares physical fidelity.
    s.check.referee(spec)
    ledger.update(completeness=s.check.completion_check(trials))
    e.score_batch(trials,"incumbent",tuple(spec["regimes"]))
    t=trials["candidate"]
    print("comparison",t["status"],flush=True)
    for name,z in t["vs_incumbent"].items():
        print(name,z["status"],z.get("raw_gain"),z.get("stressed_gain"),flush=True)
    ledger.update(step="paired",seconds=time.perf_counter()-start)
    ps.save(work,ledger)
    work.replace(final)

def independent_blade(sequence):
    spec=validated(sequence)
    e.configure()
    start=time.perf_counter()
    result={}
    for name in ("candidate","incumbent"):
        x=Layout(**spec["layouts"][name])
        b=e.tested_blade(x)
        checks=[]
        # Start from an RPM bracket unrelated to the first implementation.
        rpm=x.tip*HOT_FACTOR/RADIUS*30/np.pi
        for n in spec["mesh"]:
            pts=loaded(x,n)
            for state in STATES:
                def f(w):
                    return s.check.coupled_station(x,state,n,w)["thrust_N"]-b["target_N"]
                if n==max(spec["mesh"]):
                    w=s.brentq(f,rpm*.94,rpm*1.18,xtol=1.e-8)
                else:
                    w=pts[state]["rpm"]
                p=s.check.coupled_station(x,state,n,w)
                delta=p["shaft_W"]-pts[state]["shaft_W"]
                checks.append(dict(**p,delta_W=delta,delta_rpm=w-pts[state]["rpm"]))
                print(name,n,state,p["valid"],"load",round(p["shaft_W"],4),"delta",round(delta,6),flush=True)
        points={state:max((v for v in checks if v["state"]==state),key=lambda p:p["shaft_W"]) for state in STATES}
        h=hardware(x,points)
        result[name]=dict(hover=checks,hardware=h,forward={})
        for key in e.MEASURES:
            tab=forward(x,key,320)
            original=e.cross_trim(x,key,320)
            delta=max(np.max(np.abs(original[k]-tab[k])) for k in ("omega","extra_W"))
            z=e.loads(x,h,key,sections=320,hover_points=points,forward=original)
            z["regime"]=key
            result[name]["forward"][key]=dict(section_error=delta,points=original["points"],
                           bus_W=z["bus_W"],rpm=z["rpm"],power_pct=z["strict_pct"],
                           problems=e.defects(x,h,z,sections=320,forward=original))
            print("blade replay",name,key,round(delta,9),np.round(z["bus_W"],2),time.perf_counter()-start,flush=True)
        s.save("independent_blade_"+str(sequence),results=result,seconds=time.perf_counter()-start)

def hot_pair():
    """Keep the full hot rating on both sides, including the gear mass and friction."""
    proto=e.configure()
    start=time.perf_counter()
    primary=s.read("pair_1")["trials"]
    rated=s.read("rated")["trials"]
    check=s.read("recheck")["trials"]
    trials={}
    for k,orig,point,ns in [("prior102",rated["light_debit"],s.read("rated")["hover_used"],102),
                       ("R5_104",primary["candidate"],primary["candidate"]["points"],104),
                       ("R5_103",primary["candidate"],primary["candidate"]["points"],103),
                       ("R5_102",primary["candidate"],primary["candidate"]["points"],102),
                       ("hot105",check["hot0"],check["hot0"]["points"],105),
                       ("hot103",check["hot2"],check["hot2"]["points"],103)]:
        x=replace(Layout(**orig["layout"]),series=ns)
        h=hardware(x,point,hot=True)
        t=trials[k]=dict(layout=asdict(x),hardware=h,conditions={})
        for regime in e.MEASURES:
            q=s.repower(orig["conditions"][regime],x,h,ref_ratio=x.ratio)
            for state,p in point.items():
                tor=e.translate_hover(x,h,p)["torque_margin_Nm"]
                q["torque_margin_Nm"]=min(q["torque_margin_Nm"],tor)
            if h["margin_kg"]<0:
                q["defects"]["gross_kg"]=h["margin_kg"]
            if q["torque_margin_Nm"]<0:
                q["defects"]["torque"]=q["torque_margin_Nm"]
            t["conditions"][regime]=q
    timed(trials,dt=.625,spacing=.625,proto=proto)
    e.score_batch(trials,"prior102")
    jobs=[]
    for k,t in trials.items():
        x=Layout(**t["layout"])
        for w,q in t["conditions"].items():
            jobs.append((k,w,e.row_for(x,q,proto)))
    second=ps.score_rows(jobs,dt=.625,mark=5.)
    for k,t in trials.items():
        for w,q in t["conditions"].items():
            q["python"]=second[k][w]
            q["python"]["floor_after_wire_V"]=t["hardware"]["pack"]["min_V"]
            assert abs(q["python"]["planned_s"]-q["time"]["planned_s"])<=5
        print(k,round(t["hardware"]["margin_kg"],4),round(t["conditions"]["envelope"]["torque_margin_Nm"],2),
              [q["time"]["planned_s"] for q in t["conditions"].values()],t["status"],flush=True)
    s.save("hot_pair",trials=trials,seconds=time.perf_counter()-start)

def r5():
    return s.read("pair_1")["trials"]["candidate"]


def weather_geometry(x,gap,rise,cda,n=28,full=False):
    """Rigid hubs fixed to the vehicle. A heading error cannot reposition the masts."""
    gap,rise,cda=np.broadcast_arrays(*[np.atleast_1d(k).astype(float) for k in (gap,rise,cda)])
    phi=x.phase
    axis=x.yaw_offset-phi/2
    # Use one vertical installation fixed at the nominal axis, even when the airflow rotates.
    nominal=a.positions(phi,axis,gap,rise)
    i,j=a.PAIRS
    sep=nominal[:,i]-nominal[:,j]
    clearance=np.where(np.linalg.norm(sep[:,:,:2],axis=2)<1.,np.abs(sep[:,:,2]),np.inf).min(1)
    adverse=np.array(np.meshgrid(np.linspace(-15.,15.,121 if full else 13),np.linspace(1.35,1.65,13 if full else 3))).reshape(2,-1)
    outs=[]
    for regime,(offset,sk) in enumerate(((np.array([0.]),np.array([1.5])),adverse)):
        xyz=np.broadcast_to(a.positions(phi,offset+axis),(len(gap),len(sk),N,3)).copy()
        xyz[:,:,:,2]=nominal[:,None,:,2]
        k=max(float(a.interaction(phi,t)) for t in ("area","contracted")) if regime else a.interaction(phi)
        we=[]
        for rho,v in zip(e.WEATHER,e.DUTY):
            blend,field=a.airloads(xyz.reshape(-1,N,3),np.repeat(cda,len(sk)),.01,rho,v,
                                   np.tile(sk,len(gap))[:,None],n=n)
            we.append((1.-blend[0])*k*k+blend[0]*field.reshape(len(gap),len(sk),3).max(1))
        outs.append(np.stack(we,axis=1))
    return np.stack(outs,axis=1),clearance


def conditions_for_wake(base,wakes,cdas,masses,*,n=24,modes=(0,1),airdef="debit",forces=None):
    """Fixed blade and motor at revised forward inflow. Re-solve RPM, shaft, trim and battery."""
    from copy import deepcopy
    x=Layout(**base["layout"])
    spec=s.shaft_row(x)
    b=e.tested_blade(x)
    length=len(wakes)
    rows=bank(phase=np.full(length,x.phase),tip=x.tip,loading=x.loading,twist=b["twist"],taper=b["taper"],
              bend=b.get("bend",0.),curve=b.get("curve",0.),collective=b.get("collective",0.),gear=x.ratio)
    specs=np.tile(spec,(length,1))
    out=[]
    weights=np.array([e.battery(x.packs,ns)["kg"] for ns in COUNT])
    for k in range(length):
        h=deepcopy(base["hardware"])
        pieces=h["components_kg"]
        pieces["added_structure"]=masses[k]
        cap=280.-h["kg"]+pieces["battery"]-masses[k]
        ns=max(84,int(83+np.searchsorted(weights,cap,side="right")))
        y=replace(x,series=ns)
        h["pack"]=e.battery(x.packs,ns)
        pieces["battery"]=h["pack"]["kg"]
        h["kg"]=math.fsum(pieces.values())
        h["margin_kg"]=280.-h["kg"]
        out.append(dict(layout=asdict(y),hardware=h,conditions={},cd_m2=cdas[k]))
    for reg in modes:
        weather=e.MEASURES[reg]
        q=base["conditions"][weather]
        f=np.stack([moving(FOIL,rows,specs,wakes,reg,i,n,False,airdef,cda=cdas,forces=forces) for i in (0,1)],axis=1)
        for i,t in enumerate(out):
            h=t["hardware"]
            y=Layout(**t["layout"])
            shaft=np.array(q["parts_W"]["shaft"])
            speeds=np.array(q["rpm"])
            shaft[:,1:]=f[i,:,:,0]
            speeds[:,1:]=f[i,:,:,1]*x.ratio*30/np.pi
            z=s.repower(dict(rpm=speeds,parts_W=dict(shaft=shaft)),y,h,ref_ratio=x.ratio)
            z["torque_margin_Nm"]=min(z["torque_margin_Nm"],q["torque_margin_Nm"])
            z["wake"]=wakes[i,reg]
            z["uncovered"]=f[i,:,:,3:5]
            if (f[i,:,:,2]>0.).any():
                z["defects"]["forward"]=1.
            if h["margin_kg"]<0.:
                z["defects"]["gross_kg"]=h["margin_kg"]
            t["conditions"][weather]=z
    return out


def screen_ending(trials,proto,key="envelope"):
    return pack_screen(np.stack([t["conditions"][key]["hot_W"] for t in trials]),
                       np.array([t["layout"]["series"] for t in trials]),proto)


def height():
    start=time.perf_counter()
    proto=e.configure()
    base=r5()
    x=Layout(**base["layout"])
    gaps=np.r_[np.arange(.15,.301,.01),np.arange(.32,.521,.02),.6,.75]
    rise=np.r_[np.arange(-.30,-.049,.05),np.arange(-.04,.041,.01),np.arange(.05,.301,.05)]
    levels=np.array([(round(g,4),round(v,4)) for g in gaps for v in rise
                     if g>=.25-1.e-9 or abs(v)<.0001])
    def batch(ix,exact=False):
        gap,rise=levels[ix].T
        drag=.40+m.RAISED_DRAG*a.D*(2*np.maximum(0,gap-a.GAP)+np.abs(rise))
        cost=m.BOOM_KG_NM[1]*280*m.G*m.THRUST_MARGIN*(np.maximum(0,gap-a.GAP)+np.abs(rise))*RADIUS
        w,clear=weather_geometry(x,gap,rise,drag,n=64 if exact else 24,full=exact)
        trials=conditions_for_wake(base,w,drag,cost,n=96 if exact else 16,modes=(0,1) if exact else (1,))
        for t,g,v,cf in zip(trials,gap,rise,clear):
            t["geometry"]=dict(gap_D=g,rise_D=v,min_cross_tier_separation_D=cf)
            if cf<a.GAP-1.e-9:
                for q in t["conditions"].values():
                    q["defects"]["clearance_D"]=cf-a.GAP
        return trials
    grid=batch(np.arange(len(levels)))
    ok=np.array([not t["conditions"]["envelope"]["defects"] for t in grid])
    control=int(np.flatnonzero(np.all(np.isclose(levels,[a.GAP,0.]),axis=1))[0])
    t=screen_ending(grid,proto)
    adv=np.where(ok,t,-np.inf)
    adv[control]=-np.inf
    choices=np.unique([control,np.argmax(t),np.argmax(adv),
             np.argmax(np.where((levels[:,0]>.25)&(levels[:,1]==0),adv,-np.inf)),
             np.argmax(np.where((levels[:,1]!=0.),adv,-np.inf))])
    print(len(grid),sum(ok),t[control],np.max(adv),np.max(t),levels[choices],flush=True)
    finalists=dict(zip(map(str,choices),batch(choices,True)))
    timed(finalists,dt=.625,spacing=2.5)
    for k,row in finalists.items():
        q=row["conditions"]["envelope"]
        print(k,row["geometry"],row["layout"]["series"],q["defects"],[p["time"]["planned_s"] for p in row["conditions"].values()])
    s.save("height",trials=finalists,grid=levels,legal=ok,screened_adverse_s=t,control=control,seconds=time.perf_counter()-start)

def redistribute(phase,*,full=True):
    """Two exact relaxations of the induced-work subproblem.

    The far field is a reciprocal quadratic form in the circulation of each
    rotor. First relax power limits, speed, all moments and even positivity.
    Then add the actual horizontal moment and linear yaw constraints. This
    is not a bound on effects outside ideal induced flow.
    """
    signs=np.array([1 if ch=="+" else -1 for ch in a.COUNTER])
    W=N*TARGET
    axis=-phase/2
    output=np.zeros((3,2,2,3))
    details=[]
    for regime in (0,1):
        offset,sk=np.meshgrid(np.linspace(-15.,15.,121 if full else 13) if regime else [0.],
                       np.linspace(1.35,1.65,13 if full else 3) if regime else [1.5])
        xyz=a.positions(phase,offset.ravel()+axis)
        k=max(float(a.interaction(phase,t)) for t in ("area","contracted")) if regime else a.interaction(phase)
        output[:,regime,:,0]=k*k
        basis=np.stack([np.ones(N),*a.positions(phase,axis)[:,:2].T,signs],axis=1)
        p,r=a.PAIRS
        dx,dy,dz=np.moveaxis(xyz[:,p]-xyz[:,r],-1,0)
        for i,(rho,speeds) in enumerate(zip(e.WEATHER,e.DUTY)):
            for j,v in enumerate(speeds[1:],1):
                vi=am.inflow(W/(2*rho*a.AREA),v)
                slope=sk.ravel()*vi/v+.5*rho*v**2*.4/W
                blend=v*v/(v*v+vi**2)
                F=np.broadcast_to(np.eye(N),(len(xyz),N,N)).copy()
                for low in range(0,len(xyz),64):
                    idx=slice(low,low+64)
                    F[idx,p,r]=F[idx,r,p]=a.influence(dy[idx],dz[idx]-dx[idx]*slope[idx,None],n=64 if full else 24)
                eigen=np.linalg.eigvalsh(F).min()
                if not eigen>0:
                    raise ValueError(("Non-convex wake",eigen))
                uniform=F.sum((1,2))/N
                output[0,regime,i,j]=(1-blend)*k*k+blend*uniform.max()
                for slot,b in enumerate([basis[:,:1],basis],1):
                    right=np.zeros((len(F),b.shape[1],1))
                    right[:,0]=N
                    U=np.linalg.solve(F,np.broadcast_to(b,(len(F),*b.shape)))
                    lam=np.linalg.solve(b.T@U,right)
                    weight=(U@lam)[:,:,0]
                    work=(weight[:,None,:]@F@weight[:,:,None])[:,0,0]/N
                    residual=np.max(abs(weight@b-right[:,:,0]))
                    assert residual<1.e-8
                    assert np.allclose(lam[:,0,0],work)
                    assert np.all(work<=uniform+1.e-10)
                    output[slot,regime,i,j]=(1-blend)*k*k+blend*work.max()
                    pick=work.argmax()
                    details.append(dict(method="sum" if slot==1 else "linear_trim",weather=e.MEASURES[regime],
                          v=v,peak_eigenvalue_lower=eigen,peak_uniform=uniform.max(),best_max=work.max(),
                          worst_weights=weight[pick],peak=max(weight.ravel()),minimum=min(weight.ravel()),
                          rpm_unpriced=True,max_residual=residual,yaw=offset.ravel()[pick],skew=sk.ravel()[pick]))
    return output,details


def allocation():
    start=time.perf_counter()
    e.configure()
    base=r5()
    x=Layout(**base["layout"])
    w,detail=redistribute(x.phase)
    for i,weather in enumerate(e.MEASURES):
        np.testing.assert_allclose(w[0,i],base["conditions"][weather]["wake"],atol=5.e-10)
    trials=dict(zip(("equal","sum_only","balanced"),conditions_for_wake(base,w,np.full(3,.4),np.zeros(3),n=128)))
    for trial in trials.values():
        for weather,q in trial["conditions"].items():
            q["fault_W"]=np.array(base["conditions"][weather]["fault_W"])
            q.update(am.metrics(q,a.REFERENCE))
    timed(trials,dt=.625,spacing=.625)
    for k,t in trials.items():
        q=t["conditions"]
        print(k,np.round(q["envelope"]["wake"][0],6),np.round(q["envelope"]["bus_W"],2),
              [v["time"]["planned_s"] for v in q.values()])
    s.save("allocation",trials=trials,detail=detail,seconds=time.perf_counter()-start,
          scope="Ideal access to instantaneous inflow and no electrical penalty for unequal loads. Lost motor unchanged in the claim. Bound applies only to the induced term in the stated model.")

def rematch():
    """Test a single motor, reduction, harness and cell count on the new rotor."""
    start=time.perf_counter()
    proto=e.configure()
    base=r5()
    base["conditions"]={k:base["conditions"][k] for k in e.MEASURES}
    x=Layout(**base["layout"])
    rows=s.drive_intervals(base,base["points"],step=.005)
    jobs=[]
    for i,r in enumerate(rows):
        y=replace(x,packs=r["packs"],series=r["series"])
        for key,watts in r["relaxed_W"].items():
            u=dict(hot_W=watts,mild_W=watts,fault_W=watts[[0,2]])
            jobs.append(((i,key),s.parameters(y,u,proto,wire_factor=r["wire_factor"])))
    for (i,key),out in s.paths(jobs,quick=True).items():
        rows[i][key]=out["cases_s"]["pack out"]
    trials={}
    jobs=[]
    for i,r in enumerate(sorted(rows,key=lambda v:v["envelope"],reverse=True)[:3]):
        for margin in (.0001,.006):
            y=replace(x,series=r["series"],packs=r["packs"],motor=r["min_kg"]+margin,ratio=r["best_ratio"])
            h=hardware(y,base["points"])
            if h["margin_kg"]<0:
                continue
            extra=h["margin_kg"]
            wire=h["components_kg"]["wiring"]
            scale=wire/(wire+extra)
            h["components_kg"]["wiring"]+=extra
            h.update(margin_kg=0.,kg=280.)
            tag=f"{y.series}_{margin}"
            t=trials[tag]=dict(hardware=h,layout=asdict(y),wire=scale,extra_copper_kg=extra,conditions={})
            for w,q in base["conditions"].items():
                z=e.loads(y,h,w,sections=320,hover_points=base["points"],
                         forward={k:np.array(q["forward"][k]) for k in ("omega","extra_W")})
                z["regime"]=w
                z["defects"]=e.defects(y,h,z,forward=q["forward"])
                t["conditions"][w]=z
                jobs.append(((tag,w),s.parameters(y,z,proto,wire_factor=scale)))
    for (tag,w),val in s.paths(jobs,dt=.625,spacing=.625).items():
        trials[tag]["conditions"][w]["time"]=val
    for name,v in trials.items():
        z=v["conditions"]["envelope"]
        print(name,"wire",round(v["wire"],3),"Nm",round(z["torque_margin_Nm"],4),z["defects"],
              [q["time"]["planned_s"] for q in v["conditions"].values()])
    print("ideal pack-out",[(r["series"],r["nominal"],r["envelope"]) for r in rows[-3:]])
    s.save("rematch",relaxed=rows,trials=trials,seconds=time.perf_counter()-start)

def transfer():
    """Joint relaxation of R7 & R8, with no loss debit for unequal torques."""
    start=time.perf_counter()
    proto=e.configure()
    trials={}
    runs=[]
    for name in ("sum_only","balanced"):
        import copy
        d=copy.deepcopy(s.read("allocation")["trials"][name])
        d["points"]=r5()["points"]
        relaxed=s.drive_intervals(d,d["points"],step=.005)
        for row in relaxed:
            y=replace(Layout(**d["layout"]),series=row["series"],packs=row["packs"])
            for w,z in row["relaxed_W"].items():
                par=s.parameters(y,dict(hot_W=z,mild_W=z,fault_W=z[[0,2]]),proto,wire_factor=row["wire_factor"])
                runs.append(((name,y.series,w),par))
        trials[name]=relaxed
    vals=s.paths(runs,quick=True)
    for name,rows in trials.items():
        for row in rows:
            row["pack_loss_s"]={w:vals[name,row["series"],w]["cases_s"]["pack out"] for w in e.MEASURES}
        print(name,[row["pack_loss_s"] for row in rows[-3:]])
    s.save("transfer",profiles=trials,seconds=time.perf_counter()-start)


def support_wake(x,forces,full=False):
    """Rediscover the slopes for each loaded plan, under fixed attitude errors."""
    array=np.zeros((len(forces),2,2,3))
    for reg in range(2):
        k=max(float(a.interaction(x.phase,t)) for t in ("area","contracted")) if reg else a.interaction(x.phase)
        array[:,reg,:,0]=k*k
        offset,sk=np.meshgrid(np.linspace(-15,15,121 if full else 13) if reg else [0.],
                           np.linspace(1.35,1.65,13 if full else 3) if reg else [1.5])
        xy=a.positions(x.phase,offset.ravel()+x.yaw_offset-x.phase/2)
        for i,(rho,v) in enumerate(zip(e.WEATHER,e.DUTY)):
            weight,drag=np.moveaxis(forces[:,i,1:],-1,0)
            vi=am.inflow(weight/(2*rho*a.AREA),v[1:])
            slopes=(sk.ravel()[None,:,None]*vi[:,None,:]/v[1:]+(drag/weight)[:,None,:]).reshape(-1,2)
            far=a.far_field(np.tile(xy,(len(forces),1,1)),slopes,n=64 if full else 24)
            field=far.reshape(len(forces),len(xy),2).max(1)
            blend=v[1:]**2/(v[1:]**2+vi**2)
            array[:,reg,i,1:]=(1.-blend)*k*k+blend*field
    return array


def shared_wake_W(x,lift,weight,span,rho,v,slope,height=-.15):
    """Mutual induced power of an elliptic wing at the centre and the eight rotors.

    Far-wake (Munk) form, the same elliptic wakes as aero_study.influence. The two halves of
    the interaction are equal, hence the factor two. Height is in rotor diameters, lower tier at 0.
    """
    th=(np.arange(400)+.5)*np.pi/400
    share=np.sin(th)**2/(np.sin(th)**2).sum()
    y=.5*span/a.D*np.cos(th)
    total=0.
    for px,py,pz in a.positions(x.phase,x.yaw_offset-x.phase/2).reshape(-1,3):
        q=(y-py)+1j*(abs(pz-height-px*slope)+1e-6)
        total+=np.real(1-q/(np.sqrt(q-.5)*np.sqrt(q+.5)))@share
    return 2*lift*weight/N/(2*rho*a.DISC*v)*total


def supports(params,*,full=False,mutual=True,height=-.15,hover_push=0.):
    """Fixed speed duty. The installed pitch remains fixed on all rotors.

    Each param is area, span, lift coefficient, profile CD, fraction of
    nominal lift supported, equivalent drag credit, and net installed mass.
    The resulting cases ignore lift-surface downwash in hover unless a later
    structural and wash calculation supports it. Keep them as requirements.
    """
    x=Layout(**r5()["layout"])
    area,span,cl,cd,eta,credit,weight=np.asarray(params).T
    forces=np.empty((len(area),2,3,2))
    for i,(rho,v) in enumerate(zip(e.WEATHER,e.DUTY)):
        q=.5*rho*v**2
        L=eta[:,None]*np.minimum(q,.5*ps.HOT*e.DUTY[0,1]**2)*(area*cl)[:,None]
        D=q*(.40-credit+area*cd)[:,None]+L**2/(np.where(q>0,q,1.)*np.pi*.8*span[:,None]**2)
        T=(280*m.G-L)*1.01
        if mutual:
            for k in np.flatnonzero(area):
                for j in (1,2):
                    slope=1.5*am.inflow(T[k,j]/(2*rho*a.AREA),v[j])/v[j]+D[k,j]/T[k,j]
                    D[k,j]+=shared_wake_W(x,L[k,j],T[k,j],span[k],rho,v[j],slope,height)/v[j]
        forces[:,i,:,0]=T
        forces[:,i,:,1]=D
    wakes=support_wake(x,forces,full=full)
    base=r5()
    for q in base["conditions"].values():
        # Rotor wash pushing down on the member, as extra hover thrust. No heavier motor or gear is charged for it.
        for row,speed in zip(q["parts_W"]["shaft"],q["rpm"]):
            row[0]*=(1.+hover_push)**1.5
            speed[0]*=(1.+hover_push)**.5
    trials=conditions_for_wake(base,wakes,.40-credit,weight,n=80 if full else 24,forces=forces)
    for p,t in zip(params,trials):
        t["support"]=dict(zip(("area_m2","span_m","CL","profile_CD","effectiveness","delta_cdA","net_kg"),p))
    return trials


def brace():
    start=time.perf_counter()
    proto=e.configure()
    base=r5()
    span=2*a.RING
    boom=base["hardware"]["components_kg"]["booms"]
    # The two lateral booms represent half of boom mass. Only their
    # replacement earns a credit. The clamp, fork and kit remain.
    params=[(0.,span,0.,0.,0.,0.,0.)]
    for ar in [10.,9.,8.,7.,6.,5.,4.,3.]:
        area=span**2/ar
        cost=.5*m.wing_kg(280.,span,2*area)-.5*boom
        for eta in [1.,.75,.50,.25]:
            for drag in [.014,.025]:
                params.append((area,span,.9,drag,eta,0.,cost))
        params.append((area,span,.9,0.,1.,.05,0.))
    b=supports(params,mutual=False)  # historical screen. practical() repeats it with the shared wake.
    t=np.stack([screen_ending(b,proto,w) for w in e.MEASURES],axis=1)
    group={}
    for eta in [1.,.75,.5,.25]:
        for cd in [.014,.025,0.]:
            indices=[j for j,p in enumerate(params) if p[3]==cd and p[4]==eta]
            if not indices:
                continue
            g=max(indices,key=lambda ix:min(t[ix]-[1670.,1585.]))
            group[f"{eta}_{cd}"]=g
            print("eta",eta,"cd",cd,"S",round(params[g][0],3),"kg",round(params[g][-1],3),t[g],flush=True)
    ids=[0]+list(dict.fromkeys(group.values()))
    deep=dict(zip(map(str,ids),supports([params[j] for j in ids],full=True,mutual=False)))
    timed(deep,dt=.625,spacing=2.5)
    for key,z in deep.items():
        print(key,z["layout"]["series"],[v["time"]["planned_s"] for v in z["conditions"].values()],
              z["conditions"]["envelope"]["defects"],flush=True)
    s.save("brace",trials=deep,selected=group,grid=params,screen_s=t,seconds=time.perf_counter()-start,
           scope="Optimistic no-hover-penalty structural replacement. Require rotor interaction, trim moment and washed area tests before any design credit.")


def loiter_at(hot,mild):
    """Change the loiter speeds only. Diversion stays at 30 and 28 m/s, so the reach in three minutes is kept."""
    a.DUTY[0,1],a.DUTY[1,1]=hot,mild
    for f in (e.flow,e._trim_curve,e.tested_blade,phase_data):
        f.cache_clear()


def _practical_part(part,sections=128):
    proto=e.configure()
    base=Layout(**r5()["layout"])
    pick=replace(base,motor=.66,series=102)
    group={}
    if part=="wing":
        span,boom=2*a.RING,r5()["hardware"]["components_kg"]["booms"]
        area=span**2/4
        kg=.5*m.wing_kg(280.,span,2*area)-.5*boom
        P=[(0.,span,0.,0.,0.,0.,0.),(area,span,.9,.014,1.,0.,kg)]
        group=dict(zip(("19/omitted/none","19/omitted/full"),supports(P,mutual=False)))
        group["19/shared/full"]=supports(P[1:])[0]
        loiter_at(21,20)
        group["21/none"]=supports(P[:1])[0]
        for height in (-.15,-.40):
            for push in (0.,.05,.10):
                group[f"21/height{height}/push{push}"]=supports(P[1:],height=height,hover_push=push)[0]
        timed(group,proto=proto)
    elif part in ("speed","ladder"):
        if part=="speed":
            for v in (19,20,21,22,23):
                loiter_at(v,v-1)
                group[str(v)]=build(base,sections=sections)
        else:
            loiter_at(21,20)
            for ns in (103,102,101,100,99):
                group[str(ns)]=build(replace(pick,series=ns),sections=sections,hot=True)
        timed(group,dt=.625,proto=proto)
        t=group["21" if part=="speed" else "102"]
        rows=[("x",w,e.row_for(Layout(**t["layout"]),q,proto)) for w,q in t["conditions"].items()]
        second=ps.score_rows(rows,dt=1.25,mark=5.)["x"]
        for w,q in t["conditions"].items():
            q["second_solver_cases_s"]=second[w]["cases_s"]
        if part=="ladder":
            floor=[]
            for ns,t in group.items():
                z=s.parameters(Layout(**t["layout"]),t["conditions"]["envelope"],proto)
                z[:,7]=np.maximum(2.88,pack.V_BUS_MIN/int(ns))
                floor.append((ns,z))
            for ns,v in s.paths(floor,dt=.625).items():
                group[ns]["envelope_at_280V_floor_s"]=v["planned_s"]
    else:
        stock=e.ASSUMPTIONS["stretch"]
        cd,dl,pr,ind=stock
        changes=dict(as_assumed=(stock,{},{}),drag_060=((.60,dl,pr,ind),{},{}),drag_050=((.50,dl,pr,ind),{},{}),
            wash_5pct=((cd,.05,pr,ind),{},{}),wash_2pct=((cd,.02,pr,ind),{},{}),forward_induced_115=((cd,dl,pr,1.15),{},{}),
            hover_plus5=(stock,{},{}),gear_loss_45=(stock,dict(friction=.045),{}),iron_plus20=(stock,dict(fe=.6),{}),
            copper_85=(stock,dict(cu=8.5),{}),cell_r_plus10=(stock,{},dict(resistance=1.1)),
            accessories_750=(stock,{},dict(aux=750.)),floor_plus27mV=(stock,{},dict(volts=.027)),
            mid_airframe=((.48,.02,.010,1.15),{},{}))
        jobs=[]
        for k,(air,lay,cell) in changes.items():
            e.ASSUMPTIONS["stretch"]=air
            loiter_at(21,20)
            # Loading rises with thrust, so the chord of the blade already built stays the same.
            y=replace(pick,loading=pick.loading*(1.+air[1])/(1.+dl),**lay)
            t=build(y,sections=64,meshes=(512,),hot=True,regimes=("envelope",))
            q=t["conditions"]["envelope"]
            if k=="hover_plus5":
                for key in ("hot_W","mild_W","fault_W"):
                    q[key]=np.array(q[key])*np.r_[1.05,np.ones(len(q[key])-1)]
            group[k]=dict(defects=q["defects"],spare_kg=t["hardware"]["margin_kg"],
                          chord_m=e.tested_blade(y)["points"]["isolated"]["chord_m"],target_N=e.tested_blade(y)["target_N"])
            jobs.append((k,s.parameters(y,q,proto,**cell)))
        for k,v in s.paths(jobs).items():
            group[k].update(adverse_s=v["planned_s"],limiting=v["limiting_case"])
    return group


def practical():
    """Own best loiter speed, corrected brace, cell-count ladder with real margins, and what each assumption is worth.

    One fresh process a part, because each changes module-wide duty speeds or assumptions."""
    from concurrent.futures import ProcessPoolExecutor
    start=time.perf_counter()
    s.engine()
    parts=("wing","speed","ladder","worth")
    with ProcessPoolExecutor(4) as pool:
        out=dict(zip(parts,pool.map(_practical_part,parts)))
    for name in parts[:3]:
        for k,t in out[name].items():
            q=t["conditions"]
            print(name,k,"spare",round(t["hardware"]["margin_kg"],3),[v["time"]["planned_s"] for v in q.values()],
                  t.get("envelope_at_280V_floor_s",""),[v["defects"] for v in q.values()])
    for t in (out["speed"]["21"],out["ladder"]["102"]):
        print("second solver difference s",[max(abs(q["second_solver_cases_s"][c]-q["time"]["cases_s"][c]) for c in ps.NAMES)
                                            for q in t["conditions"].values()])
    for k,v in out["worth"].items():
        print(k,v["adverse_s"],v["adverse_s"]-out["worth"]["as_assumed"]["adverse_s"],"%.2f N %.5f m"%(v["target_N"],v["chord_m"]),v["defects"])
    s.save("practical",**out,seconds=time.perf_counter()-start)
