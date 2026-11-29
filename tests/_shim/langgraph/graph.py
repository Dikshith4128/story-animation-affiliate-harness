import copy
import typing
from concurrent.futures import ThreadPoolExecutor

from .types import Command, GraphInterrupt, Send, _ctx

START, END = "__start__", "__end__"


class _Snap:
    def __init__(self, values, nxt):
        self.values, self.next = values, nxt


class StateGraph:
    def __init__(self, schema):
        self.reducers = {}
        for k, t in typing.get_type_hints(schema, include_extras=True).items():
            meta = getattr(t, "__metadata__", None)
            if meta:
                self.reducers[k] = meta[0]
        self.nodes, self.defer, self.edges, self.cond = {}, set(), {}, {}

    def add_node(self, name, fn, *, defer=False, retry_policy=None):
        assert name not in self.nodes, f"duplicate node {name}"
        self.nodes[name] = fn
        if defer:
            self.defer.add(name)

    def add_edge(self, a, b):
        self.edges.setdefault(a, []).append(b)

    def add_conditional_edges(self, a, fn, path_map=None):
        self.cond.setdefault(a, []).append((fn, path_map))

    def compile(self, checkpointer=None):
        for a, targets in self.edges.items():
            for t in targets:
                assert t == END or t in self.nodes, f"edge to unknown node {t}"
        return _App(self, checkpointer)


class _App:
    def __init__(self, g, saver):
        self.g, self.saver = g, saver

    def _apply(self, state, upd):
        for k, v in (upd or {}).items():
            r = self.g.reducers.get(k)
            state[k] = r(state.get(k), v) if r else v

    def _next(self, node, state):
        out = list(self.g.edges.get(node, []))
        for fn, pm in self.g.cond.get(node, []):
            res = fn(state)
            res = res if isinstance(res, list) else [res]
            for r in res:
                name = r.node if isinstance(r, Send) else r
                assert pm is None or name in pm or name == END, f"{node} routed to {name} not in path_map {pm}"
                out.append(r)
        return out

    def invoke(self, inp, config):
        tid = config["configurable"]["thread_id"]
        limit = config.get("recursion_limit", 25)
        if isinstance(inp, Command):
            ck = self.saver.storage[tid]
            state, tasks, deferred = copy.deepcopy(ck["state"]), ck["tasks"], ck["deferred"]
            resume = inp.resume
        else:
            state, tasks, deferred, resume = {}, [], set(), None
            self._apply(state, inp)
            tasks = [(n, None) for n in self.g.edges.get(START, [])]
        steps = 0
        while tasks or deferred:
            steps += 1
            if steps > limit:
                raise RecursionError("recursion limit")
            if not tasks:
                tasks, deferred = [(d, None) for d in sorted(deferred)], set()
            snapshot = copy.deepcopy(state)

            def run(t):
                name, arg = t
                if resume is not None and name == "human_approval":
                    _ctx.resume = resume
                try:
                    return self.g.nodes[name](copy.deepcopy(arg) if arg is not None else copy.deepcopy(snapshot))
                finally:
                    _ctx.resume = None

            try:
                with ThreadPoolExecutor(max_workers=8) as ex:
                    results = list(ex.map(run, tasks))
            except GraphInterrupt as gi:
                self.saver.storage[tid] = {"state": copy.deepcopy(state), "tasks": tasks, "deferred": deferred,
                                           "next": tuple(t[0] for t in tasks)}
                out = dict(state)
                out["__interrupt__"] = [gi.value]
                return out
            resume = None
            for r in results:
                self._apply(state, r)
            nxt, seen = [], set()
            for name in dict.fromkeys(t[0] for t in tasks):
                for target in self._next(name, state):
                    if isinstance(target, Send):
                        nxt.append((target.node, target.arg))
                    elif target != END and target not in seen:
                        seen.add(target)
                        if target in self.g.defer:
                            deferred.add(target)
                        else:
                            nxt.append((target, None))
            deferred -= {t[0] for t in nxt}
            tasks = nxt
        self.saver.storage[tid] = {"state": copy.deepcopy(state), "tasks": [], "deferred": set(), "next": ()}
        return state

    def get_state(self, config):
        ck = self.saver.storage.get(config["configurable"]["thread_id"], {"state": {}, "next": ()})
        return _Snap(ck["state"], ck["next"])
