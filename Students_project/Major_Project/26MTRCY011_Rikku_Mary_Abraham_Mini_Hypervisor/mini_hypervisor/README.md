# Mini Hypervisor Simulator (Module 3)

One simulated host + the hypervisor (VMM) managing VMs on it. Pure Python 3.9+, no dependencies.

```bash
python3 hypervisor_sim.py            # interactive prompt
python3 hypervisor_sim.py --demo     # scripted walkthrough (5 required scenarios + 4 bonus)
python3 test_hypervisor_sim.py       # 19 unit tests (or: python3 -m unittest -v)
```

Files: `hypervisor_sim.py` (the program), `test_hypervisor_sim.py` (tests), `transcript.txt` (output of `--demo`).

## Requirements → code

| # | Requirement | Where |
|---|---|---|
| 1 | Track total vs. used vCPU / memory | `Hypervisor.__init__`, `TOTAL_VCPU_CAPACITY`, `TOTAL_MEMORY_MB`; usage is *derived* from the VM list so counters can't drift |
| 2 | Create VM (name, vCPU, memory, optional disk) | `create_vm()` |
| 3 | Reject creation if memory exhausted | `create_vm()` → `_need_mem()` → `AdmissionDenied` |
| 4 | Lifecycle created→running→paused→stopped, delete | `start_vm` `pause_vm` `resume_vm` `stop_vm` `delete_vm` |
| 5 | Reject start/resume without free vCPU | `start_vm()`, `resume_vm()` → `_need_vcpu()` |
| 6 | vCPU overcommit ratio | `OVERCOMMIT_RATIO = 1.5`, `TOTAL_VCPU_CAPACITY = int(4 × 1.5) = 6` |
| 7 | Release the right resources per transition | pause: vCPU only; stop: vCPU + memory; delete: everything incl. disk |
| 8 | Templates | `save_template()`, `create_from_template()` |
| 9 | Utilization report | `host_status()` |
| 10 | CPU scheduling when VMs > cores | `tick()` |

## Going beyond the spec

* **Memory overcommit** (`overcommit mem 1.25`) with a ballooning-style `[warn]` when reservations exceed physical RAM.
* **Round-robin scheduler** that remembers whose turn is next (VMs that waited move to the front of the queue), plus `scheduler random`. Gang scheduling: all vCPUs of a VM run in the same tick.
* **CPU ready time**: per-VM `ready_ticks` and `READY%` in `list` / `info`.
* **Disk accounting**: capacity checked at create, kept while stopped, returned on delete.
* **Multiple hosts and `migrate`** (`add-host`, `use`, `host all`, live-migration style move with full admission checks on the target).
* **Persistence**: `save` / `load`, or `--state file.json` to auto-load on start and auto-save on quit.
* **Other**: `info`, `log`, `delete --force`, `delete-template`, `tick N`, `--script FILE`, tunable `--cores --memory --disk --overcommit`, helpful errors (`exit` → "use quit"), and three distinct reply tags: `[ok]`, `[denied]` (valid request, no capacity), `[error]` (invalid request).
* Design rule from real hypervisors: a VM may not have more vCPUs than the host has cores (it could never be scheduled).

A stopped VM gave up its memory, so **starting it again re-runs memory admission** — it can be denied if someone else took the space.

## Commands

Type `help` in the program. Core set: `create`, `start`, `pause`, `resume`, `stop`, `delete`, `list`, `host`, `tick`, `save-template`, `create-from-template`, `templates`, `help`, `quit`.

## Written explanations

**vCPU vs. physical core.** A physical core is real silicon that executes instructions. A vCPU is the virtual processor a guest OS sees and schedules its threads on; it is just a thread of work the hypervisor must map onto a physical core for some slice of time. The mapping is not one-to-one: a 4-core host can present 6 vCPUs (as here), and the guest cannot tell, because the hypervisor decides when each vCPU actually gets a core. A vCPU is therefore a *claim on CPU time*, a core is the *supply* of it.

**Why pausing releases CPU but not memory.** A paused VM executes nothing, so it needs no CPU time and its vCPUs can be handed to others. But its entire state (RAM contents, registers, device state) must stay exactly as it was so it can resume instantly where it left off. Freeing the memory would destroy that state, so the hypervisor keeps it resident. Only *stop* (power-off) discards the RAM image and returns memory; the virtual disk persists until *delete*. That is why `host` after `pause` shows vCPU falling (6/6 → 4/6) while memory stays at 6144 MB.

**Overcommitment vs. CPU ready time.** Overcommitting vCPUs bets that VMs rarely all want the CPU at once, so the same hardware serves more VMs and utilization rises (cheaper consumption of hardware). The price is contention: when demand exceeds cores, runnable vCPUs queue for a core. That waiting is *CPU ready time* — the VM wants to run but cannot — and it shows up as latency and jitter even though the guest reports itself as "busy" only part of the time. In `tick`, 6 vCPUs on 4 cores means one VM waits each round (≈33% ready time per VM under round-robin). Memory overcommit has a harsher failure mode: when guests really use it, the host must balloon or swap, which is far slower than waiting for a core.
