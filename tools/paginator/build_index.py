#!/usr/bin/env python3
"""Build the database-level paginator (MCVV-PH/tools/paginator/index.html).
Self-contained offline single-file HTML with mode selector (all four tiers):
  MCVV-SPH           -> 570 formal execution list (+ fatigue sentinels)
  MCVV-SPH-pilot     -> systematic pilot-run sequence (gating)
  MCVV-RPH           -> 36 real-phantom distances (2 platform x 2 thickness x 3 dist x 3 rep)
  CatPhan504-CTP404  -> 36 ideal-cue distances (2 platform x 6 dist x 3 rep)
No coordinates / no scalar truth in any mode. RPH/CTP404 entries are normalized to the
common paginator schema (id/type/condition/condition_label/file/connect/points). Run to
(re)generate index.html."""
import os, json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
EXE = os.path.join(ROOT, "MCVV-SPH", "execution_list.json")
DRY = os.path.join(ROOT, "MCVV-SPH-pilot", "data", "pilot_sequence.json")
RPH = os.path.join(ROOT, "MCVV-RPH", "execution_list_rph.json")
CTP = os.path.join(ROOT, "CatPhan504-CTP404", "execution_list_ctp404.json")
OUT = os.path.join(HERE, "index.html")

def _load(p):
    d = json.load(open(p))
    return d if isinstance(d, list) else next(v for v in d.values() if isinstance(v, list))

def _points(n):
    return [{"n": i + 1, "label": "P" + str(i + 1), "role": ""} for i in range(n)]

def _dump(seq):
    return json.dumps(seq, ensure_ascii=False, separators=(",", ":"))

_THICK = {"T0625": "0.625 mm", "T125": "1.25 mm"}

def norm_rph(e):
    th = _THICK.get(e.get("thickness", ""), e.get("thickness", ""))
    return {"id": e["distance_id"], "type": e["type"], "platform": e["platform"],
            "batch": e["batch"], "file": e.get("file", ""), "connect": e["connect"],
            "n_points": e["n_points"], "points": _points(e["n_points"]), "condition": th,
            "condition_label": "RPH · %s · %s · %s · rep %s/3"
                               % (e["platform"], e["distance_id"], th, e.get("rep", 1)),
            "rep": e.get("rep"), "seq": e.get("seq")}

def norm_ctp(e):
    pt = "%s %gmm" % (e.get("pair_type", ""), e.get("nominal_mm", 0))
    return {"id": e["distance_id"], "type": e["type"], "platform": e["platform"],
            "batch": e["batch"], "file": "CatPhan504 CTP404 (CBCT)", "connect": e["connect"],
            "n_points": e["n_points"], "points": _points(e["n_points"]), "condition": pt,
            "condition_label": "CTP404 · %s · %s · %s · rep %s/3"
                               % (e["platform"], e["distance_id"], pt, e.get("rep", 1)),
            "rep": e.get("rep"), "seq": e.get("seq")}

def norm_pilot(e):
    e2 = dict(e)
    e2.setdefault("condition", "PILOT")
    e2.setdefault("condition_label", e.get("label", ""))
    return e2

