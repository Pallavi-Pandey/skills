import React, { useEffect, useMemo, useState } from "react";
import {
  Activity, ShieldCheck, Network, Server, Zap, Lock, Bug, Gauge, BookOpen,
  Trophy, ChevronRight, RotateCcw, Play, Pause, CheckCircle2, AlertTriangle,
  Cpu, Database, Clock3, GitBranch, Award, RefreshCw, Eye, KeyRound
} from "lucide-react";

const STORAGE_KEY = "dc-module2-progress-v1";
const initialProgress = { xp: 0, completed: [], badges: [], quizBest: 0, incidents: [] };
const readProgress = () => {
  try { return { ...initialProgress, ...JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}") }; }
  catch { return initialProgress; }
};
const cx = (...v) => v.filter(Boolean).join(" ");
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));

function App() {
  const [progress, setProgress] = useState(readProgress);
  const [tab, setTab] = useState("overview");
  const [toast, setToast] = useState("");
  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify(progress)), [progress]);
  const addXP = (amount, milestone) => setProgress(p => ({
    ...p, xp: p.xp + amount,
    completed: milestone && !p.completed.includes(milestone) ? [...p.completed, milestone] : p.completed,
    badges: milestone && !p.badges.includes(milestone) ? [...p.badges, milestone] : p.badges
  }));
  const notify = msg => { setToast(msg); window.setTimeout(() => setToast(""), 2400); };
  const level = Math.floor(progress.xp / 100) + 1;
  const xpInLevel = progress.xp % 100;
  const nav = [
    ["overview", "Mission Control", Activity], ["faults", "Fault Classification", Network],
    ["tolerance", "Fault Tolerance", Server], ["cap", "CAP & Consistency", Database],
    ["security", "Security & CIA", ShieldCheck], ["architect", "Architect the Fix", Zap],
    ["quiz", "L4 Diagnostic", BookOpen]
  ];
  return <div className="min-h-screen">
    <header className="sticky top-0 z-30 border-b border-line/80 bg-ink/90 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-mint/10 p-2 text-mint"><Network size={22}/></div>
          <div><div className="font-bold tracking-tight">DISTRIBUTED SYSTEMS <span className="text-mint">LAB</span></div><div className="text-[10px] tracking-[.2em] text-slate-400">MODULE 02 · RELIABILITY ENGINEERING</div></div>
        </div>
        <div className="hidden items-center gap-3 sm:flex">
          <div className="text-right"><div className="text-xs font-semibold">LEVEL {level} · SYSTEMS ARCHITECT</div><div className="text-[10px] text-slate-400">{progress.xp} XP TOTAL</div></div>
          <div className="h-2 w-28 overflow-hidden rounded-full bg-slate-800"><div className="h-full bg-mint transition-all" style={{width:`${xpInLevel}%`}}/></div>
          <div className="rounded-xl border border-line p-2 text-amber-300"><Trophy size={18}/></div>
        </div>
      </div>
      <div className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-3 pb-2">
        {nav.map(([id,label,Icon]) => <button key={id} onClick={()=>setTab(id)} className={cx("flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition",tab===id?"bg-mint text-ink":"text-slate-400 hover:bg-white/5 hover:text-white")}><Icon size={15}/>{label}</button>)}
      </div>
    </header>
    <main className="mx-auto max-w-7xl px-4 py-7">
      {tab==="overview" && <Overview progress={progress} level={level} setTab={setTab}/>}
      {tab==="faults" && <FaultLab addXP={addXP} notify={notify}/>}
      {tab==="tolerance" && <ToleranceLab addXP={addXP}/>}
      {tab==="cap" && <CapLab addXP={addXP}/>}
      {tab==="security" && <SecurityLab addXP={addXP}/>}
      {tab==="architect" && <ArchitectLab addXP={addXP} progress={progress}/>}
      {tab==="quiz" && <Quiz progress={progress} setProgress={setProgress} addXP={addXP}/>}
      <footer className="mt-12 border-t border-line pt-5 text-xs text-slate-500">24MTCSE103 · CO2 (L4 Analyze/Evaluate) · Client-side simulation only · Progress stored in this browser</footer>
    </main>
    {toast && <div className="fixed bottom-5 right-5 z-50 rounded-xl border border-mint/40 bg-panel px-4 py-3 text-sm shadow-glow">{toast}</div>}
  </div>;
}

