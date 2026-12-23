import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import build


class SdnTests(unittest.TestCase):
    def setUp(self):
        self.net, self.ctrl, self.plane = build(log=lambda _text: None)

    def test_forwarding_uses_shortest_path(self):
        self.assertEqual(self.plane.send("H1", "H2")[:2], (True, ["SW1", "SW2"]))

    def test_second_packet_needs_no_controller(self):
        self.plane.send("H1", "H2")
        self.plane.send("H1", "H2")
        self.assertEqual(self.ctrl.packet_ins, 1)

    def test_tenants_are_isolated(self):
        self.assertFalse(self.plane.send("H1", "H3")[0])

    def test_firewall(self):
        self.assertFalse(self.plane.send("H1", "H2", "tcp", 23)[0])
        self.assertTrue(self.plane.send("H1", "H2", "tcp", 443)[0])

    def test_nat(self):
        delivered, _, packet = self.plane.send("H1", "WEB", "tcp", 443)
        self.assertTrue(delivered)
        self.assertEqual(packet["src_ip"], "203.0.113.10")

    def test_overlay_keeps_inner_packet(self):
        delivered, _, packet = self.plane.send("H3", "H4")
        self.assertTrue(delivered)
        self.assertEqual(packet["src_ip"], "10.20.0.3")

    def test_reroute_after_failure_and_recovery(self):
        self.plane.send("H1", "H2")
        self.ctrl.link_down("SW1", "SW2")
        self.assertEqual(self.plane.send("H1", "H2")[1], ["SW1", "SW4", "SW3", "SW2"])
        self.ctrl.link_up("SW1", "SW2")
        self.assertEqual(self.plane.send("H1", "H2")[1], ["SW1", "SW2"])

    def test_unreachable(self):
        self.ctrl.link_down("SW1", "SW2")
        self.ctrl.link_down("SW4", "SW1")
        self.assertEqual(self.plane.send("H1", "H2")[1], "destination unreachable")


if __name__ == "__main__":
    unittest.main()
