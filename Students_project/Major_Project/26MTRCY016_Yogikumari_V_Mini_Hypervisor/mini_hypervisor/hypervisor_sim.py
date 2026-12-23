"""
Mini Hypervisor Simulator (Module 3: Virtualization)

One simulated physical host + the hypervisor (VMM) that manages VMs on it.
No network, no Docker, no cloud: just a CPU/memory pool, a prompt and your VMs.

Admission control happens at two moments:
  * MEMORY is reserved when a VM is created (and re-reserved when a stopped VM is started again)
  * vCPU   is committed only while a VM is running (start / resume)
"""

# ----------------------------------------------------------------- host configuration
PHYSICAL_CORES = 4
OVERCOMMIT_RATIO = 1.5                                       # vCPU may exceed cores by this factor
TOTAL_VCPU_CAPACITY = int(PHYSICAL_CORES * OVERCOMMIT_RATIO)  # admission ceiling = 6
TOTAL_MEMORY_MB = 8192
DEFAULT_DISK_GB = 10

# VM lifecycle states
CREATED, RUNNING, PAUSED, STOPPED = "created", "running", "paused", "stopped"


class VM:
    """A VM = a resource spec (vcpu, memory, disk) + a lifecycle state."""

    def __init__(self, name, vcpu, memory_mb, disk_gb):
        self.name = name
        self.vcpu = vcpu
        self.memory_mb = memory_mb
        self.disk_gb = disk_gb
        self.state = CREATED
        self.memory_reserved = True   # memory is reserved from the moment of creation
        self.ready_ticks = 0          # CPU ready time: ticks spent waiting for a core
        self.run_ticks = 0


class HypervisorError(Exception):
    """Raised when an operation is denied (admission control or invalid lifecycle step)."""