EXEDATA = _dump(_load(EXE))
DRYDATA = _dump([norm_pilot(e) for e in _load(DRY)])
RPHDATA = _dump([norm_rph(e) for e in _load(RPH)])
CTPDATA = _dump([norm_ctp(e) for e in _load(CTP)])

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MCVV-PH Paginator</title>
<style>
  :root{--bg:#0a0e14;--fg:#f2f5f8;--dim:#7f8c9a;--accent:#3ddc97;--vertex:#ffcc4d;
        --start:#5db4ff;--sent:#ff7a7a;--line:#1c2530;--card:#121823;}
  *{box-sizing:border-box;margin:0;padding:0;}
  html,body{height:100%;}
  body{background:var(--bg);color:var(--fg);font-family:-apple-system,"Helvetica Neue",Arial,sans-serif;
       display:flex;flex-direction:column;height:100vh;overflow:hidden;user-select:none;-webkit-font-smoothing:antialiased;}
  #fsbtn{position:fixed;top:12px;right:14px;z-index:30;background:var(--card);color:var(--dim);
         border:1px solid var(--line);border-radius:10px;padding:8px 14px;font-size:clamp(13px,1.4vw,18px);
         font-family:inherit;cursor:pointer;line-height:1;white-space:nowrap;}
  #fsbtn:hover{color:var(--fg);border-color:var(--accent);}
  #modebar{flex:0 0 auto;display:flex;gap:10px;align-items:center;padding:10px 36px 6px;
           font-size:clamp(13px,1.6vw,20px);border-bottom:1px solid var(--line);}
  #modebar b{color:var(--dim);font-weight:600;margin-right:6px;}
  .modebtn{background:var(--card);color:var(--dim);border:1px solid var(--line);border-radius:9px;
           padding:6px 16px;cursor:pointer;font-family:inherit;font-size:1em;}
  .modebtn.on{color:var(--accent);border-color:var(--accent);font-weight:800;}
  #bar{height:8px;background:var(--line);flex:0 0 auto;}
  #bar>div{height:100%;background:var(--accent);width:0%;transition:width .12s ease;}
  #top{flex:0 0 auto;display:flex;justify-content:flex-end;align-items:center;
       padding:12px 168px 2px 36px;font-size:clamp(13px,1.7vw,22px);color:var(--dim);}
  #seqrow{display:flex;align-items:center;justify-content:center;gap:clamp(12px,2vw,28px);}
  #cond{font-weight:800;letter-spacing:1px;padding:5px 16px;border-radius:11px;background:var(--card);
        border:2px solid var(--accent);color:var(--accent);font-size:clamp(18px,2.6vw,40px);white-space:nowrap;}
  #samefile{display:none;}
  #samefile.show{display:inline-block;background:var(--vertex);color:#1a1200;font-weight:800;
        border-radius:9px;padding:4px 14px;font-size:clamp(12px,1.7vw,22px);letter-spacing:.4px;}
  #rinfo{text-align:right;font-size:clamp(12px,1.5vw,20px);}
  #rinfo .sent{color:var(--sent);font-weight:800;}
  #main{flex:1 1 auto;display:flex;flex-direction:column;justify-content:center;align-items:center;
        padding:6px 36px;gap:clamp(8px,1.8vh,24px);overflow:hidden;text-align:center;}
  #id{font-weight:900;letter-spacing:2px;line-height:1;font-size:clamp(42px,8vw,140px);font-variant-numeric:tabular-nums;}
  #typerow{display:flex;align-items:center;gap:clamp(12px,2vw,30px);flex-wrap:wrap;justify-content:center;}
  #type{font-size:clamp(24px,4vw,58px);font-weight:700;color:var(--accent);text-transform:uppercase;letter-spacing:3px;}
  #file{font-size:clamp(14px,1.9vw,26px);color:var(--dim);font-family:ui-monospace,Menlo,monospace;}
  #connect{font-size:clamp(14px,2vw,25px);color:var(--fg);max-width:92%;}
  #pts{display:flex;gap:clamp(10px,1.6vw,22px);flex-wrap:wrap;justify-content:center;}
  .pt{background:var(--card);border:1px solid var(--line);border-radius:14px;
      padding:clamp(8px,1.4vh,16px) clamp(12px,1.7vw,24px);min-width:clamp(84px,10vw,140px);}
  .pt .pn{font-size:clamp(15px,1.9vw,26px);color:var(--dim);}
  .pt .pl{font-size:clamp(24px,3.2vw,50px);font-weight:900;color:var(--accent);font-variant-numeric:tabular-nums;}
  .pt .role{font-size:clamp(11px,1.4vw,18px);font-weight:800;letter-spacing:1px;margin-top:3px;}
  .pt.vertex{border-color:var(--vertex);} .pt.vertex .pl,.pt.vertex .role{color:var(--vertex);}
  .pt.start{border-color:var(--start);} .pt.start .pl,.pt.start .role{color:var(--start);}
  #rep{font-size:clamp(14px,1.8vw,24px);color:var(--dim);}
  #rep .dot{display:inline-block;width:.7em;height:.7em;border-radius:50%;border:2px solid var(--dim);margin:0 3px;vertical-align:middle;}
  #rep .dot.on{background:var(--accent);border-color:var(--accent);}
  #placeholder{font-size:clamp(18px,2.6vw,34px);color:var(--dim);max-width:80%;line-height:1.5;}
  #bottom{flex:0 0 auto;display:flex;justify-content:center;align-items:center;
          padding:6px 36px 18px;font-size:clamp(15px,1.9vw,28px);color:var(--dim);}
  #count{font-variant-numeric:tabular-nums;font-weight:800;color:var(--fg);font-size:clamp(18px,2.4vw,36px);letter-spacing:1px;opacity:.9;}
  #count small{color:var(--dim);font-weight:500;font-size:.7em;}
  #hint{font-size:clamp(12px,1.5vw,18px);}
  kbd{background:var(--card);border:1px solid var(--line);border-bottom-width:3px;border-radius:6px;padding:2px 9px;margin:0 2px;font-family:inherit;}
  #flash{position:fixed;inset:0;background:var(--bg);display:flex;flex-direction:column;justify-content:center;
         align-items:center;gap:18px;opacity:0;pointer-events:none;transition:opacity .25s;z-index:10;text-align:center;padding:0 30px;}
  #flash.show{opacity:1;}
  #flash .big{font-size:clamp(56px,11vw,170px);font-weight:900;color:var(--accent);}
  #flash .lbl{font-size:clamp(18px,3vw,40px);color:var(--fg);} #flash .sub{font-size:clamp(15px,2vw,28px);color:var(--dim);}
  #goto{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);background:var(--card);
        border:2px solid var(--accent);border-radius:16px;padding:28px 38px;font-size:30px;display:none;z-index:20;text-align:center;}
  #goto.show{display:block;}
  #goto input{font-size:38px;width:180px;text-align:center;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:6px;}
  #goto .gl{font-size:18px;color:var(--dim);margin-bottom:10px;}
  #batchconfirm{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);background:var(--card);
        border:2px solid var(--accent);border-radius:16px;padding:26px 34px;display:none;z-index:25;text-align:center;max-width:80vw;}
  #batchconfirm.show{display:block;}
  #batchconfirm .bt{font-size:clamp(17px,2.2vw,26px);color:var(--fg);font-weight:700;margin-bottom:6px;}
  #batchconfirm .bsub{font-size:14px;color:var(--dim);margin-bottom:18px;}
  #batchconfirm button{font-family:inherit;font-size:18px;border-radius:9px;padding:8px 22px;margin:0 8px;
        cursor:pointer;border:1px solid var(--line);background:var(--bg);color:var(--fg);}
  #batchconfirm button.ok{border-color:var(--accent);color:var(--accent);font-weight:800;}
