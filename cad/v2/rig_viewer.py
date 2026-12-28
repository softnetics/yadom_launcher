"""Bake the spike 3.1 rig v35 (cad/v2/spike_helix.py) into one self-contained, animated three.js page.

Parts are baked once in their own frames and moved with the rig's kinematics (design D11c): the solenoid
pushes a tapered round from the rail into the grab, the wheels carry it through the nip, slide carriage A
opens by the round's diameter on its Ø6 rods, both coaxial springs compress, and the readout gives the gap,
the slide travel, the spring length and the squeeze. Skew 0/15/20/25 deg tilts the carriers.
Output: cad/v2/out/rig_viewer.html and rig_viewer_embed.html (three.js loads from a CDN).
"""
import base64
import json
import math
import os
import sys
import tempfile

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "cad-bench", "scripts"))
sys.path.insert(0, HERE)
import brep as B  # noqa: E402
import spike_helix as S  # noqa: E402
from purchased import ROUND, DOWEL_4  # noqa: E402
import wheel as W  # noqa: E402
import tyre_coupon as TC  # noqa: E402


def pack(shape):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "m.stl")
        B._export_stl(shape, p, tolerance=0.05, angular_tolerance=0.2)
        m = trimesh.load(p)
    return base64.b64encode(m.triangles.astype(np.float32).reshape(-1).tobytes()).decode()


def seat_pin(theta):
    g = S.G
    r = [rr for rr, angles in g["rows"].items() if theta in angles][0]
    x, z = S._polar(r, g["pin_phi"] - theta)
    y0 = g["ear_y"][1] - g["pin_depth"]
    return B.Pos(x, y0 + DOWEL_4["len_out"] / 2, z) * B.Rot(90, 0, 0) * B.Cylinder(DOWEL_4["d"] / 2, DOWEL_4["len_out"])


def seat_bolts():
    g = S.G
    y_head = g["cheek_y"][1] - g["head_channel"]
    out = None
    for x, z in g["bolts"]:
        b = B.Pos(x, y_head - 25, z) * B.Rot(90, 0, 0) * B.Cylinder(1.5, 50)
        b += B.Pos(x, y_head + 1.5, z) * B.Rot(90, 0, 0) * B.Cylinder(2.75, 3)
        out = b if out is None else out + b
    return out


def band_sim(kc, m=0.14, ch=1.0, vmax=11.7, contact=74.0, step=0.25):
    """Slide carriage (1 DOF) as the round passes, nose first, band-near end leading.
    m x'' = Fc - (F0 + k x); Fc = kc * max(0, d(s) - gap - x); round speed from a constant-acceleration
    profile reaching vmax over the contact length (flywheel_sim). Returns lists over s = nose x (mm)."""
    f0, ks, gap = S.L["spring_f0"], S.derive()["k_tot"], S.P["c_stop"] - W.P["tyre_od"]
    a0, b0 = ROUND["band_from_end"], ROUND["band_from_end"] + ROUND["band_len"]
    dmin, dmax = ROUND["d_min"], ROUND["d_max"]

    def dia(u):
        if u < 0 or u > ROUND["len"]:
            return None
        if a0 <= u <= b0:
            return dmax
        if a0 - ch < u < a0:
            return dmin + (dmax - dmin) * (u - (a0 - ch)) / ch
        if b0 < u < b0 + ch:
            return dmax - (dmax - dmin) * (u - b0) / ch
        return dmin
    x = (dmin - gap) - (f0 + ks * (dmin - gap)) / kc
    v, s, dt = 0.0, 0.0, 2e-7
    out_s, out_x, out_f, nxt = [], [], [], 0.0
    while s < ROUND["len"] + 1:
        vr = vmax * math.sqrt((s - S.L["grab"][0]) / contact) * 1000.0
        dd = dia(s)
        fc = 0.0 if dd is None else kc * max(0.0, dd - gap - x)
        acc = (fc - (f0 + ks * x)) / m * 1000.0
        v += acc * dt
        x += v * dt
        if x < 0:
            x, v = 0.0, 0.0
        if s >= nxt:
            out_s.append(round(s, 2)); out_x.append(round(x, 3)); out_f.append(round(fc, 1)); nxt += step
        s += vr * dt
    return {"s": out_s, "x": out_x, "f": out_f}


