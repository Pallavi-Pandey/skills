# Mini Hypervisor Simulator: Explanations

## 1. vCPU vs physical core
A physical core is real silicon on the host that can execute instructions at any instant. A vCPU is only a virtual
processor that the hypervisor presents to a guest VM; it is a schedulable thread of execution, not a piece of hardware.
The guest OS believes it owns that CPU, but the hypervisor must map each vCPU onto a physical core whenever it runs.
Because the mapping is not fixed, one host with 4 cores can expose 6 vCPU to its VMs, and only 4 of them can actually
execute at the same moment. In the simulator, the 4 physical cores are the real limit that tick() schedules against,
while the vCPU count is the number of virtual processors that start_vm() has admitted.

## 2. Why pausing releases CPU but not memory
A paused VM executes no instructions, so it needs no CPU time, and its vCPU can be given to other VMs immediately.
Its memory, however, holds the guest's whole running state: RAM contents, process data, kernel structures. To resume
instantly from exactly where it stopped, that image must stay resident, so the hypervisor keeps the memory reserved.
Releasing it would destroy the VM's state, which is what stop does (a stopped VM is fully powered off and gives back
both vCPU and memory). In the demo, pausing web2 dropped vCPU use from 6/6 to 4/6 while memory stayed at 6144 MB.

## 3. Overcommitment vs CPU ready time
Overcommitment lets the host admit more vCPU than it has physical cores (here 6 vCPU on 4 cores, ratio 1.5). It pays
off because VMs rarely all peak at once, so hardware is used more fully and more VMs fit on one host, which lowers cost.
The trade-off is CPU ready time: when more vCPU want to run than there are cores, some VMs are ready to run but must
wait in a queue for a core. The more the host is overcommitted, the longer and more often VMs wait, so latency and
performance suffer. The simulator shows this directly: in tick(), one VM is WAITING each round and its ready-tick
counter grows. Overcommitment is a policy choice that balances utilization against performance.