</style>
</head>
<body>
  <button id="fsbtn" type="button" title="Toggle fullscreen (F)">&#9166; Fullscreen</button>
  <div id="modebar"><b>Mode:</b>
    <button class="modebtn" data-mode="MCVV-SPH-pilot">SPH-Pilot</button>
    <button class="modebtn" data-mode="MCVV-SPH">SPH</button>
    <button class="modebtn" data-mode="CatPhan504-CTP404">CTP404</button>
    <button class="modebtn" data-mode="MCVV-RPH">RPH</button>
    <select id="batchsel" title="Jump to batch" style="margin-left:auto;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:9px;padding:6px 12px;font-family:inherit;font-size:1em;cursor:pointer;"></select>
    <span style="margin-left:14px;color:var(--dim);font-size:.8em">MCVV-PH paginator · offline · no coordinates</span>
  </div>
  <div id="bar"><div></div></div>
  <div id="top"><div id="rinfo"></div></div>
  <div id="main">
    <div id="entry" style="width:100%;display:flex;flex-direction:column;align-items:center;gap:inherit">
      <div id="seqrow"><div id="count"></div><div id="cond">&mdash;</div></div>
      <div id="id">&mdash;</div>
      <div id="typerow"><div id="type">&mdash;</div><div id="file"></div><div id="samefile"></div></div>
      <div id="connect"></div>
      <div id="pts"></div>
      <div id="rep"></div>
    </div>
    <div id="placeholder" style="display:none"></div>
  </div>
  <div id="bottom">
    <div id="hint"><kbd>Space</kbd>/<kbd>&rarr;</kbd> Next &nbsp;<kbd>&larr;</kbd> Prev &nbsp;
      <kbd>G</kbd> Go to &nbsp;<kbd>Home</kbd>/<kbd>End</kbd> First/Last &nbsp;<kbd>F</kbd> Fullscreen &nbsp;progress auto-saved</div>
  </div>
  <div id="flash"><div class="big"></div><div class="lbl"></div><div class="sub">Press any key to continue</div></div>
  <div id="goto"><div class="gl">Go to entry #</div><input id="gotoinput" type="number" min="1"></div>
  <div id="batchconfirm"><div class="bt"></div><div class="bsub">Your current position is saved — you can return to it anytime.</div>
    <button id="bcyes" class="ok" type="button">Jump</button><button id="bcno" type="button">Cancel</button></div>