class Hypervisor:
    def __init__(self):
        self.vms = {}
        self.templates = {}
        self.rr_next = 0   # round-robin pointer: whose turn is next in tick()
        self.last_tick = []  # result of the latest tick, used by the web dashboard

    # ------------------------------------------------------------- resource accounting
    @property
    def vcpu_used(self):
        return sum(v.vcpu for v in self.vms.values() if v.state == RUNNING)

    @property
    def memory_used(self):
        return sum(v.memory_mb for v in self.vms.values() if v.memory_reserved)

    def _get(self, name):
        if name not in self.vms:
            raise HypervisorError(f"no VM named '{name}'")
        return self.vms[name]

    # ------------------------------------------------------------- create / lifecycle
    def create_vm(self, name, vcpu, memory_mb, disk_gb=DEFAULT_DISK_GB):
        if name in self.vms:
            raise HypervisorError(f"a VM named '{name}' already exists")
        if vcpu < 1 or memory_mb < 1 or disk_gb < 1:
            raise HypervisorError("vCPU, memory and disk must be positive numbers")
        if vcpu > TOTAL_VCPU_CAPACITY:
            raise HypervisorError(f"{vcpu} vCPU can never fit (admission ceiling is {TOTAL_VCPU_CAPACITY})")
        free = TOTAL_MEMORY_MB - self.memory_used
        if memory_mb > free:
            raise HypervisorError(f"'{name}' needs {memory_mb} MB but only {free} MB is free")
        self.vms[name] = VM(name, vcpu, memory_mb, disk_gb)
        return self.vms[name]

    def start_vm(self, name):
        vm = self._get(name)
        if vm.state == RUNNING:
            raise HypervisorError(f"'{name}' is already running")
        if vm.state == PAUSED:
            raise HypervisorError(f"'{name}' is paused; use 'resume {name}'")
        if not vm.memory_reserved:  # stopped VM gave its memory back; it must be re-admitted
            free = TOTAL_MEMORY_MB - self.memory_used
            if vm.memory_mb > free:
                raise HypervisorError(f"'{name}' needs {vm.memory_mb} MB again but only {free} MB is free")
        self._admit_vcpu(vm)
        vm.memory_reserved = True
        vm.state = RUNNING
        return vm

    def _admit_vcpu(self, vm):
        free = TOTAL_VCPU_CAPACITY - self.vcpu_used
        if vm.vcpu > free:
            raise HypervisorError(
                f"'{vm.name}' needs {vm.vcpu} vCPU but only {free} of {TOTAL_VCPU_CAPACITY} is free")

    def pause_vm(self, name):
        vm = self._get(name)
        if vm.state != RUNNING:
            raise HypervisorError(f"only a running VM can be paused ('{name}' is {vm.state})")
        vm.state = PAUSED   # vCPU released (state no longer RUNNING); memory stays reserved
        return vm

    def resume_vm(self, name):
        vm = self._get(name)
        if vm.state != PAUSED:
            raise HypervisorError(f"only a paused VM can be resumed ('{name}' is {vm.state})")
        self._admit_vcpu(vm)  # while paused, others may have taken the vCPU capacity
        vm.state = RUNNING
        return vm

    def stop_vm(self, name):
        vm = self._get(name)
        if vm.state == STOPPED:
            raise HypervisorError(f"'{name}' is already stopped")
        vm.state = STOPPED          # releases vCPU...
        vm.memory_reserved = False  # ...and memory
        return vm

    def delete_vm(self, name):
        vm = self._get(name)
        if vm.state in (RUNNING, PAUSED):
            raise HypervisorError(f"'{name}' is {vm.state}; stop it before deleting")
        del self.vms[name]          # created VMs also give back their reserved memory
        return vm

    # ------------------------------------------------------------- templates
    def save_template(self, vm_name, template_name):
        vm = self._get(vm_name)
        self.templates[template_name] = {"vcpu": vm.vcpu, "memory_mb": vm.memory_mb, "disk_gb": vm.disk_gb}

    def create_from_template(self, template_name, new_name):
        if template_name not in self.templates:
            raise HypervisorError(f"no template named '{template_name}'")
        t = self.templates[template_name]
        return self.create_vm(new_name, t["vcpu"], t["memory_mb"], t["disk_gb"])

    # ------------------------------------------------------------- reporting
    def host_status(self):
        vu, mu = self.vcpu_used, self.memory_used
        lines = [
            f"Physical cores:        {PHYSICAL_CORES}",
            f"vCPU admission ceiling: {TOTAL_VCPU_CAPACITY} ({PHYSICAL_CORES} cores x {OVERCOMMIT_RATIO} overcommit ratio)",
            f"vCPU committed (running VMs): {vu} / {TOTAL_VCPU_CAPACITY}  -> utilization {100 * vu / TOTAL_VCPU_CAPACITY:.1f}%",
            f"Memory reserved:       {mu} / {TOTAL_MEMORY_MB} MB  -> utilization {100 * mu / TOTAL_MEMORY_MB:.1f}%",
        ]
        if vu > PHYSICAL_CORES:
            lines.append(f"NOTE: OVERCOMMITTED - {vu} vCPU are running on only {PHYSICAL_CORES} physical cores "
                         f"({vu / PHYSICAL_CORES:.2f}x). Some VMs will have to wait for a core (CPU ready time).")
        return "\n".join(lines)

    def list_vms(self):
        if not self.vms:
            return "(no VMs)"
        rows = [f"{'NAME':<10}{'STATE':<10}{'vCPU':<6}{'MEM(MB)':<9}{'DISK(GB)':<9}{'MEM HELD':<9}{'READY TICKS'}"]
        for v in self.vms.values():
            rows.append(f"{v.name:<10}{v.state:<10}{v.vcpu:<6}{v.memory_mb:<9}{v.disk_gb:<9}"
                        f"{'yes' if v.memory_reserved else 'no':<9}{v.ready_ticks}")
        return "\n".join(rows)

    def list_templates(self):
        if not self.templates:
            return "(no templates)"
        return "\n".join(f"{n}: {t['vcpu']} vCPU, {t['memory_mb']} MB, {t['disk_gb']} GB disk"
                         for n, t in self.templates.items())

    # ------------------------------------------------------------- CPU scheduling
    def tick(self):
        """One scheduling round: running VMs compete for PHYSICAL cores, round-robin.
        A VM runs only if ALL its vCPU fit on free cores; otherwise it WAITS (CPU ready time)."""
        running = [v for v in self.vms.values() if v.state == RUNNING]
        self.last_tick = []
        if not running:
            return "No running VMs - nothing to schedule."
        start = self.rr_next % len(running)
        order = running[start:] + running[:start]
        cores_left, out, first_waiting = PHYSICAL_CORES, [], None
        for vm in order:
            if vm.vcpu <= cores_left:
                cores_left -= vm.vcpu
                vm.run_ticks += 1
                self.last_tick.append({"name": vm.name, "vcpu": vm.vcpu, "running": True})
                out.append(f"  {vm.name:<8} RUNNING on {vm.vcpu} core(s)")
            else:
                vm.ready_ticks += 1
                self.last_tick.append({"name": vm.name, "vcpu": vm.vcpu, "running": False})
                out.append(f"  {vm.name:<8} WAITING for a core (CPU ready time: {vm.ready_ticks} tick(s))")
                if first_waiting is None:
                    first_waiting = running.index(vm)
        # the VM that waited gets first turn next round (fairness)
        self.rr_next = first_waiting if first_waiting is not None else 0
        header = f"tick: {PHYSICAL_CORES - cores_left}/{PHYSICAL_CORES} physical cores busy"
        return header + "\n" + "\n".join(out)


