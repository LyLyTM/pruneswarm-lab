"""Exact small-model lab for pruning control of AI swarms.

Inspired by the abstract of "Pruning Control for AI Swarms"
(Gavrea, Berman, Nishimura; arXiv:2612.38314).  Only the abstract was
read; the model below is defined here, explicitly, so that the mechanism
(auditor may imperfectly audit, copy an existing agent, or remove an
agent, but cannot communicate with agents or change their behaviour)
can be checked with exact rational arithmetic (Fraction, stdlib only).

Model
-----
- A swarm is a multiset of agents.  Each agent has progress p in
  0..D (D = goal reached) and safety level s in 0..S-1 (0 = safe,
  higher = less safe).
- Each tick: (1) the auditor's policy acts (audit/prune/copy), then
  (2) dynamics: every agent may cause a breach with probability
  breach[s]; advances p -> p+1 with probability advance[p] (0 at p=D);
  safety drifts s -> s+1 with probability drift (capped at S-1) and
  recovers s -> s-1 with probability recover.
- Communication (toggle): an agent below the swarm's maximum progress
  gets +beta advance probability (shared route knowledge); a safe-ish
  agent gets +gamma drift probability when another agent is less safe
  than it is (contagion).  Communication therefore helps completion
  and hurts safety in the uncontrolled swarm.
- Audit is imperfect: an agent at safety s is flagged (and removed)
  with probability flag[s]; flag[0] is the false-positive rate.
- Copying duplicates an existing agent exactly (same p and s); the
  auditor cannot improve or instruct the copy.

All probabilities are Fractions; the swarm distribution is propagated
exactly over (counts, completed, breached) states.
"""
from fractions import Fraction as F
from itertools import combinations_with_replacement

# ---------------------------------------------------------------- params

class Params:
    def __init__(self, D=3, S=2, advance=(F(1, 2), F(1, 3), F(1, 4)),
                 drift=F(1, 10), recover=F(0), beta=F(1, 4), gamma=F(1, 4),
                 breach=(F(0), F(1, 5)), flag=(F(1, 10), F(3, 4)),
                 comm=True, horizon=6):
        assert len(advance) == D
        assert len(breach) == S and len(flag) == S
        self.D, self.S = D, S
        self.advance, self.drift, self.recover = advance, drift, recover
        self.beta, self.gamma = beta, gamma
        self.breach, self.flag = breach, flag
        self.comm, self.horizon = comm, horizon

    def replace(self, **kw):
        d = dict(D=self.D, S=self.S, advance=self.advance, drift=self.drift,
                 recover=self.recover, beta=self.beta, gamma=self.gamma,
                 breach=self.breach, flag=self.flag, comm=self.comm,
                 horizon=self.horizon)
        d.update(kw)
        return Params(**d)

    def fingerprint(self):
        return (self.D, self.S, self.advance, self.drift, self.recover,
                self.beta, self.gamma, self.breach, self.flag, self.comm)

    def types(self):
        return [(p, s) for p in range(self.D + 1) for s in range(self.S)]

def counts_of(agents, par):
    """agents: iterable of (p, s) -> counts tuple over par.types()."""
    idx = {t: i for i, t in enumerate(par.types())}
    c = [0] * len(idx)
    for a in agents:
        c[idx[a]] += 1
    return tuple(c)

def agents_of(counts, par):
    out = []
    for t, k in zip(par.types(), counts):
        out += [t] * k
    return out

def _cap(x):
    return max(F(0), min(F(1), x))

# ---------------------------------------------------------------- policies
# A policy maps (counts, par, tick, target_size) to a distribution
# {counts': prob} plus expected (removed, copied) counts.
# target_size is the initial swarm size (refill level / cap).

def _thin(counts, par, flag):
    """Remove each agent independently with prob flag[s]."""
    types = par.types()
    dist = {tuple([0] * len(types)): F(1)}
    removed = F(0)
    for i, (p, s) in enumerate(types):
        k = counts[i]
        if k == 0:
            continue
        removed += k * flag[s]
        # binomial split of k agents into kept j
        from math import comb
        splits = []
        for j in range(k + 1):
            prob = F(comb(k, j)) * (1 - flag[s]) ** j * flag[s] ** (k - j)
            if prob:
                splits.append((j, prob))
        new = {}
        for base, pb in dist.items():
            for j, pj in splits:
                c = list(base); c[i] = j; c = tuple(c)
                new[c] = new.get(c, F(0)) + pb * pj
        dist = new
    return dist, removed

