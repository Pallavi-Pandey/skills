"""Replays the five required scenarios and prints a clean terminal transcript."""
import hypervisor_sim as h
hv = h.Hypervisor()
print(h.BANNER); print(hv.host_status())
def run(cmd):
    print(f"hypervisor> {cmd}"); out = h.execute(hv, cmd)
    if out: print(out)
def scenario(t): print(f"\n{'=' * 70}\n{t}\n{'=' * 70}")

scenario("SCENARIO 1: three VMs, start all, overcommit, tick")
for c in ["create web1 2 2048", "create web2 2 2048", "create db1 2 2048", "start web1", "start web2", "start db1", "host", "tick", "tick", "tick"]: run(c)
scenario("SCENARIO 2: pause one VM - vCPU drops, memory does not")
for c in ["pause web2", "host", "resume web2"]: run(c)
scenario("SCENARIO 3: create a VM asking for more memory than is free")
for c in ["create bigvm 1 4096", "host"]: run(c)
scenario("SCENARIO 4: save a template, create a VM from it")
for c in ["save-template web1 small-web", "templates", "create-from-template small-web web3", "list"]: run(c)
scenario("SCENARIO 5: stop, delete, resources fully returned")
for c in ["host", "delete web3", "stop web1", "stop web2", "stop db1", "delete web1", "delete web2", "delete db1", "host", "list", "quit"]: run(c)