<script>
const SEQ = {"MCVV-SPH": __EXE__, "MCVV-SPH-pilot": __DRY__, "MCVV-RPH": __RPH__, "CatPhan504-CTP404": __CTP__};
const TYPE_LABEL={distance:"DISTANCE",angle:"ANGLE",path:"PATH",perimeter:"PERIMETER"};
const ROLE_LABEL={vertex:"VERTEX",start:"START","":""};
const $=id=>document.getElementById(id);
let mode="MCVV-SPH", idx={};
// one-time migration: carry progress saved under the previous MCVV-SPH / MCVV-SPH-dryrun keys
try{ const MIG={"MCVV-SPH":"MCVV-SPH","MCVV-SPH-dryrun":"MCVV-SPH-pilot"};
  for(const o in MIG){ const ok="mcvv_idx_"+o, nk="mcvv_idx_"+MIG[o];
    if(localStorage.getItem(nk)===null && localStorage.getItem(ok)!==null) localStorage.setItem(nk, localStorage.getItem(ok)); }
  const om=localStorage.getItem("mcvv_mode"); if(om && MIG[om] && !SEQ[om]) localStorage.setItem("mcvv_mode", MIG[om]);
}catch(e){}
try{const m=localStorage.getItem("mcvv_mode"); if(m&&SEQ[m]) mode=m;}catch(e){}
Object.keys(SEQ).forEach(m=>{let s=0;try{const v=parseInt(localStorage.getItem("mcvv_idx_"+m));if(!isNaN(v))s=v;}catch(e){}idx[m]=s;});