function Heading({eyebrow,title,desc,icon:Icon=Activity}) {
  return <div className="mb-6 flex items-start gap-4"><div className="rounded-2xl border border-mint/20 bg-mint/10 p-3 text-mint"><Icon size={24}/></div><div><div className="mb-1 text-[10px] font-bold tracking-[.22em] text-mint">{eyebrow}</div><h1 className="text-2xl font-black tracking-tight sm:text-3xl">{title}</h1><p className="mt-1 max-w-3xl text-sm leading-6 text-slate-400">{desc}</p></div></div>;
}
function Panel({title,sub,children, className=""}) {
  return <section className={cx("rounded-2xl border border-line bg-panel/80 p-5",className)}><div className="mb-4"><h3 className="font-bold">{title}</h3>{sub&&<p className="mt-1 text-xs leading-5 text-slate-400">{sub}</p>}</div>{children}</section>;
}
function Stat({label,value,unit,icon:Icon=Activity,tone="mint"}) {
  const tones={mint:"text-mint bg-mint/10",amber:"text-amber-300 bg-amber-300/10",red:"text-rose-300 bg-rose-300/10",violet:"text-violet bg-violet/10"};
  return <div className="rounded-xl border border-line bg-ink/40 p-3"><div className="flex items-center justify-between text-xs text-slate-400"><span>{label}</span><span className={cx("rounded-lg p-1.5",tones[tone])}><Icon size={15}/></span></div><div className="mt-2 text-2xl font-black tabular-nums">{value}<span className="ml-1 text-xs font-medium text-slate-500">{unit}</span></div></div>;
}
function Btn({children,onClick,variant="primary",disabled=false}) {
  return <button disabled={disabled} onClick={onClick} className={cx("inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold transition disabled:cursor-not-allowed disabled:opacity-40",variant==="primary"?"bg-mint text-ink hover:bg-emerald-300":variant==="danger"?"border border-rose-400/30 bg-rose-400/10 text-rose-200 hover:bg-rose-400/20":"border border-line bg-white/5 text-slate-200 hover:bg-white/10")}>{children}</button>;
}
function Range({label,value,onChange,min=0,max=100,unit="",step=1}) {
  return <label className="block"><div className="mb-2 flex justify-between text-xs"><span className="text-slate-300">{label}</span><b className="text-mint">{value}{unit}</b></div><input className="range w-full" type="range" min={min} max={max} step={step} value={value} onChange={e=>onChange(Number(e.target.value))}/></label>;
}
function Node({name,status,detail}) {
  const color=status==="failed"?"border-rose-400/50 bg-rose-400/10 text-rose-200":status==="malicious"?"border-amber-300/50 bg-amber-300/10 text-amber-100":status==="isolated"?"border-slate-500 bg-slate-700/40 text-slate-300":"border-mint/40 bg-mint/10 text-mint";
  return <div className={cx("rounded-xl border p-3 text-center",color)}><div className="mx-auto mb-2 flex h-8 w-8 items-center justify-center rounded-full bg-black/20"><Server size={16}/></div><div className="text-xs font-bold">{name}</div><div className="mt-1 text-[10px] opacity-75">{detail||status}</div></div>;
}
function Overview({progress,level,setTab}) {
  const cards=[
    ["faults","Fault classification","Distinguish crash and Byzantine failures.",Network,"01"],
    ["tolerance","Proactive vs reactive","Compare prevention, recovery and replication.",Server,"02"],
    ["cap","CAP & consistency","Evaluate availability and consistency under partition.",Database,"03"],
    ["security","Security & CIA","Threat modelling, controls and trust.",ShieldCheck,"04"]
  ];
  return <>
    <div className="relative mb-7 overflow-hidden rounded-3xl border border-mint/20 bg-gradient-to-br from-[#15263b] via-panel to-[#15142c] p-6 sm:p-9">
      <div className="absolute -right-10 -top-16 h-64 w-64 rounded-full border-[35px] border-mint/5"/><div className="absolute right-16 top-16 h-28 w-28 rounded-full border border-violet/20"/>
      <div className="relative max-w-2xl"><div className="mb-3 inline-flex items-center gap-2 rounded-full border border-mint/30 bg-mint/10 px-3 py-1 text-[10px] font-bold tracking-widest text-mint"><Zap size={12}/> MISSION BRIEF · CO2 / L4</div><h1 className="text-3xl font-black leading-tight sm:text-5xl">Engineer for the<br/><span className="text-mint">unreliable world.</span></h1><p className="mt-4 max-w-xl text-sm leading-6 text-slate-300">A postgraduate workbench for analysing fault models, recovery strategies, consistency trade-offs and distributed security. Break systems deliberately. Explain the evidence. Architect the fix.</p><div className="mt-6 flex flex-wrap gap-3"><Btn onClick={()=>setTab("faults")}><Play size={14}/> Start first lab</Btn><Btn variant="ghost" onClick={()=>setTab("architect")}>Incident response <ChevronRight size={14}/></Btn></div></div>
    </div>
    <div className="mb-6 grid gap-3 sm:grid-cols-4"><Stat label="TOTAL EXPERIENCE" value={progress.xp} unit="XP" icon={Zap}/><Stat label="CURRENT LEVEL" value={level} unit="ARCHITECT" icon={Award} tone="violet"/><Stat label="LAB MILESTONES" value={`${progress.completed.length}/4`} icon={CheckCircle2}/><Stat label="BADGES EARNED" value={progress.badges.length} icon={Trophy} tone="amber"/></div>
    <div className="mb-3 flex items-end justify-between"><div><div className="text-[10px] font-bold tracking-widest text-mint">THE WORKBENCH</div><h2 className="text-xl font-black">Four experimental environments</h2></div><div className="text-xs text-slate-500">9-hour syllabus module</div></div>
    <div className="grid gap-3 md:grid-cols-2">{cards.map(([id,title,desc,Icon,num])=><button key={id} onClick={()=>setTab(id)} className="group rounded-2xl border border-line bg-panel p-5 text-left transition hover:-translate-y-0.5 hover:border-mint/40"><div className="flex items-start justify-between"><div className="rounded-xl bg-white/5 p-3 text-mint"><Icon size={21}/></div><span className="font-mono text-xs text-slate-600">{num} / 04</span></div><h3 className="mt-4 font-bold">{title}</h3><p className="mt-1 text-xs leading-5 text-slate-400">{desc}</p><div className="mt-4 flex items-center gap-2 text-xs font-bold text-mint">Enter lab <ChevronRight size={14} className="transition group-hover:translate-x-1"/></div></button>)}</div>
    <div className="mt-6 grid gap-3 md:grid-cols-2"><Panel title="Learning target" sub="Course Outcome 2 · Bloom's Taxonomy L4"><p className="text-sm leading-6 text-slate-300">Examine fault tolerance approaches, consistency models, and security mechanisms to enhance distributed system reliability. Learners must analyse evidence, compare alternatives and justify design decisions—not merely recall definitions.</p></Panel><Panel title="Academic scope" sub="Syllabus source: uploaded 24MTCSE103 outline, page 2"><ul className="space-y-2 text-xs leading-5 text-slate-300"><li>• Crash faults and Byzantine faults</li><li>• Proactive: self-healing, pre-emptive migration, system rejuvenation</li><li>• Reactive: checkpoint-restart, job migration, replication</li><li>• Consistency spectrum, CAP theorem, consistency models in practice</li><li>• CIA triad, threats, authentication, authorization, encryption, secure protocols, access control, trust, privacy, auditing and monitoring</li></ul></Panel></div>
  </>;
}

