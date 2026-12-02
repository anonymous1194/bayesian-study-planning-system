"""
Self-contained exact inference for discrete Bayesian networks: Variable Elimination (VE).

Why it exists: the planner must run anywhere (no heavy dependency), and having our own small VE lets the tests
cross-check it against (a) brute-force enumeration of the full joint and (b) pgmpy, when pgmpy is installed.

A Factor is a table over some variables; VE = reduce factors by the evidence, then for every hidden variable
multiply the factors that mention it and sum it out; finally multiply what is left and normalise.
"""
import numpy as np


class Factor:
    def __init__(self, variables, values):
        self.vars = tuple(variables)
        self.values = np.asarray(values, dtype=float)
        assert self.values.ndim == len(self.vars)

    def reduce(self, var, idx):
        """Fix `var` to state index `idx` (apply evidence) and drop that axis."""
        k = self.vars.index(var)
        sl = [slice(None)] * len(self.vars)
        sl[k] = idx
        return Factor(self.vars[:k] + self.vars[k + 1:], self.values[tuple(sl)])

    def multiply(self, other):
        allv = list(self.vars) + [v for v in other.vars if v not in self.vars]

        def expand(f):
            shape = [1] * len(allv)
            order = sorted(range(len(f.vars)), key=lambda i: allv.index(f.vars[i]))
            vals = np.transpose(f.values, order)
            for ax, i in zip(sorted(allv.index(v) for v in f.vars), range(len(order))):
                shape[ax] = vals.shape[i]
            return vals.reshape(shape)
        return Factor(allv, expand(self) * expand(other))

    def sum_out(self, var):
        k = self.vars.index(var)
        return Factor(self.vars[:k] + self.vars[k + 1:], self.values.sum(axis=k))

    def normalised(self):
        return Factor(self.vars, self.values / self.values.sum())


class Joint:
    """Result of a query: a distribution over the queried variables."""
    def __init__(self, factor, states):
        self.factor, self.states = factor, states

    def p(self, **assign):
        idx = tuple(self.states[v].index(assign[v]) for v in self.factor.vars)
        return float(self.factor.values[idx])


class VariableElimination:
    """network = {"states": {var: [state,...]}, "parents": {var: [parent,...]}, "cpt": {var: ndarray}}
    cpt[var] has axes (parent_1, ..., parent_k, var)."""
    name = "builtin Variable Elimination"

    def __init__(self, network):
        self.net = network
        self.base = [Factor(list(network["parents"][v]) + [v], network["cpt"][v]) for v in network["states"]]

    def query(self, variables, evidence=None):
        evidence = evidence or {}
        st = self.net["states"]
        factors = []
        for f in self.base:                                   # 1. apply evidence
            for var, state in evidence.items():
                if var in f.vars:
                    f = f.reduce(var, st[var].index(state))
            factors.append(f)
        hidden = [v for v in st if v not in evidence and v not in variables]
        while hidden:                                          # 2. eliminate hidden variables
            def cost(v):                                       # greedy: smallest product factor first
                scope = {u for f in factors if v in f.vars for u in f.vars}
                return int(np.prod([len(st[u]) for u in scope])) if scope else 0
            v = min(hidden, key=cost)
            hidden.remove(v)
            touching = [f for f in factors if v in f.vars]
            if not touching:
                continue
            factors = [f for f in factors if v not in f.vars]
            prod = touching[0]
            for f in touching[1:]:
                prod = prod.multiply(f)
            factors.append(prod.sum_out(v))
        result = factors[0]                                    # 3. multiply the rest, normalise
        for f in factors[1:]:
            result = result.multiply(f)
        result = result.normalised()
        order = [result.vars.index(v) for v in variables]
        return Joint(Factor(variables, np.transpose(result.values, order)), st)


def brute_force_query(network, variables, evidence):
    """Reference implementation for tests: enumerate the full joint P(x1..xn) = prod_v P(v | parents(v)),
    keep the rows that agree with the evidence, sum onto the query variables, normalise.  No VE code is used."""
    import itertools
    st, par, cpt = network["states"], network["parents"], network["cpt"]
    names = list(st)
    out = {}
    for combo in itertools.product(*[range(len(st[n])) for n in names]):
        a = dict(zip(names, combo))
        if any(a[v] != st[v].index(s) for v, s in evidence.items()):
            continue
        p = 1.0
        for n in names:
            p *= cpt[n][tuple(a[q] for q in par[n]) + (a[n],)]
        key = tuple(st[v][a[v]] for v in variables)
        out[key] = out.get(key, 0.0) + p
    z = sum(out.values())
    return {k: v / z for k, v in out.items()}