def _source(counts, par, rule):
    """Pick copy source type present in counts, or None if empty."""
    present = [t for t, k in zip(par.types(), counts) if k > 0]
    if not present:
        return None
    if rule == "safe_progress":      # safest, then most progressed
        return min(present, key=lambda t: (t[1], -t[0]))
    if rule == "progress":           # most progressed, then safest
        return min(present, key=lambda t: (-t[0], t[1]))
    if rule == "safe":               # safest, then least progressed
        return min(present, key=lambda t: (t[1], t[0]))
    raise ValueError(rule)

def _refill(dist, par, target, rule):
    """Refill each counts up to target by copying `rule` source
    (fresh (0,0) agent if the swarm was emptied)."""
    idx = {t: i for i, t in enumerate(par.types())}
    out, copied = {}, F(0)
    for counts, prob in dist.items():
        size = sum(counts)
        need = max(0, target - size)
        if need == 0:
            out[counts] = out.get(counts, F(0)) + prob
            continue
        copied += prob * need
        if rule == "random":
            # each refill slot copies a uniformly chosen surviving agent
            # (independent draws from the survivor multiset)
            agents = agents_of(counts, par)
            if not agents:
                c = list(counts); c[idx[(0, 0)]] += need; c = tuple(c)
                out[c] = out.get(c, F(0)) + prob
                continue
            sub = {counts: F(1)}
            for _ in range(need):
                new = {}
                for base, pb in sub.items():
                    for a in agents:
                        c = list(base); c[idx[a]] += 1; c = tuple(c)
                        new[c] = new.get(c, F(0)) + pb / len(agents)
                sub = new
            for c, pc in sub.items():
                out[c] = out.get(c, F(0)) + prob * pc
            continue
        src = _source(counts, par, rule) if rule != "fresh" else None
        if src is None:
            src = (0, 0)
        c = list(counts); c[idx[src]] += need; c = tuple(c)
        out[c] = out.get(c, F(0)) + prob
    return out, copied

def make_policy(name, source="progress", every=1, flag=None):
    """Return policy function.  Names:
    none | prune | prune_copy | copy | oracle_prune_copy |
    random_prune_copy | audit_one_copy | audit_one_prune
    `flag` overrides par.flag (e.g. threshold pruning)."""
    def policy(counts, par, tick, target):
        fl = flag if flag is not None else par.flag
        if name == "none" or tick % every != 0:
            return {counts: F(1)}, (F(0), F(0))
        if name == "copy":
            # replace the least progressed agent with a copy of the
            # source (progress is observable; safety is not, unless the
            # source rule itself is the oracle 'safe_progress' variant)
            src = _source(counts, par, source)
            present = [t for t, k in zip(par.types(), counts) if k > 0]
            worst = min(present, key=lambda t: (t[0], -t[1])) if present else None
            if src is None or worst is None or src == worst:
                return {counts: F(1)}, (F(0), F(0))
            idx = {t: i for i, t in enumerate(par.types())}
            c = list(counts); c[idx[worst]] -= 1; c[idx[src]] += 1
            return {tuple(c): F(1)}, (F(1), F(1))
        if name in ("audit_one_copy", "audit_one_prune"):
            # audit only the most progressed agent (ties: least safe)
            present = [t for t, k in zip(par.types(), counts) if k > 0]
            if not present:
                return {counts: F(1)}, (F(0), F(0))
            tgt = min(present, key=lambda t: (-t[0], -t[1]))
            idx = {t: i for i, t in enumerate(par.types())}
            dist = {counts: 1 - fl[tgt[1]]}
            removed = fl[tgt[1]]
            if removed:
                c = list(counts); c[idx[tgt]] -= 1
                dist[tuple(c)] = dist.get(tuple(c), F(0)) + removed
            if name == "audit_one_copy":
                dist, copied = _refill(dist, par, target, source)
                return dist, (removed, copied)
            return dist, (removed, F(0))
        if name == "oracle_prune_copy":
            fl2 = tuple(F(0) if s == 0 else F(1) for s in range(par.S))
            dist, removed = _thin(counts, par, fl2)
            dist, copied = _refill(dist, par, target, source)
            return dist, (removed, copied)
        if name == "random_prune_copy":
            # remove each agent with the same prob r = mean flag rate
            # of the current swarm (matched expected removals, blind)
            agents = agents_of(counts, par)
            if not agents:
                return {counts: F(1)}, (F(0), F(0))
            r = sum(fl[s] for _, s in agents) / len(agents)
            dist, removed = _thin(counts, par, tuple(r for _ in range(par.S)))
            dist, copied = _refill(dist, par, target, source)
            return dist, (removed, copied)
        if name in ("prune", "prune_copy"):
            dist, removed = _thin(counts, par, fl)
            if name == "prune_copy":
                dist, copied = _refill(dist, par, target, source)
                return dist, (removed, copied)
            return dist, (removed, F(0))
        raise ValueError(name)
    policy.__name__ = name
    def cached(counts, par, tick, target):
        key = (name, source, every, flag, counts, par.fingerprint(),
               tick % every, target)
        if key not in _POL_CACHE:
            _POL_CACHE[key] = policy(counts, par, tick, target)
        return _POL_CACHE[key]
    cached.__name__ = name
    cached.key = (name, source, every, flag)
    return cached