function FaultLab({addXP,notify}) {
  const [n,setN]=useState(4),[f,setF]=useState(1),[fault,setFault]=useState("byzantine"),[bad,setBad]=useState(3),[round,setRound]=useState(0),[votes,setVotes]=useState([1,1,0,1]),[done,setDone]=useState(false);
  const required=3*f+1, valid=n>=required, honest=n-(fault==="crash"?f:f), quorum=Math.floor((n+f)/2)+1;
  const inject=()=>{setRound(0);setDone(false);setVotes(Array.from({length:n},(_,i)=>i===bad?0:1));};
  const step=()=>{if(round===0){setRound(1);notify("Proposal broadcast to active replicas.");}else if(round===1){setRound(2);notify("Replicas exchange votes and detect divergence.");}else{setRound(3);setDone(true);addXP(25,"faults");}};
  const reset=()=>{setRound(0);setDone(false);setVotes(Array.from({length:n},()=>1));};
  const changeN=v=>{setN(v);setBad(Math.min(bad,v-1));setVotes(Array.from({length:v},()=>1));reset();};
  const majority= votes.filter(x=>x===1).length;
  return <>
    <Heading eyebrow="LAB 01 · FAILURE MODE ANALYSIS" title="Fault Classification Lab" desc="Inject crash or Byzantine behaviour into a replica cluster. Analyse quorum evidence and the resilience bound N ≥ 3f + 1 for classical Byzantine fault-tolerant consensus." icon={Network}/>
    <div className="grid gap-4 lg:grid-cols-[1.35fr_.8fr]">
      <Panel title="Replica cluster" sub="Select a fault model, inject a failure, then advance the consensus protocol round by round.">
        <div className="mb-4 flex flex-wrap gap-2"><button onClick={()=>{setFault("crash");reset();}} className={cx("rounded-lg px-3 py-2 text-xs font-bold",fault==="crash"?"bg-mint text-ink":"bg-white/5 text-slate-300")}>Crash fault</button><button onClick={()=>{setFault("byzantine");reset();}} className={cx("rounded-lg px-3 py-2 text-xs font-bold",fault==="byzantine"?"bg-mint text-ink":"bg-white/5 text-slate-300")}>Byzantine fault</button></div>
        <div className="grid gap-3 sm:grid-cols-2"><Range label="Replica count (N)" value={n} min={3} max={7} onChange={changeN}/><Range label="Assumed fault budget (f)" value={f} min={1} max={2} onChange={v=>{setF(v);reset();}}/></div>
        <div className="my-4 flex items-center justify-between rounded-xl border border-line bg-ink/50 p-3"><div><div className="text-xs text-slate-400">Fault injection target</div><div className="mt-1 text-sm font-bold">Replica R{bad+1}</div></div><select value={bad} onChange={e=>{setBad(Number(e.target.value));reset();}} className="rounded-lg border border-line bg-panel px-3 py-2 text-xs">{Array.from({length:n},(_,i)=><option key={i} value={i}>R{i+1}</option>)}</select></div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">{Array.from({length:n},(_,i)=><Node key={i} name={`Replica R${i+1}`} status={i===bad&&round>0?(fault==="crash"?"failed":"malicious"):"healthy"} detail={i===bad&&round>0?(fault==="crash"?"No response":"Conflicting vote"):"Operational"}/>)}</div>
        <div className="mt-4 rounded-xl border border-line bg-ink/40 p-4"><div className="mb-2 flex items-center justify-between"><span className="text-xs font-bold">Consensus protocol trace</span><span className="font-mono text-[10px] text-mint">ROUND {round}/3</span></div><div className="grid grid-cols-3 gap-2">{["Proposal","Vote exchange","Decision"].map((s,i)=><div key={s} className={cx("rounded-lg p-2 text-center text-[10px]",round>i?"bg-mint/15 text-mint":"bg-white/5 text-slate-500")}>{round>i?"✓ ":""}{s}</div>)}</div><p className="mt-3 text-xs leading-5 text-slate-300">{round===0?"Awaiting proposal broadcast. Inject the configured fault and start the protocol.":round===1?"Proposal delivered. Replicas now compare received values; a crash is a missing response, while Byzantine behaviour may equivocate.":round===2?"Votes are being tallied. Safety depends on quorum intersection and the assumed fault bound.":"Decision reached in this simplified teaching model. Inspect the bound and caveats before claiming production safety."}</p></div>
        <div className="mt-4 flex flex-wrap gap-2"><Btn onClick={inject} variant="ghost"><Bug size={14}/> Inject fault</Btn><Btn onClick={step} disabled={round>=3}><ChevronRight size={14}/> Next round</Btn><Btn onClick={reset} variant="ghost"><RotateCcw size={14}/> Reset</Btn></div>
      </Panel>
      <div className="space-y-4">
        <Panel title="Resilience bound" sub="Classical Byzantine agreement in a fully connected, authenticated-message model has a 3f+1 replica requirement."><div className="text-center"><div className="font-mono text-3xl font-black text-mint">N ≥ 3f + 1</div><div className="mt-2 text-xs text-slate-400">{n} replicas required ≥ {required}</div></div><div className={cx("mt-4 rounded-xl p-3 text-xs font-bold",valid?"bg-mint/10 text-mint":"bg-rose-400/10 text-rose-200")}>{valid?"Bound satisfied for selected f.":"Insufficient replicas for the selected Byzantine fault budget."}</div><div className="mt-4 grid grid-cols-2 gap-2"><Stat label="Quorum (illustrative)" value={quorum} unit="votes" icon={CheckCircle2}/><Stat label="Fault budget" value={f} unit="f" icon={Bug} tone="amber"/></div></Panel>
        <Panel title="Evaluate the evidence"><ul className="space-y-2 text-xs leading-5 text-slate-300"><li>• Crash fault: omission / non-response; easier to detect with timeouts, but timeouts can suspect slow nodes.</li><li>• Byzantine fault: arbitrary or conflicting behaviour; requires agreement despite equivocation.</li><li>• A timeout is not proof of a crash in an asynchronous network.</li><li>• This visual quorum is pedagogical, not a full PBFT implementation.</li></ul>{done&&<div className="mt-3 flex items-center gap-2 text-xs text-mint"><CheckCircle2 size={15}/> Lab milestone earned · +25 XP</div>}</Panel>
      </div>
    </div>
    <div className="mt-4 grid gap-3 md:grid-cols-2"><Panel title="Algorithm mechanics"><p className="text-xs leading-5 text-slate-300">PBFT-style protocols use pre-prepare, prepare and commit phases. With N = 3f + 1, a replica can tolerate up to f Byzantine replicas under the protocol's synchrony, authentication and membership assumptions. A common message complexity is O(N²) per decision due to all-to-all voting; latency is measured in communication rounds and grows with network delay.</p></Panel><Panel title="Edge-case analysis"><p className="text-xs leading-5 text-slate-300">If N is below 3f+1, the claimed Byzantine tolerance is unsupported. Network delay may cause false suspicions; colluding or compromised identities violate membership assumptions; unauthenticated messages permit spoofing. Crash-tolerant quorum systems use different bounds and should not be conflated with Byzantine bounds.</p></Panel></div>
  </>;
}

