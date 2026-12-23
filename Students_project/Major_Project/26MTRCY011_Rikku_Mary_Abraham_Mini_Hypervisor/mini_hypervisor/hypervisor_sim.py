#!/usr/bin/env python3
"""
Mini Hypervisor Simulator  (Module 3 mini project)

Simulates a physical host and the hypervisor (VMM) that manages VMs on it:
  * admission control for vCPU (at start/resume) and memory (at create/start)
  * vCPU overcommitment (configurable ratio above physical cores)
  * VM lifecycle: created -> running -> paused -> stopped -> deleted
  * templates, utilization reporting, and a CPU scheduler (`tick`)

Beyond the base requirements this version also includes:
  * memory overcommitment with a ballooning-style warning
  * multiple hosts + `migrate` (live-migration style move of a reservation)
  * round-robin scheduler (default) or random scheduler, with CPU ready time
  * disk capacity tracking, an event log, and JSON persistence
  * `--demo`, `--script FILE` and `--state FILE` command-line modes

Run:  python3 hypervisor_sim.py          (interactive)
      python3 hypervisor_sim.py --demo   (scripted walkthrough)
Python 3.9+, standard library only.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shlex
import sys
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Callable, Dict, List, Optional

# --------------------------------------------------------------------------
# Configuration (requirement 1 and 6)
# --------------------------------------------------------------------------
TOTAL_PHYSICAL_CORES = 4
OVERCOMMIT_RATIO = 1.5                       # vCPU overcommit policy
TOTAL_VCPU_CAPACITY = int(TOTAL_PHYSICAL_CORES * OVERCOMMIT_RATIO)  # admission ceiling = 6
TOTAL_MEMORY_MB = 8192
TOTAL_DISK_GB = 500
MEM_OVERCOMMIT_RATIO = 1.0                   # 1.0 = no memory overcommit (extension)
DEFAULT_DISK_GB = 20
DEFAULT_HOST = "host1"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
STATE_VERSION = 1


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
class HypervisorError(Exception):
    """Invalid request (bad name, wrong lifecycle state, ...)."""


class AdmissionDenied(HypervisorError):
    """Request is valid but the host lacks the capacity for it."""


# --------------------------------------------------------------------------
# Data model (theory 09: resource spec + lifecycle state)
# --------------------------------------------------------------------------
class State(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"


@dataclass
class VM:
    name: str
    vcpus: int
    memory_mb: int
    disk_gb: int
    host: str
    state: State = State.CREATED
    cpu_ticks: int = 0          # ticks spent on a physical core
    ready_ticks: int = 0        # ticks spent runnable but WAITING (CPU ready time)
    from_template: Optional[str] = None

    @property
    def holds_memory(self) -> bool:
        """Memory stays reserved in every state except stopped."""
        return self.state != State.STOPPED

    @property
    def ready_pct(self) -> float:
        total = self.cpu_ticks + self.ready_ticks
        return 100.0 * self.ready_ticks / total if total else 0.0


@dataclass
class Template:                 # theory 10
    name: str
    vcpus: int
    memory_mb: int
    disk_gb: int
    source_vm: str = ""


@dataclass
class Host:
    name: str
    cores: int
    memory_mb: int
    disk_gb: int
    vcpu_ratio: float = OVERCOMMIT_RATIO
    mem_ratio: float = MEM_OVERCOMMIT_RATIO

    @property
    def vcpu_ceiling(self) -> int:
        return int(self.cores * self.vcpu_ratio)

    @property
    def mem_ceiling(self) -> int:
        return int(self.memory_mb * self.mem_ratio)


def pct(used: float, total: float) -> float:
    return 100.0 * used / total if total else 0.0


# --------------------------------------------------------------------------
# The hypervisor: the only layer allowed to allocate / reclaim resources
# --------------------------------------------------------------------------
class Hypervisor:
    def __init__(self, cores: int = TOTAL_PHYSICAL_CORES,
                 memory_mb: int = TOTAL_MEMORY_MB,
                 disk_gb: int = TOTAL_DISK_GB,
                 overcommit: float = OVERCOMMIT_RATIO,
                 mem_overcommit: float = MEM_OVERCOMMIT_RATIO,
                 seed: Optional[int] = None):
        self.hosts: Dict[str, Host] = {
            DEFAULT_HOST: Host(DEFAULT_HOST, cores, memory_mb, disk_gb,
                               overcommit, mem_overcommit)}
        self.current_host = DEFAULT_HOST
        self.vms: Dict[str, VM] = {}
        self.templates: Dict[str, Template] = {}
        self.run_queues: Dict[str, List[str]] = {DEFAULT_HOST: []}
        self.scheduler = "round-robin"
        self.tick_count = 0
        self.events: List[str] = []
        self._rng = random.Random(seed)

    # ---- helpers ---------------------------------------------------------
    def _log(self, msg: str) -> None:
        self.events.append(f"[tick {self.tick_count}] {msg}")
        del self.events[:-500]

    def _host(self, name: Optional[str] = None) -> Host:
        name = name or self.current_host
        if name not in self.hosts:
            raise HypervisorError(f"no such host '{name}'")
        return self.hosts[name]

    def _vm(self, name: str) -> VM:
        if name not in self.vms:
            raise HypervisorError(f"no such VM '{name}'")
        return self.vms[name]

    def _vms_on(self, host: str) -> List[VM]:
        return [v for v in self.vms.values() if v.host == host]

    def _check_name(self, name: str, what: str = "VM") -> None:
        if not NAME_RE.match(name):
            raise HypervisorError(
                f"invalid {what} name '{name}' (letters, digits, _ . - only)")

    def _enqueue(self, vm: VM) -> None:
        q = self.run_queues.setdefault(vm.host, [])
        if vm.name not in q:
            q.append(vm.name)

    def _dequeue(self, vm: VM) -> None:
        q = self.run_queues.get(vm.host, [])
        if vm.name in q:
            q.remove(vm.name)

    # ---- usage (derived from VMs, so counters can never drift) -----------
    def vcpu_committed(self, host: str) -> int:
        return sum(v.vcpus for v in self._vms_on(host) if v.state == State.RUNNING)

    def mem_reserved(self, host: str) -> int:
        return sum(v.memory_mb for v in self._vms_on(host) if v.holds_memory)

    def disk_allocated(self, host: str) -> int:
        return sum(v.disk_gb for v in self._vms_on(host))

    def _mem_warning(self, h: Host) -> str:
        used = self.mem_reserved(h.name)
        if used > h.memory_mb:
            return (f"\n[warn] memory overcommitted on {h.name}: {used} MB reserved on "
                    f"{h.memory_mb} MB physical. A real hypervisor would need ballooning, "
                    f"page sharing or swapping to cope if guests use it all.")
        return ""

    # ---- admission checks ------------------------------------------------
    def _need_mem(self, h: Host, mb: int) -> None:
        used = self.mem_reserved(h.name)
        if used + mb > h.mem_ceiling:
            raise AdmissionDenied(
                f"not enough memory on {h.name}: need {mb} MB, "
                f"{h.mem_ceiling - used} MB free of {h.mem_ceiling} MB ceiling.")

    def _need_vcpu(self, h: Host, n: int) -> None:
        used = self.vcpu_committed(h.name)
        if used + n > h.vcpu_ceiling:
            raise AdmissionDenied(
                f"not enough vCPU capacity on {h.name}: need {n}, "
                f"{h.vcpu_ceiling - used} free of {h.vcpu_ceiling} "
                f"({h.cores} cores x {h.vcpu_ratio:g} overcommit).")

    def _need_disk(self, h: Host, gb: int) -> None:
        used = self.disk_allocated(h.name)
        if used + gb > h.disk_gb:
            raise AdmissionDenied(
                f"not enough disk on {h.name}: need {gb} GB, {h.disk_gb - used} GB free.")

    # ---- requirement 2, 3: create ---------------------------------------
    def create_vm(self, name: str, vcpus: int, memory_mb: int,
                  disk_gb: Optional[int] = None, host: Optional[str] = None,
                  _template: Optional[str] = None) -> str:
        self._check_name(name)
        if name in self.vms:
            raise HypervisorError(f"a VM named '{name}' already exists")
        h = self._host(host)
        disk_gb = DEFAULT_DISK_GB if disk_gb is None else disk_gb
        if vcpus < 1 or memory_mb < 1 or disk_gb < 1:
            raise HypervisorError("vCPU, memory and disk must be positive numbers")
        if vcpus > h.cores:
            raise HypervisorError(
                f"{vcpus} vCPUs is more than the {h.cores} physical cores of {h.name}; "
                f"a VM could never be scheduled (hypervisors cap vCPUs at core count).")
        self._need_mem(h, memory_mb)      # memory is reserved at create time
        self._need_disk(h, disk_gb)
        vm = VM(name, vcpus, memory_mb, disk_gb, h.name, from_template=_template)
        self.vms[name] = vm
        self._log(f"created {name} on {h.name}")
        return (f"created {name} ({vcpus} vCPU, {memory_mb} MB, {disk_gb} GB disk) on {h.name}; "
                f"memory reserved, state=created. "
                f"Host memory now {self.mem_reserved(h.name)}/{h.memory_mb} MB."
                + self._mem_warning(h))

    # ---- requirement 4, 5, 7: lifecycle ----------------------------------
    def start_vm(self, name: str) -> str:
        vm = self._vm(name)
        h = self._host(vm.host)
        if vm.state in (State.RUNNING, State.PAUSED):
            hint = "use 'resume'" if vm.state == State.PAUSED else "already running"
            raise HypervisorError(f"{name} is {vm.state.value} ({hint})")
        if vm.state == State.STOPPED:     # stop released memory; re-reserve it
            self._need_mem(h, vm.memory_mb)
        self._need_vcpu(h, vm.vcpus)
        vm.state = State.RUNNING
        self._enqueue(vm)
        self._log(f"started {name}")
        return (f"started {name} (state=running, {vm.vcpus} vCPU committed). "
                f"Host vCPU now {self.vcpu_committed(h.name)}/{h.vcpu_ceiling}."
                + self._mem_warning(h))

    def pause_vm(self, name: str) -> str:
        vm = self._vm(name)
        if vm.state != State.RUNNING:
            raise HypervisorError(f"{name} is {vm.state.value}; only a running VM can be paused")
        vm.state = State.PAUSED
        self._dequeue(vm)
        self._log(f"paused {name}")
        h = self._host(vm.host)
        return (f"paused {name} (released {vm.vcpus} vCPU; {vm.memory_mb} MB memory still reserved). "
                f"Host vCPU now {self.vcpu_committed(h.name)}/{h.vcpu_ceiling}.")

    def resume_vm(self, name: str) -> str:
        vm = self._vm(name)
        if vm.state != State.PAUSED:
            raise HypervisorError(f"{name} is {vm.state.value}; only a paused VM can be resumed")
        h = self._host(vm.host)
        self._need_vcpu(h, vm.vcpus)
        vm.state = State.RUNNING
        self._enqueue(vm)
        self._log(f"resumed {name}")
        return (f"resumed {name} (state=running, {vm.vcpus} vCPU re-committed). "
                f"Host vCPU now {self.vcpu_committed(h.name)}/{h.vcpu_ceiling}.")

    def stop_vm(self, name: str) -> str:
        vm = self._vm(name)
        if vm.state == State.STOPPED:
            raise HypervisorError(f"{name} is already stopped")
        cpu = vm.vcpus if vm.state == State.RUNNING else 0
        self._dequeue(vm)
        vm.state = State.STOPPED
        self._log(f"stopped {name}")
        return (f"stopped {name} (released {cpu} vCPU and {vm.memory_mb} MB memory; "
                f"{vm.disk_gb} GB disk kept).")

    def delete_vm(self, name: str, force: bool = False) -> str:
        vm = self._vm(name)
        if vm.state in (State.RUNNING, State.PAUSED) and not force:
            raise HypervisorError(
                f"{name} is {vm.state.value}; stop it first (or use 'delete {name} --force')")
        cpu = vm.vcpus if vm.state == State.RUNNING else 0
        mem = vm.memory_mb if vm.holds_memory else 0
        self._dequeue(vm)
        del self.vms[name]
        self._log(f"deleted {name}")
        return (f"deleted '{name}'. Returned {cpu} vCPU, {mem} MB memory and "
                f"{vm.disk_gb} GB disk to host '{vm.host}'.")

    # ---- requirement 8: templates ----------------------------------------
    def save_template(self, vm_name: str, template_name: str) -> str:
        vm = self._vm(vm_name)
        self._check_name(template_name, "template")
        replaced = template_name in self.templates
        self.templates[template_name] = Template(
            template_name, vm.vcpus, vm.memory_mb, vm.disk_gb, vm_name)
        self._log(f"saved template {template_name}")
        return (f"saved template '{template_name}' ({vm.vcpus} vCPU, {vm.memory_mb} MB, "
                f"{vm.disk_gb} GB) from {vm_name}" + (" (replaced existing)" if replaced else "") + ".")

    def create_from_template(self, template_name: str, new_name: str,
                             host: Optional[str] = None) -> str:
        if template_name not in self.templates:
            raise HypervisorError(f"no such template '{template_name}'")
        t = self.templates[template_name]
        msg = self.create_vm(new_name, t.vcpus, t.memory_mb, t.disk_gb, host, _template=template_name)
        return msg.replace(f"created {new_name}", f"created {new_name} from template '{template_name}'", 1)

    def delete_template(self, template_name: str) -> str:
        if template_name not in self.templates:
            raise HypervisorError(f"no such template '{template_name}'")
        del self.templates[template_name]
        return f"deleted template '{template_name}'."

    # ---- requirement 9: utilization --------------------------------------
    def host_status(self, name: Optional[str] = None, header: bool = True) -> str:
        h = self._host(name)
        cpu, mem, dsk = self.vcpu_committed(h.name), self.mem_reserved(h.name), self.disk_allocated(h.name)
        vms = self._vms_on(h.name)
        count = lambda s: sum(1 for v in vms if v.state == s)
        L = []
        if header:
            L.append(f"Host '{h.name}'")
        L.append(f"Physical cores:        {h.cores}")
        L.append(f"vCPU admission ceiling: {h.vcpu_ceiling} ({h.cores} cores x {h.vcpu_ratio:g} overcommit ratio)")
        L.append(f"vCPU committed (running VMs): {cpu} / {h.vcpu_ceiling}  -> utilization {pct(cpu, h.vcpu_ceiling):.1f}%")
        L.append(f"Memory reserved:       {mem} / {h.memory_mb} MB  -> utilization {pct(mem, h.memory_mb):.1f}%")
        if h.mem_ratio != 1.0:
            L.append(f"Memory admission ceiling: {h.mem_ceiling} MB ({h.mem_ratio:g}x memory overcommit)")
        L.append(f"Disk allocated:        {dsk} / {h.disk_gb} GB  -> utilization {pct(dsk, h.disk_gb):.1f}%")
        L.append(f"VMs: {len(vms)} total  (running {count(State.RUNNING)}, paused {count(State.PAUSED)}, "
                 f"created {count(State.CREATED)}, stopped {count(State.STOPPED)})")
        if cpu > h.cores:
            L.append(f"[note] vCPU OVERCOMMITTED: {cpu} vCPUs running on {h.cores} cores "
                     f"({cpu / h.cores:.2f}x). VMs will queue for CPU - run 'tick' to see it.")
        if mem > h.memory_mb:
            L.append(f"[note] MEMORY OVERCOMMITTED: {mem} MB reserved on {h.memory_mb} MB physical "
                     f"({mem / h.memory_mb:.2f}x). Ballooning/swapping would be needed under pressure.")
        return "\n".join(L)

    def hosts_summary(self) -> str:
        rows = [f"{'HOST':<10}{'CORES':>6}{'vCPU':>10}{'vCPU%':>8}{'MEM(MB)':>16}{'MEM%':>7}{'VMS':>5}"]
        for h in self.hosts.values():
            c, m = self.vcpu_committed(h.name), self.mem_reserved(h.name)
            star = "*" if h.name == self.current_host else " "
            rows.append(f"{h.name + star:<10}{h.cores:>6}{f'{c}/{h.vcpu_ceiling}':>10}"
                        f"{pct(c, h.vcpu_ceiling):>7.0f}%{f'{m}/{h.memory_mb}':>16}"
                        f"{pct(m, h.memory_mb):>6.0f}%{len(self._vms_on(h.name)):>5}")
        rows.append("(* = current host used by 'create')")
        return "\n".join(rows)

    # ---- requirement 10: CPU scheduling ----------------------------------
    def tick(self, count: int = 1) -> str:
        out: List[str] = []
        for _ in range(count):
            self.tick_count += 1
            out.append(f"--- tick {self.tick_count} (scheduler: {self.scheduler}) ---")
            for h in self.hosts.values():
                out.extend(self._tick_host(h))
        return "\n".join(out)

    def _tick_host(self, h: Host) -> List[str]:
        queue = self.run_queues.setdefault(h.name, [])
        if not queue:
            return [f"{h.name}: no running VMs - all {h.cores} cores idle"]
        order = list(queue)
        if self.scheduler == "random":
            self._rng.shuffle(order)
        free = list(range(h.cores))
        on_cpu: List[str] = []
        waiting: List[str] = []
        lines = [f"{h.name}: {len(queue)} running VM(s), {sum(self.vms[n].vcpus for n in queue)} vCPU "
                 f"competing for {h.cores} cores"]
        for n in order:                       # gang scheduling: all vCPUs of a VM at once
            vm = self.vms[n]
            if vm.vcpus <= len(free):
                cores = [free.pop(0) for _ in range(vm.vcpus)]
                vm.cpu_ticks += 1
                on_cpu.append(n)
                lines.append(f"  {n:<10}{vm.vcpus} vCPU  RUNNING on core(s) {cores}")
            else:
                vm.ready_ticks += 1
                waiting.append(n)
        for n in waiting:
            vm = self.vms[n]
            lines.append(f"  {n:<10}{vm.vcpus} vCPU  WAITING  (CPU ready: {vm.ready_ticks} tick(s) so far)")
        # round-robin fairness: VMs that waited go to the FRONT of the queue next time
        self.run_queues[h.name] = waiting + [n for n in queue if n in on_cpu]
        lines.append(f"  cores busy {h.cores - len(free)}/{h.cores}, {len(waiting)} VM(s) waiting")
        return lines

    def set_scheduler(self, kind: str) -> str:
        if kind not in ("round-robin", "random"):
            raise HypervisorError("scheduler must be 'round-robin' or 'random'")
        self.scheduler = kind
        return f"scheduler set to {kind}."

    # ---- extensions: overcommit tuning, hosts, migration -----------------
    def set_overcommit(self, kind: str, ratio: float) -> str:
        h = self._host()
        if ratio < 1.0:
            raise HypervisorError("overcommit ratio must be >= 1.0")
        if kind == "vcpu":
            new = int(h.cores * ratio)
            if new < self.vcpu_committed(h.name):
                raise AdmissionDenied(f"{self.vcpu_committed(h.name)} vCPU already committed; "
                                      f"ceiling {new} would be too low.")
            h.vcpu_ratio = ratio
            return f"{h.name}: vCPU overcommit ratio is now {ratio:g} (ceiling {h.vcpu_ceiling})."
        if kind == "mem":
            new = int(h.memory_mb * ratio)
            if new < self.mem_reserved(h.name):
                raise AdmissionDenied(f"{self.mem_reserved(h.name)} MB already reserved; "
                                      f"ceiling {new} MB would be too low.")
            h.mem_ratio = ratio
            return (f"{h.name}: memory overcommit ratio is now {ratio:g} "
                    f"(ceiling {h.mem_ceiling} MB on {h.memory_mb} MB physical)." + self._mem_warning(h))
        raise HypervisorError("kind must be 'vcpu' or 'mem'")

    def add_host(self, name: str, cores: int, memory_mb: int, disk_gb: int) -> str:
        self._check_name(name, "host")
        if name in self.hosts:
            raise HypervisorError(f"host '{name}' already exists")
        if min(cores, memory_mb, disk_gb) < 1:
            raise HypervisorError("cores, memory and disk must be positive")
        self.hosts[name] = Host(name, cores, memory_mb, disk_gb)
        self.run_queues[name] = []
        return f"added host '{name}' ({cores} cores, {memory_mb} MB, {disk_gb} GB)."

    def use_host(self, name: str) -> str:
        self._host(name)
        self.current_host = name
        return f"new VMs will now be created on '{name}'."

    def migrate_vm(self, name: str, target: str) -> str:
        vm = self._vm(name)
        src, dst = self._host(vm.host), self._host(target)
        if src.name == dst.name:
            raise HypervisorError(f"{name} is already on {dst.name}")
        if vm.vcpus > dst.cores:
            raise HypervisorError(f"{dst.name} has only {dst.cores} cores; {name} needs {vm.vcpus} vCPU")
        if vm.holds_memory:
            self._need_mem(dst, vm.memory_mb)
        if vm.state == State.RUNNING:
            self._need_vcpu(dst, vm.vcpus)
        self._need_disk(dst, vm.disk_gb)
        steps = ""
        if vm.state in (State.RUNNING, State.PAUSED):
            steps = (f" Live migration: pre-copied {vm.memory_mb} MB of memory while {vm.state.value}, "
                     f"brief stop-and-copy, switched over.")
        self._dequeue(vm)
        vm.host = dst.name
        if vm.state == State.RUNNING:
            self._enqueue(vm)
        self._log(f"migrated {name} {src.name}->{dst.name}")
        return f"migrated {name} from {src.name} to {dst.name} (state={vm.state.value}).{steps}" + self._mem_warning(dst)

    # ---- reporting -------------------------------------------------------
    def list_vms(self) -> str:
        if not self.vms:
            return "(no VMs)"
        rows = [f"{'NAME':<12}{'HOST':<8}{'STATE':<9}{'vCPU':>5}{'MEM(MB)':>9}{'DISK(GB)':>10}{'READY%':>8}"]
        for v in self.vms.values():
            rows.append(f"{v.name:<12}{v.host:<8}{v.state.value:<9}{v.vcpus:>5}{v.memory_mb:>9}"
                        f"{v.disk_gb:>10}{v.ready_pct:>7.0f}%")
        return "\n".join(rows)

    def list_templates(self) -> str:
        if not self.templates:
            return "(no templates)"
        rows = [f"{'TEMPLATE':<14}{'vCPU':>5}{'MEM(MB)':>9}{'DISK(GB)':>10}  FROM"]
        for t in self.templates.values():
            rows.append(f"{t.name:<14}{t.vcpus:>5}{t.memory_mb:>9}{t.disk_gb:>10}  {t.source_vm}")
        return "\n".join(rows)

    def vm_info(self, name: str) -> str:
        v = self._vm(name)
        return "\n".join([
            f"VM '{v.name}'",
            f"  state:          {v.state.value}",
            f"  host:           {v.host}",
            f"  spec:           {v.vcpus} vCPU, {v.memory_mb} MB, {v.disk_gb} GB disk",
            f"  holds vCPU:     {'yes' if v.state == State.RUNNING else 'no'}",
            f"  holds memory:   {'yes' if v.holds_memory else 'no'}",
            f"  from template:  {v.from_template or '-'}",
            f"  CPU ticks:      {v.cpu_ticks} on core, {v.ready_ticks} waiting "
            f"(CPU ready time {v.ready_pct:.0f}%)"])

    def event_log(self, n: int = 20) -> str:
        return "\n".join(self.events[-n:]) or "(no events)"

    # ---- persistence -----------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "version": STATE_VERSION, "current_host": self.current_host,
            "scheduler": self.scheduler, "tick_count": self.tick_count,
            "hosts": [asdict(h) for h in self.hosts.values()],
            "vms": [{**asdict(v), "state": v.state.value} for v in self.vms.values()],
            "templates": [asdict(t) for t in self.templates.values()],
            "run_queues": self.run_queues, "events": self.events,
        }

    def load_dict(self, d: dict) -> None:
        if d.get("version") != STATE_VERSION:
            raise HypervisorError("unsupported state file version")
        self.hosts = {h["name"]: Host(**h) for h in d["hosts"]}
        self.vms = {v["name"]: VM(**{**v, "state": State(v["state"])}) for v in d["vms"]}
        self.templates = {t["name"]: Template(**t) for t in d["templates"]}
        self.run_queues = {h: list(d.get("run_queues", {}).get(h, [])) for h in self.hosts}
        self.current_host = d["current_host"]
        self.scheduler, self.tick_count = d["scheduler"], d["tick_count"]
        self.events = list(d.get("events", []))

    def save_state(self, path: str) -> str:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        return f"saved {len(self.vms)} VM(s), {len(self.templates)} template(s), {len(self.hosts)} host(s) to {path}."

    def load_state(self, path: str) -> str:
        try:
            with open(path, encoding="utf-8") as f:
                self.load_dict(json.load(f))
        except FileNotFoundError:
            raise HypervisorError(f"no such file '{path}'")
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            raise HypervisorError(f"could not read state file: {e}")
        return f"loaded {len(self.vms)} VM(s), {len(self.templates)} template(s), {len(self.hosts)} host(s) from {path}."


# --------------------------------------------------------------------------
# Command shell
# --------------------------------------------------------------------------
class Quit(Exception):
    pass


def _int(s: str, what: str) -> int:
    try:
        return int(s)
    except ValueError:
        raise HypervisorError(f"{what} must be a whole number, got '{s}'")


def _float(s: str, what: str) -> float:
    try:
        return float(s)
    except ValueError:
        raise HypervisorError(f"{what} must be a number, got '{s}'")


class Shell:
    def __init__(self, hv: Hypervisor):
        self.hv = hv
        ok = lambda s: "[ok] " + s
        hv_ = hv
        # name: (min_args, max_args, usage, description, handler)
        self.commands: Dict[str, tuple] = {
            "create": (3, 4, "create NAME VCPU MEMORY_MB [DISK_GB]", "Create a VM (state: created)",
                       lambda a: ok(hv_.create_vm(a[0], _int(a[1], "VCPU"), _int(a[2], "MEMORY_MB"),
                                                  _int(a[3], "DISK_GB") if len(a) > 3 else None))),
            "start": (1, 1, "start NAME", "Start a VM (state -> running)", lambda a: ok(hv_.start_vm(a[0]))),
            "pause": (1, 1, "pause NAME", "Pause a running VM (vCPU released, memory kept)",
                      lambda a: ok(hv_.pause_vm(a[0]))),
            "resume": (1, 1, "resume NAME", "Resume a paused VM", lambda a: ok(hv_.resume_vm(a[0]))),
            "stop": (1, 1, "stop NAME", "Stop a VM; releases vCPU AND memory", lambda a: ok(hv_.stop_vm(a[0]))),
            "delete": (1, 2, "delete NAME [--force]", "Permanently remove a VM",
                       lambda a: ok(hv_.delete_vm(a[0], force=len(a) > 1 and a[1] == "--force"))),
            "list": (0, 0, "list", "List all VMs and their state", lambda a: hv_.list_vms()),
            "info": (1, 1, "info NAME", "Detail view of one VM incl. CPU ready time", lambda a: hv_.vm_info(a[0])),
            "host": (0, 1, "host [NAME|all]", "Show host capacity and utilization",
                     lambda a: hv_.hosts_summary() if a and a[0] == "all" else hv_.host_status(a[0] if a else None)),
            "tick": (0, 1, "tick [N]", "Simulate N rounds of CPU scheduling (default 1)",
                     lambda a: hv_.tick(_int(a[0], "N") if a else 1)),
            "scheduler": (1, 1, "scheduler round-robin|random", "Choose the CPU scheduling policy",
                          lambda a: ok(hv_.set_scheduler(a[0]))),
            "save-template": (2, 2, "save-template VM_NAME TEMPLATE_NAME", "Save a VM's spec as a template",
                              lambda a: ok(hv_.save_template(a[0], a[1]))),
            "create-from-template": (2, 2, "create-from-template TEMPLATE NEWNAME", "Create a VM from a template",
                                     lambda a: ok(hv_.create_from_template(a[0], a[1]))),
            "templates": (0, 0, "templates", "List saved templates", lambda a: hv_.list_templates()),
            "delete-template": (1, 1, "delete-template NAME", "Remove a template",
                                lambda a: ok(hv_.delete_template(a[0]))),
            "overcommit": (2, 2, "overcommit vcpu|mem RATIO", "Change overcommit ratio of the current host",
                           lambda a: ok(hv_.set_overcommit(a[0], _float(a[1], "RATIO")))),
            "add-host": (4, 4, "add-host NAME CORES MEMORY_MB DISK_GB", "Add a second simulated host",
                         lambda a: ok(hv_.add_host(a[0], _int(a[1], "CORES"), _int(a[2], "MEMORY_MB"), _int(a[3], "DISK_GB")))),
            "use": (1, 1, "use HOST", "Choose which host 'create' places VMs on", lambda a: ok(hv_.use_host(a[0]))),
            "migrate": (2, 2, "migrate NAME HOST", "Move a VM (and its reservation) to another host",
                        lambda a: ok(hv_.migrate_vm(a[0], a[1]))),
            "log": (0, 1, "log [N]", "Show the last N events (default 20)",
                    lambda a: hv_.event_log(_int(a[0], "N") if a else 20)),
            "save": (0, 1, "save [FILE]", "Save state to JSON (default hypervisor_state.json)",
                     lambda a: ok(hv_.save_state(a[0] if a else "hypervisor_state.json"))),
            "load": (0, 1, "load [FILE]", "Load state from JSON", lambda a: ok(hv_.load_state(a[0] if a else "hypervisor_state.json"))),
            "help": (0, 0, "help", "Show this list", lambda a: self.help_text()),
            "quit": (0, 0, "quit", "Leave the simulator", self._quit),
        }

    def _quit(self, a):
        raise Quit()

    def help_text(self) -> str:
        w = max(len(c[2]) for c in self.commands.values())
        return "Commands:\n" + "\n".join(f"  {c[2]:<{w}}  {c[3]}" for c in self.commands.values())

    def execute(self, line: str) -> Optional[str]:
        line = line.strip()
        if not line or line.startswith("#"):
            return None
        try:
            parts = shlex.split(line)
        except ValueError as e:
            return f"[error] could not parse input: {e}"
        cmd, args = parts[0].lower(), parts[1:]
        if cmd not in self.commands:
            hint = " ('exit' is not a command - use 'quit')" if cmd == "exit" else ""
            return f"Unrecognized command '{parts[0]}'. Type 'help' for the list.{hint}"
        lo, hi, usage, _, fn = self.commands[cmd]
        if not lo <= len(args) <= hi:
            return f"[error] usage: {usage}"
        try:
            return fn(args)
        except AdmissionDenied as e:
            return f"[denied] {e}"
        except HypervisorError as e:
            return f"[error] {e}"

    def banner(self) -> str:
        return ("Mini Hypervisor Simulator (Module 3). Type 'help' for commands.\n"
                + self.hv.host_status(header=False))


# --------------------------------------------------------------------------
# Scripted demo (the five required scenarios + the extensions)
# --------------------------------------------------------------------------
DEMO = """
# ===== Scenario 1: overcommit - 3 VMs x 2 vCPU on 4 cores =====
create web1 2 2048
create web2 2 2048
create db1 2 2048
start web1
start web2
start db1
host
tick
# ===== Scenario 2: pause releases vCPU but NOT memory =====
pause web2
host
# ===== Scenario 3: admission control denies a VM that needs more memory than is free =====
create bigvm 2 4096
# ===== Scenario 4: template -> new VM =====
save-template web1 small-web
create-from-template small-web web3
templates
list
# ===== Scenario 5: stop + delete returns everything to the pool =====
start web3
host
stop web3
delete web3
host
# ===== BONUS A: round-robin fairness + CPU ready time =====
resume web2
tick 4
info web2
# ===== BONUS B: memory overcommit with a ballooning warning =====
overcommit mem 1.25
create cache1 2 2048
create cache2 1 2048
create cache3 1 2048
host
# ===== BONUS C: second host + live migration =====
add-host host2 4 8192 500
migrate web1 host2
host all
tick
# ===== BONUS D: persistence =====
save hypervisor_state.json
load hypervisor_state.json
log 6
"""


def run_script(shell: Shell, lines: List[str], echo: bool = True) -> None:
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            print(f"\n{s}")
            continue
        if echo:
            print(f"hypervisor> {s}")
        try:
            out = shell.execute(s)
        except Quit:
            return
        if out:
            print(out)


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Mini Hypervisor Simulator")
    p.add_argument("--cores", type=int, default=TOTAL_PHYSICAL_CORES)
    p.add_argument("--memory", type=int, default=TOTAL_MEMORY_MB, help="host memory in MB")
    p.add_argument("--disk", type=int, default=TOTAL_DISK_GB, help="host disk in GB")
    p.add_argument("--overcommit", type=float, default=OVERCOMMIT_RATIO)
    p.add_argument("--mem-overcommit", type=float, default=MEM_OVERCOMMIT_RATIO)
    p.add_argument("--seed", type=int, default=None, help="seed for the random scheduler")
    p.add_argument("--state", help="JSON file to load on start and save on quit")
    p.add_argument("--script", help="run commands from a file, then exit")
    p.add_argument("--demo", action="store_true", help="run the scripted demonstration")
    args = p.parse_args(argv)

    hv = Hypervisor(args.cores, args.memory, args.disk, args.overcommit, args.mem_overcommit, args.seed)
    shell = Shell(hv)
    if args.state:
        try:
            print(f"[ok] {hv.load_state(args.state)}")
        except HypervisorError:
            print(f"(no existing state at {args.state}; starting fresh)")

    print(shell.banner())
    if args.demo:
        run_script(shell, DEMO.splitlines())
        return 0
    if args.script:
        with open(args.script, encoding="utf-8") as f:
            run_script(shell, f.read().splitlines())
        return 0

    try:
        while True:
            try:
                line = input("hypervisor> ")
            except EOFError:
                print()
                break
            try:
                out = shell.execute(line)
            except Quit:
                break
            if out:
                print(out)
    except KeyboardInterrupt:
        print("\n(interrupted)")
    if args.state:
        print(f"[ok] {hv.save_state(args.state)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