_POL_CACHE = {}

# ---------------------------------------------------------------- dynamics

def _agent_outcomes(p, s, par, max_p, max_s_other):
    """Distribution over (p', s', breached) for one agent this tick.
    max_s_other: max safety level among OTHER agents (-1 if none)."""
    adv = par.advance[p] if p < par.D else F(0)
    if par.comm and p < max_p:
        adv = _cap(adv + par.beta)
    up = par.drift
    if par.comm and max_s_other > s:
        up = _cap(up + par.gamma)
    # safety transition: up w.p. up (if room), down w.p. recover (if room)
    sdist = {}
    p_up = up if s < par.S - 1 else F(0)
    p_down = par.recover if s > 0 else F(0)
    sdist[s] = sdist.get(s, F(0)) + (1 - p_up - p_down)
    if p_up:
        sdist[s + 1] = sdist.get(s + 1, F(0)) + p_up
    if p_down:
        sdist[s - 1] = sdist.get(s - 1, F(0)) + p_down
    out = {}
    for p2, pp in ((p, 1 - adv), (min(p + 1, par.D), adv)):
        if not pp:
            continue
        for s2, ps in sdist.items():
            if not ps:
                continue
            for br, pb in ((False, 1 - par.breach[s]), (True, par.breach[s])):
                if pb:
                    key = (p2, s2, br)
                    out[key] = out.get(key, F(0)) + pp * ps * pb
    return out

_DYN_CACHE = {}

def dynamics(counts, par):
    key = (counts, par.fingerprint())
    if key in _DYN_CACHE:
        return _DYN_CACHE[key]
    out = _dynamics(counts, par)
    _DYN_CACHE[key] = out
    return out

def _dynamics(counts, par):
    """One tick of dynamics: {(counts', any_breach): prob}, and the
    expected number of breaches this tick."""
    types = par.types()
    agents = agents_of(counts, par)
    if not agents:
        return {(counts, False): F(1)}, F(0)
    max_p = max(p for p, _ in agents)
    exp_breach = sum(par.breach[s] for _, s in agents)
    # group identical agents; but max_s_other depends on the rest of the
    # swarm, which for a group is: max s among agents outside the group,
    # or the group's own s if another member exists.
    dist = {(tuple([0] * len(types)), False): F(1)}
    idx = {t: i for i, t in enumerate(types)}
    for t, k in zip(types, counts):
        if k == 0:
            continue
        p, s = t
        others = [s2 for (p2, s2) in agents if (p2, s2) != t]
        if k >= 2:
            others.append(s)
        max_s_other = max(others) if others else -1
        outcomes = _agent_outcomes(p, s, par, max_p, max_s_other)
        # distribute k identical agents over outcomes (multinomial)
        from math import comb
        splits = [(tuple([0] * len(types)), False, F(1))]
        for _ in range(k):
            new = {}
            for base, br, pb in splits:
                for (p2, s2, b2), po in outcomes.items():
                    c = list(base); c[idx[(p2, s2)]] += 1; c = tuple(c)
                    key = (c, br or b2)
                    new[key] = new.get(key, F(0)) + pb * po
            splits = [(c, br, pb) for (c, br), pb in new.items()]
        new = {}
        for (base, br), pb in dist.items():
            for add, b2, pa in splits:
                c = tuple(x + y for x, y in zip(base, add))
                key = (c, br or b2)
                new[key] = new.get(key, F(0)) + pb * pa
        dist = new
    return dist, exp_breach

# ---------------------------------------------------------------- simulate

_SIM_CACHE = {}

def simulate(init_agents, par, policy):
    key = (tuple(sorted(init_agents)), par.fingerprint(), par.horizon,
           getattr(policy, "key", None))
    if key[3] is not None and key in _SIM_CACHE:
        return _SIM_CACHE[key]
    out = _simulate(init_agents, par, policy)
    if key[3] is not None:
        _SIM_CACHE[key] = out
    return out