def wheel_parts():
    """Hub D + cap on a rim of r 16 and the spoked TPU tyre D (tyre_coupon), in the motor frame like S.wheel_set().
    A spins +z (CCW from above, its contact face moving +x with the round) and gets the mirrored tyre D_L, B spins -z
    and gets D_R: the spokes trail the spin on both, keyed face up."""
    hd = W.derive(TC.hub_d_params())
    z = S.derive()["hub_z_in_motor"]
    hub = B.Pos(0, 0, z) * (TC.hub_d() + TC.cap_d().moved(B.Location((0, 0, hd["hub_h"]))))
    z0 = z + hd["tyre_z0"]
    return hub, B.Pos(0, 0, z0) * TC.tyre_d("L"), B.Pos(0, 0, z0) * TC.tyre_d("R")


def round_shape():
    """Ø15.7 body with the Ø17 band (12 wide, 21 from the leading end), along x, centred."""
    ln, a0, bl = ROUND["len"], ROUND["band_from_end"], ROUND["band_len"]
    r = B.Rot(0, 90, 0) * B.Cylinder(ROUND["d_min"] / 2, ln)
    r += B.Pos(ln / 2 - a0 - bl / 2, 0, 0) * B.Rot(0, 90, 0) * B.Cylinder(ROUND["d_max"] / 2, bl)
    r += B.Pos(ln / 2 - 4, 0, ROUND["d_min"] / 2 - 0.2) * B.Box(6, 1.5, 1.0)       # mark to see it spin
    return r