function render(prevBatch){
  document.querySelectorAll(".modebtn").forEach(b=>b.classList.toggle("on",b.dataset.mode===mode));
  const seq=SEQ[mode], n=seq.length;
  try{localStorage.setItem("mcvv_mode",mode);}catch(e){}
  if(n===0){ $("entry").style.display="none"; $("placeholder").style.display="block";
    $("placeholder").textContent="(empty)"; $("cond").textContent=mode; $("rinfo").textContent="";
    $("count").innerHTML=""; $("bar").firstElementChild.style.width="0%"; return; }
  let i=Math.max(0,Math.min(n-1,idx[mode])); idx[mode]=i;
  const e=seq[i];
  $("placeholder").style.display="none"; $("entry").style.display="flex";
  $("bar").firstElementChild.style.width=((i+1)/n*100).toFixed(1)+"%";
  $("cond").textContent=e.condition;
  // round/batch/platform/sentinel info (MCVV-SPH has these; pilot shows condition label)
  let info=e.condition_label||"";
  if(e.round){ info=`Round ${e.round} · ${e.batch} · ${e.platform}`+(e.is_sentinel?` · <span class="sent">FATIGUE SENTINEL (not counted)</span>`:``); }
  $("rinfo").innerHTML=info;
  $("id").textContent=e.id;
  $("type").textContent=TYPE_LABEL[e.type]||e.type.toUpperCase();
  $("file").textContent=e.file;
  { const pe=i>0?seq[i-1]:null, same=!!(pe&&pe.file&&e.file&&pe.file===e.file);
    $("samefile").textContent = same ? "⚠ Same file as the previous test — mark again, don't skip" : "";
    $("samefile").classList.toggle("show", same); }
  $("connect").textContent=e.connect;
  $("pts").innerHTML=e.points.map(p=>{const cls=p.role?(" "+p.role):"";
    const role=p.role?`<div class="role">${ROLE_LABEL[p.role]}</div>`:"";
    return `<div class="pt${cls}"><div class="pn">place #${p.n}</div><div class="pl">${p.label}</div>${role}</div>`;}).join("");
  // rep dots (MCVV-SPH formal: rep 1-3; sentinel: marker)
  if(e.round && !e.is_sentinel){ let d=""; for(let r=1;r<=3;r++) d+=`<span class="dot ${r<=e.rep?'on':''}"></span>`;
    $("rep").innerHTML=`repeat ${d} ${e.rep}/3 (round ${e.round})`; }
  else if(e.is_sentinel){ $("rep").innerHTML=`<span class="sent">fatigue sentinel — re-measure, exclude from data</span>`; }
  else { $("rep").innerHTML=""; }
  $("count").innerHTML=`${i+1}<small> / ${n}</small>`;
  { const bs=$("batchsel"); if(bs && e.batch) bs.value=e.batch; }
  saveProgress();
  if(prevBatch!==undefined && e.batch && prevBatch!==e.batch) showFlash(e);
}
function showFlash(e){ const f=$("flash"); f.querySelector(".big").textContent="Round "+(e.round||"");
  f.querySelector(".lbl").textContent=(e.batch||"")+" · "+(e.platform||""); f.classList.add("show"); }
function hideFlash(){ $("flash").classList.remove("show"); }
function setMode(m){ if(!SEQ[m])return; mode=m; buildBatchOptions(); render(); }
function go(d){ const n=SEQ[mode].length; if(!n)return; const prev=SEQ[mode][idx[mode]]&&SEQ[mode][idx[mode]].batch;
  idx[mode]=Math.max(0,Math.min(n-1,idx[mode]+d)); render(prev); }
function goTo(v){ const n=SEQ[mode].length; if(!n)return; idx[mode]=Math.max(0,Math.min(n-1,v)); render(); }
function buildBatchOptions(){ const sel=$("batchsel"), seq=SEQ[mode]; if(!sel)return;
  const seen=new Set(); let html="";
  seq.forEach(e=>{ if(e.batch && !seen.has(e.batch)){ seen.add(e.batch);
    const cnt=seq.filter(x=>x.batch===e.batch).length;
    html+=`<option value="${e.batch}">${e.batch} (${cnt})</option>`; }});
  sel.innerHTML = html || `<option value="">(no batches)</option>`;
  sel.style.display = seen.size>1 ? "" : "none"; }
function jumpBatch(b){ const seq=SEQ[mode]; for(let i=0;i<seq.length;i++){ if(seq[i].batch===b){ goTo(i); return; } } }

function isFs(){return !!(document.fullscreenElement||document.webkitFullscreenElement);}
function toggleFs(){ if(isFs()){(document.exitFullscreen||document.webkitExitFullscreen).call(document);}
  else{const el=document.documentElement;(el.requestFullscreen||el.webkitRequestFullscreen).call(el);} }
function syncFs(){ $("fsbtn").innerHTML=isFs()?"&#9166; Exit fullscreen":"&#9166; Fullscreen"; }
document.addEventListener("fullscreenchange",syncFs); document.addEventListener("webkitfullscreenchange",syncFs);
$("fsbtn").addEventListener("click",ev=>{ev.stopPropagation();toggleFs();});
document.querySelectorAll(".modebtn").forEach(b=>b.addEventListener("click",ev=>{ev.stopPropagation();setMode(b.dataset.mode);}));

let gotoMode=false;
function openGoto(){ if(!SEQ[mode].length)return; gotoMode=true; $("goto").classList.add("show");
  const inp=$("gotoinput"); inp.max=SEQ[mode].length; inp.value=""; inp.focus(); }
