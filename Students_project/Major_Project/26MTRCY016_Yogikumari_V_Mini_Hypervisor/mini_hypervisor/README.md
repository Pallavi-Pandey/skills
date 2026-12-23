# Mini Hypervisor Simulator (Distributed Computing, Module 3)

A small Python program that simulates one physical host (4 cores, 8192 MB) and the hypervisor that manages
virtual machines on it: VM lifecycle, admission control, vCPU overcommitment, templates, utilization and CPU scheduling.
No dependencies. Python 3.9+.

## Run
    python hypervisor_sim.py        (use `python3` on Mac/Linux; type one command at a time; `quit` to leave)
    python demo.py                  (replays the five required scenarios automatically)
    python dashboard.py             (optional visual dashboard at http://localhost:8000; same rules, no libraries)

## Files
- `hypervisor_sim.py`: the simulator
- `transcript.txt`: terminal transcript of the five required scenarios
- `explanations.md`: vCPU vs core, why pause keeps memory, overcommitment vs CPU ready time
- `demo.py`: scripted demo
- `dashboard.py` and `dashboard.html`: optional web dashboard that shows vCPU and memory bars, VM states and CPU scheduling visually; every button runs the same command as the terminal

## Commands
create NAME VCPU MEMORY_MB [DISK_GB] | start | pause | resume | stop | delete NAME | list | host | tick |
save-template VM TEMPLATE | create-from-template TEMPLATE NEWNAME | templates | help | quit