function ToleranceLab({addXP}) {
  const [memory,setMemory]=useState(72),[uptime,setUptime]=useState(99.2),[latency,setLatency]=useState(42),[rejuvenation,setRejuvenation]=useState(60),[mode,setMode]=useState("proactive"),[checkpoint,setCheckpoint]=useState(20),[migrated,setMigrated]=useState(false),[healed,setHealed]=useState(false);
  const risk=memory>=90?"critical":memory>=75?"elevated":"nominal";
  const proactiveLatency=latency+(memory>80?18:0)-(migrated?12:0)-(healed?8:0);
  const reactiveLatency=latency+checkpoint*.7+(migrated?8:0);
  const runAction=action=>{if(action==="rejuvenate"){setMemory(25);setUptime(v=>Math.max(95,v-.05));}if(action==="migrate"){setMigrated(true);setMemory(35);setLatency(v=>Math.max(10,v-8));}if(action==="heal"){setHealed(true);setUptime(v=>Math.min(99.99,v+.2));setLatency(v=>Math.max(10,v-5));}if(action==="checkpoint"){setMemory(30);setUptime(v=>Math.max(95,v-.3));setLatency(v=>v+checkpoint*.7);}if(action==="job"){setMigrated(true);setUptime(v=>Math.max(95,v-.1));}if(action==="replicate"){setUptime(v=>Math.min(99.99,v+.4));setLatency(v=>v+12);}addXP(5);};
  return <>
    <Heading eyebrow="LAB 02 · RECOVERY ENGINEERING" title="Proactive vs Reactive Fault Tolerance" desc="Drive memory pressure and compare prevention with post-failure recovery. Metrics are illustrative, not measured production SLOs." icon={Server}/>
    <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
      <Panel title="Live server health" sub="Simulated primary server · change resource pressure and rejuvenation interval.">
        <div className="grid grid-cols-2 gap-3"><Stat label="Uptime estimate" value={uptime.toFixed(2)} unit="%" icon={Activity}/><Stat label="Observed latency" value={latency} unit="ms" icon={Gauge} tone={latency>80?"amber":"mint"}/></div>
        <div className="mt-5 space-y-5"><Range label="Memory utilisation" value={memory} min={10} max={100} onChange={setMemory} unit="%"/><Range label="Rejuvenation interval" value={rejuvenation} min={15} max={180} onChange={setRejuvenation} unit=" min"/></div>
        <div className={cx("mt-4 rounded-xl p-3 text-xs",risk==="critical"?"bg-rose-400/10 text-rose-200":risk==="elevated"?"bg-amber-300/10 text-amber-100":"bg-mint/10 text-mint")}>Health status: <b>{risk.toUpperCase()}</b> · {risk==="critical"?"Memory exhaustion imminent; pre-emptive action recommended.":risk==="elevated"?"Pressure is rising; monitor leak and queue growth.":"Within the nominal teaching threshold."}</div>
        <div className="mt-4 flex flex-wrap gap-2"><Btn onClick={()=>runAction("rejuvenate")}><RefreshCw size={14}/> Rejuvenate now</Btn><Btn variant="ghost" onClick={()=>runAction("migrate")}>Pre-emptive migrate</Btn><Btn variant="ghost" onClick={()=>runAction("heal")}>Self-heal</Btn></div>
        <div className="mt-3 text-[10px] text-slate-500">Actions applied: {migrated?"migration ":""}{healed?"self-healing ":""}{!migrated&&!healed?"none":""}</div>
      </Panel>
      <Panel title="Strategy comparison" sub="Select a family to inspect the operational trade-offs and execute a recovery action.">
        <div className="mb-4 flex gap-2"><button onClick={()=>setMode("proactive")} className={cx("flex-1 rounded-lg p-2 text-xs font-bold",mode==="proactive"?"bg-mint text-ink":"bg-white/5")}>Proactive</button><button onClick={()=>setMode("reactive")} className={cx("flex-1 rounded-lg p-2 text-xs font-bold",mode==="reactive"?"bg-mint text-ink":"bg-white/5")}>Reactive</button></div>
        {mode==="proactive"?<div className="space-y-3">{[["System rejuvenation","Schedule controlled restart before accumulated software aging causes failure.","rejuvenate"],["Pre-emptive migration","Move workload while source remains healthy; avoids emergency evacuation.","migrate"],["Self-healing","Detect and remediate known faults automatically using policy and health signals.","heal"]].map(([a,b,c])=><div key={a} className="flex items-start justify-between gap-3 rounded-xl border border-line p-3"><div><b className="text-xs">{a}</b><p className="mt-1 text-[11px] leading-5 text-slate-400">{b}</p></div><button onClick={()=>runAction(c)} className="rounded-lg bg-mint/10 p-2 text-mint"><Play size={14}/></button></div>)}</div>:<div className="space-y-3">{[["Checkpoint-restart","Restore a saved state after failure; rollback loses work since last checkpoint.","checkpoint"],["Job migration","Reschedule a failed or threatened job on another worker.","job"],["Active/passive replication","Standby takes over after primary failure; replication lag and failover detection matter.","replicate"]].map(([a,b,c])=><div key={a} className="flex items-start justify-between gap-3 rounded-xl border border-line p-3"><div><b className="text-xs">{a}</b><p className="mt-1 text-[11px] leading-5 text-slate-400">{b}</p></div><button onClick={()=>runAction(c)} className="rounded-lg bg-violet/10 p-2 text-violet"><Play size={14}/></button></div>)}</div>}
        <div className="mt-4"><Range label="Checkpoint interval / rollback window" value={checkpoint} min={5} max={60} onChange={setCheckpoint} unit=" min"/></div>
        <div className="mt-4 rounded-xl bg-ink/50 p-3"><div className="flex justify-between text-xs"><span className="text-slate-400">Selected strategy projected latency</span><b className="text-mint">{mode==="proactive"?proactiveLatency:reactiveLatency} ms</b></div><p className="mt-2 text-[10px] leading-4 text-slate-500">Simplified heuristic: proactive actions pay planned maintenance cost; reactive recovery pays rollback, detection and failover costs.</p></div>
      </Panel>
    </div>
    <div className="mt-4 grid gap-3 md:grid-cols-2"><Panel title="Complexity and trade-offs"><p className="text-xs leading-5 text-slate-300">Checkpoint cost is approximately proportional to state size; checkpoint frequency trades storage/network overhead against expected lost work (rollback window). Replication adds write-path communication and storage overhead; synchronous replication can increase latency, while asynchronous replication risks stale failover. Migration cost depends on state size and network bandwidth.</p></Panel><Panel title="Failure analysis"><p className="text-xs leading-5 text-slate-300">Rejuvenation may cause planned downtime if not staggered. Migration can fail under correlated network or storage faults. Self-healing loops can amplify incidents if remediation is incorrect. Checkpoint recovery requires consistent snapshots; active/passive designs need fencing to prevent split-brain writers.</p><div className="mt-3 text-xs text-mint">Lab practice actions grant 5 XP each.</div></Panel></div>
    <div className="mt-4 text-right"><Btn onClick={()=>addXP(25,"tolerance")}><CheckCircle2 size={14}/> Complete comparison · +25 XP</Btn></div>
  </>;
}