function closeGoto(){ gotoMode=false; $("goto").classList.remove("show"); }
document.addEventListener("keydown",ev=>{
  if(document.activeElement && document.activeElement.id==="batchsel") return;
  if(batchConfirmOpen){ if(ev.key==="Enter"){confirmBatch();ev.preventDefault();}
    else if(ev.key==="Escape"){cancelBatch();ev.preventDefault();} return; }
  if($("flash").classList.contains("show")){ hideFlash(); ev.preventDefault(); return; }
  if(gotoMode){ if(ev.key==="Enter"){const v=parseInt($("gotoinput").value);if(!isNaN(v))goTo(v-1);closeGoto();}
    else if(ev.key==="Escape")closeGoto(); return; }
  switch(ev.key){
    case " ": case "ArrowRight": case "ArrowDown": case "PageDown": go(1); ev.preventDefault(); break;
    case "ArrowLeft": case "ArrowUp": case "PageUp": go(-1); ev.preventDefault(); break;
    case "Home": goTo(0); ev.preventDefault(); break;
    case "End": goTo(SEQ[mode].length-1); ev.preventDefault(); break;
    case "g": case "G": openGoto(); ev.preventDefault(); break;
    case "f": case "F": toggleFs(); ev.preventDefault(); break;
  }
});
document.addEventListener("click",ev=>{
  if(ev.target.closest("#fsbtn")||ev.target.closest("#modebar")||ev.target.closest("#goto")||ev.target.closest("#batchconfirm"))return;
  if($("flash").classList.contains("show")){ hideFlash(); return; }
  if(gotoMode||batchConfirmOpen||!SEQ[mode].length)return;
  if(ev.clientX>window.innerWidth/2) go(1); else go(-1);
});
function saveProgress(){ try{ localStorage.setItem("mcvv_mode",mode);
  localStorage.setItem("mcvv_idx_"+mode, idx[mode]); }catch(e){} }
function curBatch(){ const e=SEQ[mode][idx[mode]]; return e?e.batch:null; }
function revertBatchSel(){ const bs=$("batchsel"), cb=curBatch(); if(bs&&cb) bs.value=cb; }
let batchConfirmOpen=false, pendingBatch=null;
function openBatchConfirm(b){ pendingBatch=b; batchConfirmOpen=true;
  $("batchconfirm").querySelector(".bt").textContent="Jump to batch "+b+" ?";
  $("batchconfirm").classList.add("show"); }
function closeBatchConfirm(){ batchConfirmOpen=false; $("batchconfirm").classList.remove("show"); }
function confirmBatch(){ const b=pendingBatch; pendingBatch=null; closeBatchConfirm(); if(b) jumpBatch(b); }
function cancelBatch(){ pendingBatch=null; closeBatchConfirm(); revertBatchSel(); }
$("batchsel").addEventListener("change",ev=>{ ev.stopPropagation(); const b=ev.target.value;
  if(!b || b===curBatch()){ return; } ev.target.blur(); openBatchConfirm(b); });
$("bcyes").addEventListener("click",ev=>{ ev.stopPropagation(); confirmBatch(); });
$("bcno").addEventListener("click",ev=>{ ev.stopPropagation(); cancelBatch(); });
window.addEventListener("pagehide",saveProgress);
document.addEventListener("visibilitychange",()=>{ if(document.visibilityState==="hidden") saveProgress(); });
buildBatchOptions();
render();
</script>
</body>
</html>
"""
HTML = (HTML.replace("__EXE__", EXEDATA).replace("__DRY__", DRYDATA)
            .replace("__RPH__", RPHDATA).replace("__CTP__", CTPDATA))
open(OUT, "w").write(HTML)
print("WROTE", OUT, "bytes=", len(HTML),
      "| MCVV-SPH:", len(json.loads(EXEDATA)), "| pilot:", len(json.loads(DRYDATA)),
      "| RPH:", len(json.loads(RPHDATA)), "| CTP404:", len(json.loads(CTPDATA)))