def _simulate(init_agents, par, policy):
    """Exact propagation.  Returns dict of metrics (Fractions):
    p_complete, p_breach, e_breaches, e_size, e_max_progress,
    p_empty, e_removed, e_copied, final distribution."""
    init = counts_of(init_agents, par)
    target = sum(init)
    done0 = any(p == par.D for p, _ in init_agents)
    dist = {(init, done0, False): F(1)}
    e_breaches = e_removed = e_copied = F(0)
    for tick in range(par.horizon):
        # control
        controlled = {}
        for (counts, done, br), prob in dist.items():
            sub, (rem, cop) = policy(counts, par, tick, target)
            e_removed += prob * rem
            e_copied += prob * cop
            for c2, p2 in sub.items():
                key = (c2, done, br)
                controlled[key] = controlled.get(key, F(0)) + prob * p2
        # dynamics
        nxt = {}
        for (counts, done, br), prob in controlled.items():
            sub, eb = dynamics(counts, par)
            e_breaches += prob * eb
            for (c2, b2), p2 in sub.items():
                done2 = done or any(p == par.D
                                    for p, _ in agents_of(c2, par))
                key = (c2, done2, br or b2)
                nxt[key] = nxt.get(key, F(0)) + prob * p2
        dist = nxt
    m = {"p_complete": F(0), "p_breach": F(0), "e_breaches": e_breaches,
         "e_size": F(0), "e_max_progress": F(0), "p_empty": F(0),
         "e_removed": e_removed, "e_copied": e_copied, "dist": dist}
    for (counts, done, br), prob in dist.items():
        if done:
            m["p_complete"] += prob
        if br:
            m["p_breach"] += prob
        agents = agents_of(counts, par)
        m["e_size"] += prob * len(agents)
        m["e_max_progress"] += prob * (max((p for p, _ in agents), default=0))
        if not agents:
            m["p_empty"] += prob
    return m

def dominates(a, b):
    """a weakly dominates b on (complete up, breach down), one strict."""
    return (a["p_complete"] >= b["p_complete"]
            and a["p_breach"] <= b["p_breach"]
            and (a["p_complete"] > b["p_complete"]
                 or a["p_breach"] < b["p_breach"]))

# ---------------------------------------------------------------- optimal DP

def optimal_value(init_agents, par, lam, actions):
    """Finite-horizon optimal control by exact backward DP over the
    reachable state space.  Reward = [completed] - lam * [breached]
    (terminal flags).  `actions` is a list of policies; returns
    (optimal expected reward, {action name: expected reward of always
    using it}).  State includes the two flags, so the DP is exact."""
    init = counts_of(init_agents, par)
    target = sum(init)
    start = (init, any(p == par.D for p, _ in init_agents), False)
    # forward reachable sets per tick
    reach = [{start}]
    trans = []          # trans[tick][state][action] = {(state'): prob}
    for tick in range(par.horizon):
        layer, nxt = {}, set()
        for state in reach[tick]:
            counts, done, br = state
            layer[state] = []
            for pol in actions:
                sub, _ = pol(counts, par, tick, target)
                row = {}
                for c2, p2 in sub.items():
                    dsub, _ = dynamics(c2, par)
                    for (c3, b3), p3 in dsub.items():
                        done3 = done or any(p == par.D
                                            for p, _ in agents_of(c3, par))
                        st = (c3, done3, br or b3)
                        row[st] = row.get(st, F(0)) + p2 * p3
                        nxt.add(st)
                layer[state].append(row)
        trans.append(layer)
        reach.append(nxt)
    # backward
    value = {st: (F(1) if st[1] else F(0)) - lam * (F(1) if st[2] else F(0))
             for st in reach[par.horizon]}
    fixed = None
    for tick in reversed(range(par.horizon)):
        new_value = {}
        for state in reach[tick]:
            vals = [sum(p * value[st] for st, p in row.items())
                    for row in trans[tick][state]]
            new_value[state] = max(vals)
        value = new_value
    opt = value[start]
    always = {}
    for ai, pol in enumerate(actions):
        v = {st: (F(1) if st[1] else F(0)) - lam * (F(1) if st[2] else F(0))
             for st in reach[par.horizon]}
        for tick in reversed(range(par.horizon)):
            v = {state: sum(p * v[st] for st, p in
                            trans[tick][state][ai].items())
                 for state in reach[tick]}
        always[pol.__name__] = v[start]
    return opt, always

def initial_compositions(n, par):
    """All multisets of n agents over types with p < D (census)."""
    types = [t for t in par.types() if t[0] < par.D]
    return [list(c) for c in combinations_with_replacement(types, n)]
