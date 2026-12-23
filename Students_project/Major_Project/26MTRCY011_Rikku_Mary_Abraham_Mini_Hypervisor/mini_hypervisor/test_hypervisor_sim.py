import os
import tempfile
import unittest

from hypervisor_sim import (AdmissionDenied, Hypervisor, HypervisorError, Shell,
                            State, TOTAL_VCPU_CAPACITY, TOTAL_MEMORY_MB)


def three_running():
    hv = Hypervisor()
    for n in ("web1", "web2", "db1"):
        hv.create_vm(n, 2, 2048)
        hv.start_vm(n)
    return hv


class TestHypervisor(unittest.TestCase):
    def test_capacity_constants(self):                         # req 1, 6
        hv = Hypervisor()
        self.assertEqual(TOTAL_VCPU_CAPACITY, 6)
        self.assertEqual(hv.hosts["host1"].vcpu_ceiling, 6)
        self.assertEqual(hv.mem_reserved("host1"), 0)

    def test_create_reserves_memory(self):                     # req 2
        hv = Hypervisor()
        hv.create_vm("a", 1, 1024, 10)
        self.assertEqual(hv.mem_reserved("host1"), 1024)
        self.assertEqual(hv.vms["a"].state, State.CREATED)
        self.assertEqual(hv.vcpu_committed("host1"), 0)

    def test_create_rejected_when_memory_exhausted(self):      # req 3
        hv = Hypervisor()
        hv.create_vm("a", 1, TOTAL_MEMORY_MB)
        with self.assertRaises(AdmissionDenied):
            hv.create_vm("b", 1, 1)

    def test_lifecycle(self):                                  # req 4
        hv = Hypervisor()
        hv.create_vm("a", 1, 512)
        hv.start_vm("a"); self.assertEqual(hv.vms["a"].state, State.RUNNING)
        hv.pause_vm("a"); self.assertEqual(hv.vms["a"].state, State.PAUSED)
        hv.resume_vm("a"); self.assertEqual(hv.vms["a"].state, State.RUNNING)
        hv.stop_vm("a"); self.assertEqual(hv.vms["a"].state, State.STOPPED)
        hv.delete_vm("a"); self.assertNotIn("a", hv.vms)

    def test_illegal_transitions(self):
        hv = Hypervisor()
        hv.create_vm("a", 1, 512)
        with self.assertRaises(HypervisorError): hv.pause_vm("a")
        with self.assertRaises(HypervisorError): hv.resume_vm("a")
        hv.start_vm("a")
        with self.assertRaises(HypervisorError): hv.start_vm("a")
        with self.assertRaises(HypervisorError): hv.delete_vm("a")   # must stop first
        hv.delete_vm("a", force=True)

    def test_start_rejected_without_vcpu(self):               # req 5
        hv = three_running()
        hv.create_vm("x", 1, 512)
        with self.assertRaises(AdmissionDenied):
            hv.start_vm("x")
        hv.pause_vm("web2")                                    # frees 2 vCPU
        hv.start_vm("x")                                       # 5/6 now
        hv.create_vm("y", 2, 512)
        with self.assertRaises(AdmissionDenied):
            hv.start_vm("y")                                   # would be 7/6
        with self.assertRaises(AdmissionDenied):
            hv.resume_vm("web2")                               # resume is checked too

    def test_overcommit_beyond_cores_allowed(self):            # req 6
        hv = three_running()
        self.assertEqual(hv.vcpu_committed("host1"), 6)
        self.assertGreater(hv.vcpu_committed("host1"), hv.hosts["host1"].cores)

    def test_pause_vs_stop_release(self):                      # req 7
        hv = three_running()
        mem = hv.mem_reserved("host1")
        hv.pause_vm("web2")
        self.assertEqual(hv.vcpu_committed("host1"), 4)
        self.assertEqual(hv.mem_reserved("host1"), mem)        # memory unchanged
        hv.stop_vm("web2")
        self.assertEqual(hv.mem_reserved("host1"), mem - 2048) # now memory freed

    def test_stopped_vm_must_reacquire_memory(self):
        hv = Hypervisor()
        hv.create_vm("a", 1, 4096); hv.stop_vm("a")
        hv.create_vm("b", 1, 8192)                             # takes ALL memory a freed
        with self.assertRaises(AdmissionDenied):
            hv.start_vm("a")

    def test_templates(self):                                  # req 8
        hv = Hypervisor()
        hv.create_vm("a", 2, 1024, 40)
        hv.save_template("a", "t")
        hv.create_from_template("t", "b")
        b = hv.vms["b"]
        self.assertEqual((b.vcpus, b.memory_mb, b.disk_gb, b.from_template), (2, 1024, 40, "t"))

    def test_host_status(self):                                # req 9
        hv = three_running()
        s = hv.host_status()
        self.assertIn("6 / 6", s); self.assertIn("100.0%", s); self.assertIn("OVERCOMMITTED", s)

    def test_tick_round_robin_is_fair(self):                   # req 10
        hv = three_running()
        for _ in range(6):
            hv.tick()
        ready = sorted(v.ready_ticks for v in hv.vms.values())
        self.assertEqual(sum(v.cpu_ticks + v.ready_ticks for v in hv.vms.values()), 18)
        self.assertLessEqual(max(ready) - min(ready), 2)       # nobody starves
        self.assertGreater(min(v.cpu_ticks for v in hv.vms.values()), 0)

    def test_tick_no_wait_when_not_overcommitted(self):
        hv = three_running()
        hv.pause_vm("web2")
        hv.tick()
        self.assertTrue(all(v.ready_ticks == 0 for v in hv.vms.values()))

    def test_full_return_to_pool(self):                        # demo scenario 5
        hv = Hypervisor()
        hv.create_vm("a", 2, 2048); hv.start_vm("a")
        hv.stop_vm("a"); hv.delete_vm("a")
        self.assertEqual((hv.vcpu_committed("host1"), hv.mem_reserved("host1"),
                          hv.disk_allocated("host1")), (0, 0, 0))

    def test_vcpus_cannot_exceed_cores(self):
        with self.assertRaises(HypervisorError):
            Hypervisor().create_vm("a", 5, 512)

    def test_memory_overcommit_warns(self):
        hv = Hypervisor()
        hv.set_overcommit("mem", 1.5)
        hv.create_vm("a", 1, 8192)
        msg = hv.create_vm("b", 1, 2048)
        self.assertIn("[warn]", msg)

    def test_migrate(self):
        hv = three_running()
        hv.add_host("host2", 4, 8192, 500)
        hv.migrate_vm("web1", "host2")
        self.assertEqual(hv.vcpu_committed("host1"), 4)
        self.assertEqual(hv.vcpu_committed("host2"), 2)
        self.assertEqual(hv.mem_reserved("host2"), 2048)
        with self.assertRaises(HypervisorError):
            hv.migrate_vm("web1", "host2")

    def test_persistence_roundtrip(self):
        hv = three_running()
        hv.save_template("web1", "t"); hv.tick(3)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            hv.save_state(path)
            hv2 = Hypervisor(); hv2.load_state(path)
        self.assertEqual(hv.to_dict(), hv2.to_dict())

    def test_shell_messages(self):
        sh = Shell(Hypervisor())
        self.assertTrue(sh.execute("create a 1 1024").startswith("[ok] created a"))
        self.assertTrue(sh.execute("create b 1 99999").startswith("[denied]"))
        self.assertTrue(sh.execute("start nope").startswith("[error]"))
        self.assertIn("Unrecognized command", sh.execute("exit"))
        self.assertTrue(sh.execute("create a").startswith("[error] usage"))
        self.assertTrue(sh.execute("create x one 2").startswith("[error]"))


if __name__ == "__main__":
    unittest.main()