function CapLab({addXP}) {
  const [mode,setMode]=useState("CP"),[partition,setPartition]=useState(false),[consistency,setConsistency]=useState("linearizable"),[leader,setLeader]=useState("A"),[value,setValue]=useState(1),[replicas,setReplicas]=useState({A:1,B:1,C:1}),[last,setLast]=useState("No operations yet.");
  const write=()=>{if(partition&&mode==="CP"){setLast("Write rejected: CP policy preserves consistency by refusing an unsafe partition-side write.");return;}const next=value+1;setValue(next);setReplicas(r=>partition?mode==="AP"?{...r,[leader]:next}:r:{A:next,B:next,C:next});setLast(`Write committed at ${leader}; ${partition?"other partition replicas remain stale.":"all replicas updated in this simplified model."}`);};
  const read=site=>{const v=replicas[site];setLast(`${site} read returned ${v}${v<value?" (STALE relative to latest write).":" (latest known value)."}`);};
  const changeMode=m=>{setMode(m);setLast(`${m} policy selected. ${m==="CP"?"Writes may be unavailable during partition.":"Writes remain available with divergent replicas."}`);};
  const chooseConsistency=c=>{setConsistency(c);setLast(`${c} consistency selected. Read/write guarantees change; the selected mode does not magically remove network partitions.`);};
  const sync=()=>{setReplicas({A:value,B:value,C:value});setLast("Anti-entropy repair converged replicas to the latest value.");addXP(5);};
  return <>
    <Heading eyebrow="LAB 03 · DISTRIBUTED DATA" title="CAP Theorem & Consistency Spectrum" desc="Partition a replicated datastore, choose CP or AP policy, and examine the guarantees of linearizable, sequential, causal and eventual consistency." icon={Database}/>
    <div className="grid gap-4 lg:grid-cols-[1.2fr_.8fr]">
      <Panel title="Three-node replicated key-value store" sub="Key: account.balance · value changes are logical operations, not real financial transactions.">
        <div className="mb-4 flex flex-wrap gap-2"><button onClick={()=>changeMode("CP")} className={cx("rounded-lg px-4 py-2 text-xs font-bold",mode==="CP"?"bg-mint text-ink":"bg-white/5")}>CP policy</button><button onClick={()=>changeMode("AP")} className={cx("rounded-lg px-4 py-2 text-xs font-bold",mode==="AP"?"bg-mint text-ink":"bg-white/5")}>AP policy</button><button onClick={()=>setPartition(v=>!v)} className={cx("rounded-lg px-4 py-2 text-xs font-bold",partition?"bg-rose-400/20 text-rose-200":"bg-white/5")}>{partition?"Heal partition":"Trigger partition"}</button></div>
        <div className="relative grid grid-cols-3 gap-3">{["A","B","C"].map((id,i)=><div key={id} className="relative"><div className={cx("rounded-xl border p-4 text-center",leader===id?"border-mint/50 bg-mint/10":"border-line bg-ink/40")}><div className="mx-auto mb-2 flex h-9 w-9 items-center justify-center rounded-full bg-white/5 text-mint"><Database size={17}/></div><div className="text-xs font-bold">Replica {id}</div><div className="mt-2 font-mono text-2xl">{replicas[id]}</div><div className="mt-1 text-[10px] text-slate-500">{partition&&id!=="A"?"partition side β":"partition side α"}</div><button onClick={()=>setLeader(id)} className="mt-3 text-[10px] text-mint underline">{leader===id?"Selected writer":"Select writer"}</button><button onClick={()=>read(id)} className="ml-2 text-[10px] text-slate-300 underline">Read</button></div></div>)}</div>
        {partition&&<div className="mt-3 rounded-lg border border-rose-400/30 bg-rose-400/10 p-3 text-xs text-rose-200"><AlertTriangle className="mr-2 inline" size={14}/>Network partition active: inter-group communication unavailable. The partition is a network condition, not a node crash.</div>}
        <div className="mt-4 flex flex-wrap items-center gap-2"><Btn onClick={write}><Database size={14}/> Write +1</Btn><Btn variant="ghost" onClick={sync}><RefreshCw size={14}/> Anti-entropy repair</Btn><span className="text-xs text-slate-400">Latest logical value: <b className="text-white">{value}</b></span></div>
        <div className="mt-4 rounded-xl bg-ink/50 p-3 text-xs leading-5 text-slate-300">{last}</div>
      </Panel>
      <Panel title="Consistency spectrum" sub="Choose a model to inspect what a client may observe.">
        <div className="space-y-2">{[["linearizable","Strong / Linearizable","Operations appear atomic and respect real-time order."],["sequential","Sequential","All clients see one total order consistent with each process's program order."],["causal","Causal","Causally related operations are observed in causal order; concurrent writes may differ."],["eventual","Eventual","If updates stop and communication resumes, replicas converge eventually."]].map(([id,name,desc])=><button key={id} onClick={()=>chooseConsistency(id)} className={cx("w-full rounded-xl border p-3 text-left",consistency===id?"border-mint/50 bg-mint/10":"border-line bg-ink/30")}><div className="flex items-center justify-between"><b className="text-xs">{name}</b>{consistency===id&&<CheckCircle2 size={14} className="text-mint"/>}</div><p className="mt-1 text-[10px] leading-4 text-slate-400">{desc}</p></button>)}</div>
        <div className="mt-4 rounded-xl border border-line p-3"><div className="text-xs font-bold text-mint">Selected: {consistency}</div><p className="mt-2 text-[11px] leading-5 text-slate-300">{consistency==="linearizable"?"A partitioned minority cannot safely acknowledge writes if that would violate a single up-to-date history. CP systems commonly reject or block such writes.":consistency==="sequential"?"A total order exists, but it need not preserve wall-clock real-time order. It is weaker than linearizability.":consistency==="causal"?"Causality can be maintained using dependency metadata or version vectors; concurrent operations need not be globally ordered.":"Reads may return older values during propagation. Anti-entropy or repair can eventually converge replicas after connectivity returns."}</p></div>
      </Panel>
    </div>
    <div className="mt-4 grid gap-3 md:grid-cols-2"><Panel title="CAP interpretation"><p className="text-xs leading-5 text-slate-300">When a network partition occurs, a distributed data service cannot simultaneously guarantee both linearizable consistency and availability for every request. CP chooses consistency and may reject requests; AP responds and may expose divergent or stale state. Without a partition, the CAP trade-off is not the same constraint.</p></Panel><Panel title="Evaluation prompt"><p className="text-xs leading-5 text-slate-300">For a banking ledger, explain why a CP-oriented policy is often preferable to accepting conflicting writes. For a social feed, explain why AP with eventual convergence may provide better user experience. Consider latency, conflict resolution, business semantics and recovery after partition healing.</p></Panel></div>
    <div className="mt-4 text-right"><Btn onClick={()=>addXP(25,"cap")}><CheckCircle2 size={14}/> Complete CAP lab · +25 XP</Btn></div>
  </>;
}

