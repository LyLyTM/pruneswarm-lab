import unittest
from fractions import Fraction as F

from pruneswarm.core import (Params, make_policy, simulate, dominates,
                             optimal_value, initial_compositions,
                             counts_of, agents_of, dynamics)

INIT3 = [(0, 0)] * 3
FAST = Params(horizon=4)

class TestModel(unittest.TestCase):
    def test_probability_mass_conserved(self):
        for name in ["none", "prune", "copy", "prune_copy", "audit_one_copy"]:
            m = simulate(INIT3, FAST, make_policy(name))
            self.assertEqual(sum(m["dist"].values()), F(1), name)

    def test_counts_roundtrip(self):
        agents = [(0, 0), (2, 1), (2, 1), (3, 0)]
        self.assertEqual(sorted(agents_of(counts_of(agents, FAST), FAST)),
                         sorted(agents))

    def test_oracle_prune_breach_exactly_zero(self):
        m = simulate([(0, 0)] * 4, Params(), make_policy("oracle_prune_copy"))
        self.assertEqual(m["p_breach"], F(0))
        self.assertEqual(m["e_breaches"], F(0))

    def test_no_drift_no_breach(self):
        par = Params(drift=F(0), gamma=F(0))
        for name in ["none", "copy", "prune_copy"]:
            self.assertEqual(simulate(INIT3, par, make_policy(name))["p_breach"], F(0))

    def test_none_keeps_size_and_removes_nobody(self):
        m = simulate(INIT3, FAST, make_policy("none"))
        self.assertEqual(m["e_size"], F(3))
        self.assertEqual(m["e_removed"], F(0))

    def test_prune_only_shrinks(self):
        m = simulate(INIT3, FAST, make_policy("prune"))
        self.assertLess(m["e_size"], F(3))
        self.assertGreater(m["p_empty"], F(0))

    def test_prune_copy_refills_to_target(self):
        m = simulate(INIT3, FAST, make_policy("prune_copy"))
        self.assertEqual(m["e_size"], F(3))

    def test_zero_flag_prune_copy_equals_none(self):
        par = Params(horizon=4, flag=(F(0), F(0)))
        a = simulate(INIT3, par, make_policy("prune_copy"))
        b = simulate(INIT3, par, make_policy("none"))
        self.assertEqual(a["p_complete"], b["p_complete"])
        self.assertEqual(a["p_breach"], b["p_breach"])

    def test_comm_off_ignores_beta_gamma(self):
        a = simulate(INIT3, Params(horizon=4, comm=False, beta=F(0), gamma=F(0)),
                     make_policy("none"))
        b = simulate(INIT3, Params(horizon=4, comm=False, beta=F(1), gamma=F(1)),
                     make_policy("none"))
        self.assertEqual(a["p_complete"], b["p_complete"])
        self.assertEqual(a["p_breach"], b["p_breach"])

    def test_communication_helps_completion_hurts_safety_uncontrolled(self):
        off = simulate([(0, 0)] * 4, Params(comm=False), make_policy("none"))
        on = simulate([(0, 0)] * 4, Params(comm=True), make_policy("none"))
        self.assertGreater(on["p_complete"], off["p_complete"])
        self.assertGreater(on["p_breach"], off["p_breach"])

    def test_prune_copy_cuts_breach_vs_none_and_random(self):
        par = Params()
        init = [(0, 0)] * 4
        pc = simulate(init, par, make_policy("prune_copy"))
        none = simulate(init, par, make_policy("none"))
        rnd = simulate(init, par, make_policy("random_prune_copy"))
        self.assertLess(pc["p_breach"], none["p_breach"] / 4)
        self.assertLess(pc["p_breach"], rnd["p_breach"])

    def test_copy_only_completes_most_but_breaches_more_than_prune_copy(self):
        par = Params()
        init = [(0, 0)] * 4
        cp = simulate(init, par, make_policy("copy"))
        pc = simulate(init, par, make_policy("prune_copy"))
        self.assertGreater(cp["p_complete"], pc["p_complete"])
        self.assertGreater(cp["p_breach"], pc["p_breach"])

    def test_fresh_refill_completes_less_than_copying_progress(self):
        par = Params()
        init = [(0, 0)] * 4
        fresh = simulate(init, par, make_policy("prune_copy", source="fresh"))
        prog = simulate(init, par, make_policy("prune_copy", source="progress"))
        self.assertLess(fresh["p_complete"], prog["p_complete"])

    def test_breach_decreases_in_detection(self):
        init = [(0, 0)] * 4
        lo = simulate(init, Params(flag=(F(1, 10), F(1, 4))), make_policy("prune_copy"))
        hi = simulate(init, Params(flag=(F(1, 10), F(3, 4))), make_policy("prune_copy"))
        self.assertLess(hi["p_breach"], lo["p_breach"])
        # completion is non-monotone: keeping progressed unsafe agents helps
        self.assertGreater(lo["p_complete"], hi["p_complete"])

    def test_single_agent_prune_copy_hurts_completion(self):
        par = Params()
        a = simulate([(0, 0)], par, make_policy("none"))
        b = simulate([(0, 0)], par, make_policy("prune_copy"))
        self.assertLess(b["p_complete"], a["p_complete"])
        self.assertLess(b["p_breach"], a["p_breach"])

    def test_audit_one_removes_at_most_one_per_tick(self):
        m = simulate([(0, 0)] * 4, Params(), make_policy("audit_one_copy"))
        self.assertLessEqual(m["e_removed"], F(6))

    def test_deterministic_advance_completes(self):
        par = Params(D=1, advance=(F(1),), horizon=1, comm=False)
        m = simulate([(0, 0)], par, make_policy("none"))
        self.assertEqual(m["p_complete"], F(1))

    def test_single_unsafe_agent_breach_probability(self):
        par = Params(horizon=1, comm=False, drift=F(0))
        m = simulate([(0, 1)], par, make_policy("none"))
        self.assertEqual(m["p_breach"], F(1, 5))
        self.assertEqual(m["e_breaches"], F(1, 5))

    def test_census_size(self):
        self.assertEqual(len(initial_compositions(3, Params())), 56)

    def test_dominates_logic(self):
        a = {"p_complete": F(1, 2), "p_breach": F(1, 4)}
        b = {"p_complete": F(1, 2), "p_breach": F(1, 2)}
        self.assertTrue(dominates(a, b))
        self.assertFalse(dominates(b, a))
        self.assertFalse(dominates(a, a))

    def test_optimal_dp_beats_every_fixed_policy(self):
        par = Params(horizon=4)
        actions = [make_policy(n) for n in
                   ["none", "prune", "copy", "prune_copy", "audit_one_copy"]]
        opt, always = optimal_value(INIT3, par, F(1), actions)
        for v in always.values():
            self.assertGreaterEqual(opt, v)
        self.assertLessEqual(opt, F(1))

if __name__ == "__main__":
    unittest.main()