def main():
    d = S.derive()
    P = S.P
    meshes = {}

    def add(name, shape):
        meshes[name] = pack(shape)
        print("packed", name, flush=True)

    add("deck", S.deck() + S.feed_deck())
    add("frames", S.rod_frame(1) + S.rod_frame(-1))
    add("rods", S.rods())
    add("stops", S.stop_screws())
    add("rail", S.rail())
    add("sol", S.sol_cradle() + S.sol_strap())
    add("solbody", S.solenoid_dummy())
    add("saddleB", S.seat_place("B") * S.saddle(d["deck_top"]))
    add("carriage", S.carriage())
    add("lm6uu", S.lm6uu(0.0))
    add("carrier", S.carrier())
    add("bolts", seat_bolts())
    for th in S.THETAS:
        add("pin%d" % th, seat_pin(th))
    add("motor", S.motor_dummy())
    hub, tyre_a, tyre_b = wheel_parts()
    add("hub", hub)
    add("tyreA", tyre_a)
    add("tyreB", tyre_b)
    add("spring", S.spring_part(d["spring_len_stop"]))
    add("round", round_shape())
    add("plunger", B.Rot(0, 90, 0) * B.Cylinder(3.7, 12.0))
    kin = {
        "ay": d["a_y"], "by": d["b_y"], "mid": d["mid_above_base_face"], "rod_x": P["rod_x"],
        "lm_y1": d["lm_y"][1], "spring_stop": d["spring_len_stop"], "f0": S.L["spring_f0"], "k": d["k_tot"],
        "stop_gap": P["c_stop"] - W.P["tyre_od"], "dmin": ROUND["d_min"], "dmax": ROUND["d_max"], "len": ROUND["len"],
        "nose": S.L["nose_rest"], "grab": list(S.L["grab"]), "sol_face": d["sol_x"][1], "thetas": list(S.THETAS),
        "band": [ROUND["band_from_end"], ROUND["band_len"]],
        "sim": {"soft": band_sim(55.0), "stiff": band_sim(110.0)},
    }
    html = TEMPLATE.replace("/*MESHES*/", json.dumps(meshes)).replace("/*KIN*/", json.dumps(kin))
    out = os.path.join(HERE, "out", "rig_viewer.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("rig_viewer.html %.1f MB" % (os.path.getsize(out) / 1e6))
    emb = html.replace("html,body{margin:0;height:100%;background:#f4f4f2;", "body{margin:0;") \
        .replace("<div id=\"ui\">", "<div id=\"wrap\" style=\"position:relative;width:700px;height:600px;"
                 "border-radius:8px;overflow:hidden\"><div id=\"ui\">", 1) \
        .replace("</script></body>", "</script></div></body>") \
        .replace("const W0=()=>innerWidth, H0=()=>innerHeight;", "const W0=()=>700, H0=()=>600;") \
        .replace("document.body.appendChild(r.domElement)", "document.getElementById('wrap').appendChild(r.domElement)")
    with open(os.path.join(HERE, "out", "rig_viewer_embed.html"), "w", encoding="utf-8") as fh:
        fh.write(emb)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="th"><head><meta charset="utf-8"><title>Spike 3.1 rig: motion</title>
<style>
html,body{margin:0;height:100%;background:#f4f4f2;font-family:system-ui,sans-serif;color:#222}
#ui{position:absolute;top:10px;left:10px;background:#fffffff2;border-radius:8px;padding:9px 11px;
box-shadow:0 1px 4px #0002;font-size:12.5px;width:236px}
#ui h1{font-size:13.5px;margin:0 0 6px}
button{margin:2px 2px 2px 0;padding:3px 8px;border:1px solid #bbb;border-radius:5px;background:#fff;color:#222;font:inherit;cursor:pointer}
button.on{background:#222;color:#fff;border-color:#222}
.row{margin:4px 0}
#plots{position:absolute;right:10px;bottom:10px;width:430px;background:#fffffff2;border-radius:8px;padding:8px 10px 4px;
box-shadow:0 1px 4px #0002;font-size:11.5px;font-variant-numeric:tabular-nums}
#plots .ttl{display:flex;justify-content:space-between;font-weight:600;font-size:12px;margin-top:2px}
#plots .ttl span{font-weight:500;color:#555}
#plots svg text{font-size:10px;fill:#666;font-family:system-ui,sans-serif}
#tip{position:absolute;pointer-events:none;background:#fff;border:1px solid #ccc;border-radius:6px;padding:5px 7px;
font-size:11.5px;line-height:1.45;display:none;white-space:nowrap;box-shadow:0 2px 6px #0002;font-variant-numeric:tabular-nums}
#ro b{display:inline-block;width:118px;font-weight:500;color:#555}
.note{color:#777;margin-top:5px;font-size:11.5px}
</style>
<script type="importmap">{"imports":{"three":"https://unpkg.com/three@0.160.0/build/three.module.js",
"three/addons/":"https://unpkg.com/three@0.160.0/examples/jsm/"}}</script>
</head><body>
<div id="ui"><h1>แท่นทดสอบ v35 (launcher D11c)</h1>
<div class="row">มุมเอียง θ: <span id="th"></span></div>
<div class="row"><button id="play">⏸ หยุด</button> ช้า <input id="spd" type="range" min="10" max="200" value="60" style="width:90px;vertical-align:middle"> เร็ว</div>
<div class="row">มุมมอง: <span id="views"></span></div>
<div class="note">ลูก Ø15.7 มีวงหนา Ø17 กว้าง 12 ที่ 21 mm จากหัว · ล้อ B fix, carriage A บนราง Ø6 · กราฟจากโมเดล 1 DOF ที่ความเร็วจริง · slow motion · ลากเพื่อหมุน scroll เพื่อซูม</div></div>
<div id="plots"></div><div id="tip"></div>
<script type="module">
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
const M=/*MESHES*/, K=/*KIN*/;
const W0=()=>innerWidth, H0=()=>innerHeight;
const scene=new THREE.Scene(); scene.background=new THREE.Color(0xf4f4f2);
const cam=new THREE.PerspectiveCamera(32,W0()/H0(),1,5000); cam.up.set(0,0,1);
const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true}); r.setSize(W0(),H0());
r.setPixelRatio(devicePixelRatio); document.body.appendChild(r.domElement);
scene.add(new THREE.HemisphereLight(0xffffff,0x888888,1.6));
const dl=new THREE.DirectionalLight(0xffffff,1.6); dl.position.set(200,-300,400); scene.add(dl);
const ctl=new OrbitControls(cam,r.domElement); const target=new THREE.Vector3(-30,0,-15); ctl.target.copy(target);
const geo={};
for(const [k,b64] of Object.entries(M)){const a=new Float32Array(Uint8Array.from(atob(b64),c=>c.charCodeAt(0)).buffer);
 const g=new THREE.BufferGeometry(); g.setAttribute('position',new THREE.BufferAttribute(a,3)); g.computeVertexNormals(); geo[k]=g;}
const mat=(c,o=1)=>new THREE.MeshStandardMaterial({color:c,roughness:.6,metalness:.1,transparent:o<1,opacity:o,side:THREE.DoubleSide});
const mesh=(k,c,o)=>new THREE.Mesh(geo[k],mat(c,o));
const C={deck:'#8a8f98',frame:'#7a68c9',rod:'#c7ccd4',saddle:'#d27a4f',carriage:'#d27a4f',carrier:'#e2c044',bolt:'#9aa0a8',pin:'#c7ccd4',motor:'#2b2d33',wheel:'#3f9e8c',tyre:'#e07b39',rail:'#5f86b8',sol:'#6aa86a'};
scene.add(mesh('deck',C.deck)); scene.add(mesh('frames',C.frame)); scene.add(mesh('rods',C.rod)); scene.add(mesh('stops','#555'));
scene.add(mesh('rail',C.rail,.7)); scene.add(mesh('sol',C.sol)); scene.add(mesh('solbody','#444'));
scene.add(mesh('saddleB',C.saddle));
const slideG=new THREE.Group(); scene.add(slideG); slideG.add(mesh('carriage',C.carriage)); slideG.add(mesh('lm6uu','#b0b4ba'));
function seat(S,parent){const g=new THREE.Group(); g.position.set(0,S==='A'?K.ay:K.by,0); if(S==='B') g.rotation.z=Math.PI; parent.add(g);
  const tilt=new THREE.Group(); g.add(tilt); tilt.add(mesh('carrier',C.carrier)); tilt.add(mesh('bolts',C.bolt));
  const mf=new THREE.Group(); mf.position.z=-K.mid; tilt.add(mf); mf.add(mesh('motor',C.motor));
  const spin=new THREE.Group(); mf.add(spin); spin.add(mesh('hub',C.wheel)); spin.add(mesh(S==='A'?'tyreA':'tyreB',C.tyre));
  const pins={}; for(const t of K.thetas){pins[t]=mesh('pin'+t,C.pin); g.add(pins[t]);}
  return {tilt,spin,pins};}
const A=seat('A',slideG), Bs=seat('B',scene);
const springs=[1,-1].map(s=>{const m=mesh('spring','#c0392b'); scene.add(m); return {m,s};});
const rnd=mesh('round','#e8b923'); scene.add(rnd);
const plg=mesh('plunger','#bbb'); scene.add(plg);
let theta=20, playing=true, t=1.25, spinAng=0, wheelAng=0;
// slow-motion cycle (s): 0..0.6 at rest, 0.6..1.2 the solenoid pushes the nose to the grab, then the wheels carry it out
function roundX(tt,spd){const nose=K.nose, grab=K.grab[0]; if(tt<0.6) return nose-K.len/2;
  if(tt<1.2) return nose+(grab-nose)*(tt-0.6)/0.6-K.len/2; return grab+(tt-1.2)*spd-K.len/2;}
function plungerTip(tt){const rest=K.nose-K.len, push=K.grab[0]-K.nose; if(tt<0.6) return rest; if(tt<1.2) return rest+push*(tt-0.6)/0.6;
  if(tt<1.6) return rest+push; return rest+push*Math.max(0,1-(tt-1.6)/0.4);}
function dAtNip(xc){const u=xc+K.len/2; if(u<K.grab[0]||u>K.len) return null;
  return (u>=K.band[0]&&u<=K.band[0]+K.band[1])?K.dmax:K.dmin;}
function simAt(which,xc){const sm=K.sim[which], u=xc+K.len/2; if(u<sm.s[0]||u>sm.s[sm.s.length-1]) return null;
  let i=Math.min(sm.s.length-1,Math.max(0,Math.round((u-sm.s[0])/(sm.s[1]-sm.s[0])))); return {x:sm.x[i],f:sm.f[i]};}
// ---- plots: one cycle sampled from the same kinematics as the animation, cursor follows the animation
function sample(tt,spd){const xc=roundX(tt,spd), d=dAtNip(xc), a=simAt('soft',xc), b=simAt('stiff',xc);
  const dl=b===null?0:b.x;
  return {t:tt,d,dl,sh:dl/2,F:d===null?null:K.f0+K.k*Math.max(0,d-K.stop_gap),Fs:a===null||d===null?null:a.f,Fh:b===null||d===null?null:b.f,
    xs:a===null?0:a.x,xh:dl,L:K.spring_stop-dl,pl:plungerTip(tt)-(K.nose-K.len)};}
const PW=410, PH=62, PM={l:34,r:8,t:5,b:16};
const CH=[
 {key:'F',title:'แรงที่ยางกดลูก (N)',ymax:180,ticks:[0,50,100,150],lines:[{k:'Fs',c:'#257de0',n:'ยางอ่อน 55 N/mm'},{k:'Fh',c:'#f47230',n:'ยางแข็ง 110 N/mm'}],ref:{v:null,label:'สปริงอย่างเดียว'}},
 {key:'mm',title:'carriage A เปิด (mm)',ymax:7,ticks:[0,2,4,6],lines:[{k:'xs',c:'#257de0',n:'ยางอ่อน'},{k:'xh',c:'#f47230',n:'ยางแข็ง'}],ref:{v:null,label:'overtravel ที่เผื่อไว้'}},
 {key:'pl',title:'ระยะดัน solenoid (mm)',ymax:8,ticks:[0,4,8],lines:[{k:'pl',c:'#257de0',n:'plunger'}]},
];
let S_=null, T_=1, spdBuilt=-1;
function build(spd){
  T_=1.2+(40+K.len-K.grab[0])/spd;   /* until the tail is 40 mm past the nip */ S_=[]; for(let tt=0;tt<=T_;tt+=T_/400) S_.push(sample(tt,spd));
  const host=document.getElementById('plots'); host.innerHTML='';
  CH[0].ref.v=21; CH[1].ref.v=5;
  for(const c of CH){
    const x=v=>PM.l+(PW-PM.l-PM.r)*v/T_, y=v=>PM.t+(PH-PM.t-PM.b)*(1-v/c.ymax);
    const ttl=document.createElement('div'); ttl.className='ttl'; ttl.innerHTML=`${c.title}<span id="v_${c.key}"></span>`; host.appendChild(ttl);
    let h=`<svg width="${PW}" height="${PH}" data-k="${c.key}">`;
    for(const v of c.ticks) h+=`<line x1="${PM.l}" x2="${PW-PM.r}" y1="${y(v)}" y2="${y(v)}" stroke="#e4e4e4"/><text x="${PM.l-5}" y="${y(v)+3}" text-anchor="end">${v}</text>`;
    if(c.ref&&c.ref.v!=null) h+=`<line x1="${PM.l}" x2="${PW-PM.r}" y1="${y(c.ref.v)}" y2="${y(c.ref.v)}" stroke="#999" stroke-dasharray="4 3"/><text x="${PW-PM.r-2}" y="${y(c.ref.v)-3}" text-anchor="end">${c.ref.label} ${c.ref.v}</text>`;
    for(const ln of c.lines){let dd='',pen=false;
      for(const p of S_){const v=p[ln.k]; if(v===null){pen=false;continue;} dd+=(pen?'L':'M')+x(p.t).toFixed(1)+','+y(Math.min(v,c.ymax)).toFixed(1); pen=true;}
      h+=`<path d="${dd}" fill="none" stroke="${ln.c}" stroke-width="2" stroke-linejoin="round"/>`;}
    if(c.lines.length>1){let lx=PM.l+6; for(const ln of c.lines){h+=`<rect x="${lx}" y="${PM.t+2}" width="10" height="3" rx="1.5" fill="${ln.c}"/><text x="${lx+14}" y="${PM.t+7}" style="fill:#333">${ln.n}</text>`; lx+=90;}}
    h+=`<line class="cur" y1="${PM.t}" y2="${PH-PM.b}" stroke="#222" stroke-width="1"/>`;
    if(c===CH[CH.length-1]) h+=`<text x="${PM.l}" y="${PH-3}">0</text><text x="${PW-PM.r}" y="${PH-3}" text-anchor="end">เวลา (slow motion) ${T_.toFixed(1)} s</text>`;
    h+=`<rect class="hit" x="${PM.l}" y="0" width="${PW-PM.l-PM.r}" height="${PH}" fill="transparent"/></svg>`;
    const wrap=document.createElement('div'); wrap.innerHTML=h; host.appendChild(wrap);
  }
  const tip=document.getElementById('tip');
  host.querySelectorAll('.hit').forEach(r=>{
    r.addEventListener('mousemove',ev=>{const b=r.getBoundingClientRect(); const tt=Math.max(0,Math.min(T_,(ev.clientX-b.left)/b.width*T_));
      const p=sample(tt,spdBuilt); tip.style.display='block';
      tip.innerHTML=`<b>t ${tt.toFixed(2)} s</b><br>Ø ที่ nip ${p.d===null?'—':p.d.toFixed(1)+' mm'}<br>แรงยางกดลูก ${p.Fs===null?'—':p.Fs.toFixed(0)+' / '+p.Fh.toFixed(0)+' N'} (อ่อน / แข็ง)<br>ถ้า carriage ตามทัน ${p.F===null?'—':p.F.toFixed(1)+' N'}<br>carriage เปิด ${p.xs.toFixed(2)} / ${p.xh.toFixed(2)} mm · solenoid ${p.pl.toFixed(1)} mm`;
      const hb=document.getElementById('plots').getBoundingClientRect(), wb=tip.offsetParent.getBoundingClientRect();
      tip.style.left=(hb.left-wb.left-tip.offsetWidth-8)+'px'; tip.style.top=(ev.clientY-wb.top-20)+'px';});
    r.addEventListener('mouseleave',()=>{tip.style.display='none';});});
  spdBuilt=spd;
}
function cursor(tt,spd){ if(spd!==spdBuilt) build(spd);
  const xx=PM.l+(PW-PM.l-PM.r)*Math.min(tt,T_)/T_;
  document.querySelectorAll('#plots .cur').forEach(l=>{l.setAttribute('x1',xx);l.setAttribute('x2',xx);});
  const p=sample(tt,spd);
  document.getElementById('v_F').textContent=p.Fs===null?'—':p.Fs.toFixed(0)+' / '+p.Fh.toFixed(0)+' N';
  document.getElementById('v_mm').textContent=p.xs.toFixed(2)+' / '+p.xh.toFixed(2)+' mm';
  document.getElementById('v_pl').textContent=p.pl.toFixed(1)+' mm';}
function update(dt){
  const spd=+document.getElementById('spd').value;
  if(playing){t+=dt; if(roundX(t,spd)-K.len/2>160){t=0;spinAng=0;}}
  const xc=roundX(t,spd), sm=simAt('stiff',xc), delta=sm===null?0:sm.x;   /* carriage from the 1-DOF sim (stiff tyre) */
  slideG.position.y=delta;
  const tr=theta*Math.PI/180; A.tilt.rotation.y=tr; Bs.tilt.rotation.y=tr;
  for(const S of [A,Bs]) for(const th of K.thetas) S.pins[th].visible=(th===theta);
  if(playing) wheelAng+=dt*6;   /* wheels and round stop with the replay */
  A.spin.rotation.z=wheelAng; Bs.spin.rotation.z=-wheelAng;
  const L=K.spring_stop-delta;
  for(const sp of springs){sp.m.position.set(sp.s*K.rod_x,K.lm_y1+delta,0); sp.m.scale.set(1,L/K.spring_stop,1);}
  rnd.position.set(xc,0,0); if(playing && theta>0 && xc+K.len/2>0) spinAng+=dt*4*theta/20; rnd.rotation.x=spinAng;
  plg.position.set(plungerTip(t)-6,0,0);
  cursor(t,spd);
}
const th=document.getElementById('th');
for(const t0 of K.thetas){const b=document.createElement('button');b.textContent=t0+'°';b.onclick=()=>{theta=t0;sync()};b.dataset.t=t0;th.appendChild(b);}
function sync(){th.querySelectorAll('button').forEach(b=>b.classList.toggle('on',+b.dataset.t===theta));}
const pb=document.getElementById('play'); pb.onclick=()=>{playing=!playing;pb.textContent=playing?'⏸ หยุด':'▶ เล่น'};
const V={'iso':[230,-300,180],'หน้า':[420,0,20],'บน':[-30,0,520],'ข้าง':[-30,-460,10]};
const vs=document.getElementById('views');
for(const [k,v] of Object.entries(V)){const b=document.createElement('button');b.textContent=k;b.onclick=()=>{cam.position.set(...v);ctl.target.copy(target);ctl.update()};vs.appendChild(b);}
cam.position.set(...V['iso']); ctl.update(); sync();
addEventListener('resize',()=>{cam.aspect=W0()/H0();cam.updateProjectionMatrix();r.setSize(W0(),H0())});
let last=performance.now();
(function loop(now){requestAnimationFrame(loop);const dt=Math.min(0.05,((now||performance.now())-last)/1000);last=now||performance.now();
 update(dt);ctl.update();r.render(scene,cam)})();
</script></body></html>
"""

if __name__ == "__main__":
    main()