function SecurityLab({addXP}) {
  const [attack,setAttack]=useState("mitm"),[def,setDef]=useState({encryption:false,signature:false,rbac:false,audit:false}),[sent,setSent]=useState(false);
  const attacks={mitm:{name:"Man-in-the-Middle",risk:"An on-path adversary intercepts or alters messages.",impact:["Confidentiality","Integrity"],needs:["encryption","signature"]},replay:{name:"Replay attack",risk:"A valid old message is resent to trigger an unauthorised repeated action.",impact:["Integrity","Availability"],needs:["signature","audit"]},unauth:{name:"Unauthorised access",risk:"A principal attempts an operation beyond its granted permissions.",impact:["Confidentiality","Integrity"],needs:["rbac","audit"]}};
  const current=attacks[attack],blocked=current.needs.every(k=>def[k]);
  const toggle=k=>setDef(d=>({...d,[k]:!d[k]}));
  const send=()=>{setSent(true);addXP(blocked?15:5);};
  const reset=()=>setSent(false);
  const controlNames={encryption:"Encryption (confidentiality)",signature:"Digital signatures / authentication (origin and integrity)",rbac:"RBAC access control (least privilege)",audit:"Auditing and trust management (detection and accountability)"};
  const impact=(name)=>name==="Confidentiality"?(def.encryption?"Protected":"Exposed"):name==="Integrity"?(def.signature?"Protected":"Exposed"):(def.audit?"Monitored":"At risk");
  return <>
    <Heading eyebrow="LAB 04 · THREAT MODELLING" title="Distributed Security & CIA Triad" desc="Launch a simulated message-pipeline attack, enable layered controls, and evaluate which security properties are protected or remain exposed." icon={ShieldCheck}/>
    <div className="grid gap-4 lg:grid-cols-[1fr_.9fr]">
      <Panel title="Message-passing pipeline" sub="Client → network → service. This is a conceptual model; no packets leave the browser.">
        <div className="grid grid-cols-3 gap-2"><div className="rounded-xl border border-line bg-ink/50 p-4 text-center"><Cpu className="mx-auto text-mint" size={22}/><div className="mt-2 text-xs font-bold">Client</div><div className="text-[10px] text-slate-500">Authenticated principal</div></div><div className="rounded-xl border border-rose-400/30 bg-rose-400/5 p-4 text-center"><Network className="mx-auto text-rose-300" size={22}/><div className="mt-2 text-xs font-bold">Network</div><div className="text-[10px] text-slate-500">Untrusted channel</div></div><div className="rounded-xl border border-line bg-ink/50 p-4 text-center"><Server className="mx-auto text-mint" size={22}/><div className="mt-2 text-xs font-bold">Service</div><div className="text-[10px] text-slate-500">Policy enforcement</div></div></div>
        <div className="mt-5"><div className="mb-2 text-xs font-bold">Select threat scenario</div><div className="grid gap-2 sm:grid-cols-3">{Object.entries(attacks).map(([id,a])=><button key={id} onClick={()=>{setAttack(id);reset();}} className={cx("rounded-xl border p-3 text-left",attack===id?"border-rose-300/50 bg-rose-300/10":"border-line bg-ink/30")}><Bug size={16} className="mb-2 text-rose-300"/><div className="text-xs font-bold">{a.name}</div></button>)}</div></div>
        <div className="mt-4 rounded-xl border border-rose-300/20 bg-rose-300/5 p-3"><div className="text-xs font-bold text-rose-200">{current.name}</div><p className="mt-1 text-xs leading-5 text-slate-300">{current.risk}</p><div className="mt-2 flex gap-2">{current.impact.map(x=><span key={x} className="rounded-md bg-rose-300/10 px-2 py-1 text-[10px] text-rose-200">{x} impact</span>)}</div></div>
        <div className="mt-4 flex items-center gap-2"><Btn onClick={send}><Play size={14}/> Send simulated message</Btn><Btn onClick={reset} variant="ghost"><RotateCcw size={14}/> Reset</Btn></div>
        {sent&&<div className={cx("mt-4 rounded-xl p-3 text-xs leading-5",blocked?"bg-mint/10 text-mint":"bg-rose-400/10 text-rose-200")}>{blocked?"Controls in the selected threat profile are enabled. The attack is mitigated in this teaching model.":"The simulated attack path remains exposed. Add the missing controls and re-test."} {blocked?"Defence succeeded.":"Defence incomplete."}</div>}
      </Panel>
      <Panel title="Defence control plane" sub="Enable layered controls. The model checks the relevant control pair for each selected scenario.">
        <div className="space-y-3">{Object.entries(controlNames).map(([key,name])=><label key={key} className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-line bg-ink/30 p-3"><div className="flex items-center gap-3"><div className="rounded-lg bg-mint/10 p-2 text-mint">{key==="encryption"?<Lock size={16}/>:key==="signature"?<KeyRound size={16}/>:key==="rbac"?<ShieldCheck size={16}/>:<Eye size={16}/>}</div><span className="text-xs font-semibold">{name}</span></div><input type="checkbox" checked={def[key]} onChange={()=>{toggle(key);reset();}} className="h-4 w-4 accent-emerald-400"/></label>)}</div>
        <div className="mt-5"><div className="mb-3 text-xs font-bold">CIA security posture</div><div className="space-y-3">{["Confidentiality","Integrity","Availability"].map(x=><div key={x}><div className="mb-1 flex justify-between text-xs"><span>{x}</span><span className={impact(x)==="Protected"||impact(x)==="Monitored"?"text-mint":"text-amber-200"}>{impact(x)}</span></div><div className="h-2 overflow-hidden rounded-full bg-white/5"><div className={cx("h-full rounded-full",impact(x)==="Protected"||impact(x)==="Monitored"?"w-full bg-mint":"w-1/3 bg-amber-300")}/></div></div>)}</div></div>
        <div className="mt-4 rounded-xl bg-ink/50 p-3 text-[10px] leading-5 text-slate-400">Security note: encryption alone does not guarantee endpoint authenticity; signatures need key management and replay protection needs nonces, timestamps or sequence numbers. Availability requires redundancy, rate limiting and resilient operations—not simply encryption.</div>
      </Panel>
    </div>
    <div className="mt-4 grid gap-3 md:grid-cols-2"><Panel title="Secure protocol mechanics"><p className="text-xs leading-5 text-slate-300">A secure channel such as TLS combines authenticated key establishment, negotiated symmetric encryption and integrity protection. Digital signatures bind a message to a signing key; certificates and trust anchors support identity validation. RBAC maps principals to roles and roles to permitted operations. Auditing records security-relevant events for detection and accountability.</p></Panel><Panel title="Threat and edge-case analysis"><p className="text-xs leading-5 text-slate-300">Expired or compromised credentials, weak randomness, key rotation failure, clock skew, replay windows, privilege escalation, noisy logs and denial-of-service remain risks. Privacy-preserving design minimises collected data and protects it at rest/in transit. Monitoring must be tamper-resistant and alert on anomalous patterns.</p></Panel></div>
    <div className="mt-4 text-right"><Btn onClick={()=>addXP(25,"security")}><CheckCircle2 size={14}/> Complete security lab · +25 XP</Btn></div>
  </>;
}

function ArchitectLab({addXP,progress}) {
  const scenarios=[
    {title:"Partitioned payment cluster",brief:"A 3-node payment service has a network partition. The business requires no conflicting balances; write availability may degrade for up to 30 seconds.",sla:"Consistency is mandatory; 30 s degraded-write window.",choices:[["cp","Adopt CP behaviour, reject unsafe writes on the minority side, then reconcile after quorum returns."],["ap","Accept writes independently on both sides and merge balances later."],["none","Disable replication and keep both partitions writable."]],correct:"cp",why:"The stated invariant forbids conflicting ledger histories. A CP policy sacrifices some availability during partition, then performs controlled recovery."},
    {title:"Memory leak before peak traffic",brief:"A worker's memory grows steadily. A second worker is healthy and can accept the workload. A short planned migration is allowed; unplanned outage is not.",sla:"Preserve service; move before exhaustion.",choices:[["migrate","Pre-emptively migrate state/workload, validate destination, then drain source."],["restart","Wait for crash and perform checkpoint-restart."],["ignore","Increase alert threshold and wait for more evidence."]],correct:"migrate",why:"The source is still healthy and a destination exists. Pre-emptive migration avoids emergency recovery; validate state transfer and avoid split-brain ownership."},
    {title:"Compromised service identity",brief:"A service accepts replayed commands and over-privileged clients. Audit evidence is required for incident review.",sla:"Prevent duplicate actions and enforce least privilege.",choices:[["controls","Use nonce/sequence-based replay defence, authenticate signed requests, apply RBAC and retain tamper-resistant audit logs."],["encrypt","Enable transport encryption only."],["share","Use one shared administrator credential across services."]],correct:"controls",why:"Encryption protects the channel but does not alone prevent replay or excessive authorisation. Nonces, identity verification, least privilege and auditing address the stated threats."}
  ];
  const [idx,setIdx]=useState(0),[answer,setAnswer]=useState(""),[submitted,setSubmitted]=useState(false),[score,setScore]=useState(0);
  const s=scenarios[idx],correct=answer===s.correct;
  const submit=()=>{if(!answer)return;setSubmitted(true);if(correct){setScore(v=>v+1);addXP(20);}};
  const next=()=>{setIdx((idx+1)%scenarios.length);setAnswer("");setSubmitted(false);};
  return <>
    <Heading eyebrow="CAPSTONE · INCIDENT RESPONSE" title="Architect the Fix" desc="Evaluate operational constraints, select a recovery architecture and justify the decision against an explicit service-level objective." icon={Zap}/>
    <div className="mb-4 grid gap-3 sm:grid-cols-3"><Stat label="Incident score" value={score} unit="/ 3" icon={Trophy} tone="amber"/><Stat label="Scenarios" value={idx+1} unit="/ 3" icon={Activity}/><Stat label="XP earned here" value={progress.xp} unit="total" icon={Zap}/></div>
    <Panel title={s.title} sub={`Incident ${idx+1} of ${scenarios.length} · Architecture review board`}>
      <div className="rounded-xl border border-line bg-ink/50 p-4"><div className="mb-2 text-[10px] font-bold tracking-widest text-amber-200">INCIDENT BRIEF</div><p className="text-sm leading-6 text-slate-200">{s.brief}</p><div className="mt-3 flex items-center gap-2 text-xs text-mint"><Clock3 size={14}/>{s.sla}</div></div>
      <div className="mt-5 text-xs font-bold">Choose the most defensible response</div><div className="mt-3 space-y-2">{s.choices.map(([id,txt])=><button key={id} disabled={submitted} onClick={()=>setAnswer(id)} className={cx("w-full rounded-xl border p-3 text-left text-xs leading-5",answer===id?"border-mint/50 bg-mint/10":"border-line bg-ink/30",submitted&&id===s.correct?"border-mint bg-mint/10":submitted&&id===answer&&!correct?"border-rose-400/50 bg-rose-400/10":"")}>{txt}</button>)}</div>
      <div className="mt-4 flex gap-2"><Btn onClick={submit} disabled={!answer||submitted}>Submit architecture</Btn><Btn onClick={next} variant="ghost" disabled={!submitted}>Next incident <ChevronRight size={14}/></Btn></div>
      {submitted&&<div className={cx("mt-4 rounded-xl p-4",correct?"bg-mint/10":"bg-rose-400/10")}><div className={cx("flex items-center gap-2 text-sm font-bold",correct?"text-mint":"text-rose-200")}>{correct?<CheckCircle2 size={16}/>:<AlertTriangle size={16}/>} {correct?"Defensible decision · +20 XP":"Decision does not satisfy the stated constraints"}</div><p className="mt-2 text-xs leading-5 text-slate-300">{s.why}</p></div>}
    </Panel>
  </>;
}

const questions=[
 {q:"A cluster contains N = 7 replicas and the design claims Byzantine tolerance f = 2. Which evaluation is correct under the classical N ≥ 3f + 1 bound?",o:["The bound is satisfied exactly.","The system needs 8 replicas.","The system tolerates only crash faults.","The bound is irrelevant when messages are authenticated."],a:0,e:"3(2)+1 = 7, so the replica-count condition is met. This is necessary within the classical model, not a guarantee if synchrony, authentication or membership assumptions fail."},
 {q:"During a network partition, a payment ledger must not acknowledge conflicting writes. Which CAP-oriented choice best matches the invariant?",o:["AP: accept writes on every partition.","CP: reject/block writes that cannot be safely ordered.","Eventual consistency with no conflict policy.","Disable client authentication."],a:1,e:"CP behaviour preserves consistency by sacrificing availability for requests that cannot be safely coordinated during a partition. Eventual conflict resolution may be unsuitable for non-commutative ledger operations."},
 {q:"Which statement best distinguishes crash and Byzantine faults?",o:["Crash faults send arbitrary conflicting messages.","Byzantine faults are only slow responses.","Crash faults stop responding; Byzantine nodes may behave arbitrarily or equivocate.","They have identical quorum requirements."],a:2,e:"Crash faults are omission failures. Byzantine faults include arbitrary behaviour such as sending different values to different peers, so stronger agreement mechanisms and fault assumptions are required."},
 {q:"A memory-leaking worker is still healthy and a spare host is available. The SLO allows planned migration but not crash recovery. Which strategy is most suitable?",o:["Wait for failure then restart.","Pre-emptive migration.","Replay all client requests without deduplication.","Increase checkpoint interval indefinitely."],a:1,e:"Pre-emptive migration acts before resource exhaustion. It should include state transfer, ownership fencing, validation and a controlled drain."},
 {q:"Which security control pair most directly addresses a replay attack on a signed command?",o:["Encryption and larger key size only.","Nonce/sequence freshness validation plus authentication/signature verification.","RBAC without request identifiers.","Audit logs without prevention."],a:1,e:"A valid signed message can still be replayed. Freshness data (nonce, sequence number or timestamp with a replay window) plus signature/authentication verification is needed; audit adds detection."},
 {q:"Which consistency model guarantees that operations appear atomic and preserve real-time order?",o:["Eventual consistency.","Causal consistency.","Sequential consistency.","Linearizability."],a:3,e:"Linearizability strengthens sequential consistency by requiring the total order to respect real-time precedence between non-overlapping operations."}
];
function Quiz({progress,setProgress,addXP}) {
  const [answers,setAnswers]=useState({}),[submitted,setSubmitted]=useState(false);
  const score=questions.reduce((n,q,i)=>n+(answers[i]===q.a?1:0),0);
  const submit=()=>{setSubmitted(true);setProgress(p=>({...p,quizBest:Math.max(p.quizBest,score)}));if(score>=4)addXP(50);};
  return <>
    <Heading eyebrow="ASSESSMENT · BLOOM'S L4" title="End-of-Module Diagnostic" desc="Six scenario-driven questions assess analysis and evaluation across fault models, CAP, recovery and security. Select one answer per question; explanations reveal the reasoning." icon={BookOpen}/>
    <div className="mb-4 grid gap-3 sm:grid-cols-3"><Stat label="Questions" value={questions.length} icon={BookOpen}/><Stat label="Personal best" value={progress.quizBest} unit="/ 6" icon={Trophy} tone="amber"/><Stat label="Pass threshold" value="4" unit="/ 6" icon={CheckCircle2}/></div>
    <div className="space-y-4">{questions.map((q,i)=><Panel key={i} title={`Q${i+1}. ${q.q}`} sub="Choose the strongest technical answer."><div className="grid gap-2 sm:grid-cols-2">{q.o.map((o,j)=><button key={j} disabled={submitted} onClick={()=>setAnswers(a=>({...a,[i]:j}))} className={cx("rounded-xl border p-3 text-left text-xs leading-5",answers[i]===j?"border-mint/50 bg-mint/10":"border-line bg-ink/30",submitted&&j===q.a?"border-mint bg-mint/10":submitted&&answers[i]===j&&j!==q.a?"border-rose-400/50 bg-rose-400/10":"")}>{String.fromCharCode(65+j)}. {o}</button>)}</div>{submitted&&<div className="mt-3 rounded-lg bg-ink/50 p-3"><div className={cx("text-xs font-bold",answers[i]===q.a?"text-mint":"text-rose-200")}>{answers[i]===q.a?"Correct":"Review this decision"}</div><p className="mt-1 text-xs leading-5 text-slate-300">{q.e}</p></div>}</Panel>)}</div>
    <div className="mt-5 flex flex-wrap items-center gap-3"><Btn onClick={submit} disabled={submitted||Object.keys(answers).length!==questions.length}>Evaluate diagnostic</Btn><Btn variant="ghost" onClick={()=>{setAnswers({});setSubmitted(false);}}>Retake</Btn>{submitted&&<span className="text-sm font-bold text-mint">Score: {score}/6 {score>=4?"· CO2 target met":"· Review the explanations and retry"}</span>}</div>
  </>;
}

export default App;