# ----------------------------------------------------------------- command interface
HELP = """Commands:
  create NAME VCPU MEMORY_MB [DISK_GB]   Create a VM (state: created)
  start NAME                             Start a VM (state -> running)
  pause NAME                             Pause a running VM (vCPU released, memory kept)
  resume NAME                            Resume a paused VM (state -> running)
  stop NAME                              Stop a VM; releases vCPU and memory
  delete NAME                            Permanently remove a VM
  list                                   List all VMs and their state
  host                                   Show host capacity and utilization
  tick                                   Simulate one round of CPU scheduling
  save-template VM_NAME TEMPLATE_NAME    Save a VM's spec as a template
  create-from-template TEMPLATE NEWNAME  Create a new VM from a saved template
  templates                              List saved templates
  help / quit                            Show commands / leave"""

BANNER = "Mini Hypervisor Simulator (Module 3). Type 'help' for commands."


def execute(hv, line):
    """Run one command line; returns the text to print, or None to quit."""
    parts = line.split()
    if not parts:
        return ""
    cmd, args = parts[0].lower(), parts[1:]
    try:
        if cmd == "quit":
            return None
        if cmd == "help":
            return HELP
        if cmd == "host":
            return hv.host_status()
        if cmd == "list":
            return hv.list_vms()
        if cmd == "tick":
            return hv.tick()
        if cmd == "templates":
            return hv.list_templates()
        if cmd == "create" and len(args) in (3, 4):
            nums = [int(a) for a in args[1:]]
            v = hv.create_vm(args[0], *nums)
            return (f"[ok] created {v.name} ({v.vcpu} vCPU, {v.memory_mb} MB, {v.disk_gb} GB disk) "
                    f"- memory reserved, state: created")
        if cmd == "start" and len(args) == 1:
            v = hv.start_vm(args[0])
            return f"[ok] started {v.name} - {v.vcpu} vCPU committed, state: running"
        if cmd == "pause" and len(args) == 1:
            v = hv.pause_vm(args[0])
            return f"[ok] paused {v.name} - vCPU released, memory still reserved"
        if cmd == "resume" and len(args) == 1:
            v = hv.resume_vm(args[0])
            return f"[ok] resumed {v.name} - state: running"
        if cmd == "stop" and len(args) == 1:
            v = hv.stop_vm(args[0])
            return f"[ok] stopped {v.name} - vCPU and memory released"
        if cmd == "delete" and len(args) == 1:
            v = hv.delete_vm(args[0])
            return f"[ok] deleted '{v.name}'. Its resources are back in the pool."
        if cmd == "save-template" and len(args) == 2:
            hv.save_template(*args)
            t = hv.templates[args[1]]
            return f"[ok] saved template '{args[1]}' ({t['vcpu']} vCPU, {t['memory_mb']} MB, {t['disk_gb']} GB)"
        if cmd == "create-from-template" and len(args) == 2:
            v = hv.create_from_template(*args)
            return f"[ok] created {v.name} from template '{args[0]}' ({v.vcpu} vCPU, {v.memory_mb} MB)"
        if cmd in ("create", "start", "pause", "resume", "stop", "delete", "save-template", "create-from-template"):
            return f"[error] wrong arguments for '{cmd}'. Type 'help' to see the usage."
        return f"Unrecognized command: '{cmd}'. Type 'help'."
    except ValueError:
        return "[error] vCPU, memory and disk must be whole numbers."
    except HypervisorError as e:
        return f"[denied] {e}"


def main():
    hv = Hypervisor()
    print(BANNER)
    print(hv.host_status())
    while True:
        try:
            line = input("hypervisor> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        out = execute(hv, line)
        if out is None:
            print("Bye.")
            break
        if out:
            print(out)


if __name__ == "__main__":
    main()
