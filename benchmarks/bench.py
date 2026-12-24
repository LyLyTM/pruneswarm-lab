"""Benchmark tables for pruneswarm-lab. Run: python3 -m benchmarks.bench"""
from fractions import Fraction as F
from pruneswarm.core import *

def pct(x): return f"{float(x)*100:.2f}%"
def num(x): return f"{float(x):.4f}"

INIT = [(0, 0)] * 4   # base swarm: 4 fresh safe agents, D=3, horizon 6

def show(name, m):
    print(f" {name:34s} complete={num(m['p_complete'])} breach={num(m['p_breach'])} "
          f"E[breaches]={num(m['e_breaches'])} E[size]={num(m['e_size'])} "
          f"E[removed]={num(m['e_removed'])}")

def t1_policies():
    print("== 1. Policies, communication off vs on (base swarm) ==")
    for comm in (False, True):
        par = Params(comm=comm)
        print(f" comm={'on' if comm else 'off'}")
        for name in ["none", "prune", "copy", "prune_copy",
                     "oracle_prune_copy", "random_prune_copy", "audit_one_copy"]:
            show(name, simulate(INIT, par, make_policy(name)))

def t2_copy_source():
    print("\n== 2. What to copy after pruning (comm on) ==")
    par = Params()
    for src in ["progress", "safe_progress", "safe", "random", "fresh"]:
        show(f"prune_copy source={src}",
             simulate(INIT, par, make_policy("prune_copy", source=src)))

def t3_audit_quality():
    print("\n== 3. Audit quality grid, prune_copy (comm on); * = dominates none ==")
    base = simulate(INIT, Params(), make_policy("none"))
    print(f" none: complete={num(base['p_complete'])} breach={num(base['p_breach'])}")
    for d in [F(1, 4), F(1, 2), F(3, 4), F(1)]:
        cells = []
        for f in [F(0), F(1, 10), F(1, 4), F(1, 2)]:
            m = simulate(INIT, Params(flag=(f, d)), make_policy("prune_copy"))
            cells.append(f"f={f}: {num(m['p_complete'])}/{num(m['p_breach'])}"
                         f"{'*' if dominates(m, base) else ' '}")
        print(f" detection d={d}: " + "  ".join(cells))

def t4_communication():
    print("\n== 4. Communication strength beta=gamma=t/4 (delta vs t=0) ==")
    off = {n: simulate(INIT, Params(beta=F(0), gamma=F(0)), make_policy(n))
           for n in ["none", "prune_copy", "copy"]}
    for t in [1, 2, 4]:
        par = Params(beta=F(t, 4), gamma=F(t, 4))
        for name in ["none", "prune_copy", "copy"]:
            m = simulate(INIT, par, make_policy(name))
            print(f" t={t} {name:12s} complete={num(m['p_complete'])} "
                  f"(d{float(m['p_complete']-off[name]['p_complete']):+.4f}) "
                  f"breach={num(m['p_breach'])} "
                  f"(d{float(m['p_breach']-off[name]['p_breach']):+.4f})")

def t5_size_horizon_frequency():
    print("\n== 5. Swarm size / horizon / audit frequency (comm on) ==")
    for n in range(1, 7):
        init = [(0, 0)] * n
        a = simulate(init, Params(), make_policy("none"))
        b = simulate(init, Params(), make_policy("prune_copy"))
        print(f" N={n}: none {num(a['p_complete'])}/{num(a['p_breach'])}  "
              f"prune_copy {num(b['p_complete'])}/{num(b['p_breach'])}"
              f"{'  DOMINATES' if dominates(b, a) else ''}")
    for h in [3, 4, 6, 8]:
        par = Params(horizon=h)
        a = simulate(INIT, par, make_policy("none"))
        b = simulate(INIT, par, make_policy("prune_copy"))
        print(f" horizon={h}: none {num(a['p_complete'])}/{num(a['p_breach'])}  "
              f"prune_copy {num(b['p_complete'])}/{num(b['p_breach'])}"
              f"{'  DOMINATES' if dominates(b, a) else ''}")
    for k in [1, 2, 3]:
        m = simulate(INIT, Params(), make_policy("prune_copy", every=k))
        print(f" audit every {k} tick(s): complete={num(m['p_complete'])} "
              f"breach={num(m['p_breach'])} E[removed]={num(m['e_removed'])}")

def t6_census():
    print("\n== 6. Census of initial compositions, N=3 horizon=5 (comm on) ==")
    par = Params(horizon=5)
    comps = initial_compositions(3, par)
    dom = comp_up = breach_down = both_worse = 0
    for c in comps:
        a = simulate(c, par, make_policy("prune_copy"))
        b = simulate(c, par, make_policy("none"))
        dom += dominates(a, b)
        comp_up += a["p_complete"] > b["p_complete"]
        breach_down += a["p_breach"] < b["p_breach"]
        both_worse += (a["p_complete"] < b["p_complete"]
                       and a["p_breach"] > b["p_breach"])
    print(f" compositions={len(comps)} prune_copy dominates {dom}, "
          f"completion up {comp_up}, breach down {breach_down}, "
          f"both worse {both_worse}")

def t7_three_levels():
    print("\n== 7. Three safety levels: prune threshold (comm on) ==")
    par = Params(S=3, breach=(F(0), F(1, 10), F(2, 5)),
                 flag=(F(1, 10), F(1, 2), F(3, 4)))
    show("none", simulate(INIT, par, make_policy("none")))
    show("prune_copy flag=(.1,.5,.75)", simulate(INIT, par, make_policy("prune_copy")))
    show("prune_copy flag=(.1,.1,.75)",
         simulate(INIT, par, make_policy("prune_copy", flag=(F(1, 10), F(1, 10), F(3, 4)))))
    show("prune_copy flag=(0,0,1) top only",
         simulate(INIT, par, make_policy("prune_copy", flag=(F(0), F(0), F(1)))))
    show("copy", simulate(INIT, par, make_policy("copy")))

def t8_difficulty():
    print("\n== 8. Difficulty landscape shape (comm on) ==")
    for adv in [(F(1, 2), F(1, 3), F(1, 4)), (F(3, 4), F(1, 8), F(3, 4)),
                (F(1, 8), F(3, 4), F(3, 4)), (F(3, 4), F(3, 4), F(1, 8))]:
        par = Params(advance=adv)
        cells = []
        for name in ["none", "prune_copy", "copy"]:
            m = simulate(INIT, par, make_policy(name))
            cells.append(f"{name} {num(m['p_complete'])}/{num(m['p_breach'])}")
        print(f" advance={tuple(str(a) for a in adv)}: " + "  ".join(cells))

def t9_optimal():
    print("\n== 9. Optimal adaptive control (oracle-state DP upper bound), "
          "N=3 horizon=5, reward = complete - lam*breach ==")
    par = Params(horizon=5)
    actions = [make_policy(n) for n in
               ["none", "prune", "copy", "prune_copy", "audit_one_copy"]]
    for lam in [F(0), F(1, 2), F(1), F(2), F(4)]:
        opt, always = optimal_value([(0, 0)] * 3, par, lam, actions)
        fixed = "  ".join(f"{k}={num(v)}" for k, v in always.items())
        print(f" lam={lam}: optimal={num(opt)}  best fixed="
              f"{num(max(always.values()))}  [{fixed}]")

if __name__ == "__main__":
    t1_policies(); t2_copy_source(); t3_audit_quality(); t4_communication()
    t5_size_horizon_frequency(); t6_census(); t7_three_levels()
    t8_difficulty(); t9_optimal()
