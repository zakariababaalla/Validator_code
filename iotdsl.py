"""IoT-oriented DSL: parser, structural (S1-S4) and semantic (M1-M5) validation, DSL->PlantUML."""
import re
from dataclasses import dataclass, field

CONCEPTS = {"IoTDevice","Sensor","Actuator","IoTGateway","EdgeNode","CloudPlatform",
            "IoTService","CommunicationInterface","Other"}
DATATYPES = {"String","Integer","Float","Boolean","Timestamp","void"}
REL_KINDS = {"Association","Aggregation","Composition","Inheritance"}
SENSING = ("measure","read","sense","detect","monitor")
ACTUATION = ("activate","deactivate","set","open","close","turn","actuate","start","stop")
PROTOCOLS = {"mqtt","coap","ble","zigbee","http","lora","lorawan","amqp","modbus","zwave"}
NODES_UP = {"IoTGateway","EdgeNode","CloudPlatform"}
DEVICES = {"IoTDevice","Sensor","Actuator"}

@dataclass
class Cls:
    name: str
    type: str = "Other"
    attrs: list = field(default_factory=list)    # (name, type)
    methods: list = field(default_factory=list)  # (name, ret)

@dataclass
class Rel:
    src: str; kind: str; dst: str; mult: str = ""

@dataclass
class Model:
    classes: list = field(default_factory=list)
    rels: list = field(default_factory=list)

class ParseError(Exception): pass

def parse(text):
    m = Model(); cur = None; sect = None
    for ln, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip(): continue
        s = line.strip()
        if s.startswith("Class:"):
            cur = Cls(s[6:].strip()); m.classes.append(cur); sect = None
        elif s.startswith("Type:"):
            if cur is None: raise ParseError(f"line {ln}: Type outside class")
            t = s[5:].strip()
            if t not in CONCEPTS: raise ParseError(f"line {ln}: unknown concept {t}")
            cur.type = t
        elif s == "Attributes:": sect = "a"
        elif s == "Methods:": sect = "m"
        elif s.startswith("Relation:"):
            cur = None; sect = "r"
            body = s[9:].strip()
            if body: _rel(m, body, ln)
        elif sect == "a" and cur is not None:
            mt = re.fullmatch(r"(\w+)\s*:\s*(\w+)", s)
            if not mt: raise ParseError(f"line {ln}: bad attribute '{s}'")
            cur.attrs.append((mt[1], mt[2]))
        elif sect == "m" and cur is not None:
            mt = re.fullmatch(r"(\w+)\s*\(\s*\)\s*:\s*(\w+)", s)
            if not mt: raise ParseError(f"line {ln}: bad method '{s}'")
            cur.methods.append((mt[1], mt[2]))
        elif sect == "r": _rel(m, s, ln)
        else: raise ParseError(f"line {ln}: unexpected '{s}'")
    return m

def _rel(m, s, ln):
    mt = re.fullmatch(r"(\w+)\s+(Association|Aggregation|Composition|Inheritance)\s+(\w+)(?:\s+\[([^\]]*)\])?", s)
    if not mt: raise ParseError(f"line {ln}: bad relation '{s}'")
    m.rels.append(Rel(mt[1], mt[2], mt[3], mt[4] or ""))

def serialize(m):
    out = []
    for c in m.classes:
        out.append(f"Class: {c.name}\n  Type: {c.type}")
        if c.attrs: out.append("  Attributes:\n" + "\n".join(f"    {a}: {t}" for a,t in c.attrs))
        if c.methods: out.append("  Methods:\n" + "\n".join(f"    {a}(): {t}" for a,t in c.methods))
        out.append("")
    out.append("Relation:")
    out += [f"  {r.src} {r.kind} {r.dst}" + (f" [{r.mult}]" if r.mult else "") for r in m.rels]
    return "\n".join(out) + "\n"

def _kind(mname):
    l = mname.lower()
    return ("S" if l.startswith(SENSING) else "") + ("A" if l.startswith(ACTUATION) else "")

def _cycle(nodes, edges):
    adj = {n: [] for n in nodes}
    for a, b in edges:
        if a in adj and b in adj: adj[a].append(b)
    state = {}
    def dfs(u):
        state[u] = 1
        for v in adj[u]:
            if state.get(v) == 1: return True
            if v not in state and dfs(v): return True
        state[u] = 2; return False
    return any(n not in state and dfs(n) for n in nodes)

STRICT = {"severity": {}, "m4_transitive": False, "gateway_over_gateway": False}
# Relaxed profile for unconventional but legitimate architectures: architectural rules M3/M4
# are relaxed (service chains, hierarchical gateways) and lexicon-based heuristics M1/M2 only warn.
RELAXED = {"severity": {"M1": "warning", "M2": "warning", "M4": "warning"}, "m4_transitive": True, "gateway_over_gateway": True}

def validate_all(m, profile=STRICT):
    """Return (errors, warnings), each a list of (rule_id, element, message), under a rule profile."""
    sev = profile.get("severity", {}); errs, warns = [], []
    for v in _check(m, profile):
        lvl = sev.get(v[0], "error")
        if lvl == "error": errs.append(v)
        elif lvl == "warning": warns.append(v)
    return errs, warns

def validate(m):
    """Return list of (rule_id, element, message) under the strict (default) profile."""
    return _check(m, STRICT)

def _check(m, profile):
    v = []; names = [c.name for c in m.classes]; by = {c.name: c for c in m.classes}
    # S1
    for n in set(names):
        if names.count(n) > 1: v.append(("S1", n, "duplicate class name"))
    # S2
    for c in m.classes:
        an = [a for a,_ in c.attrs]; mn = [a for a,_ in c.methods]
        for n in set(an):
            if an.count(n) > 1: v.append(("S2", c.name, f"duplicate attribute {n}"))
        for n in set(mn):
            if mn.count(n) > 1: v.append(("S2", c.name, f"duplicate method {n}"))
        for _, t in c.attrs + c.methods:
            if t not in DATATYPES: v.append(("S2", c.name, f"unknown type {t}"))
    # S3
    for r in m.rels:
        for e in (r.src, r.dst):
            if e not in by: v.append(("S3", f"{r.src}-{r.dst}", f"undeclared class {e}"))
    for r in m.rels:  # S3 (cont.): multiplicity well-formed: n | * | n..m | n..*, with n <= m
        if r.mult:
            mt = re.fullmatch(r"(\d+|\*)(?:\.\.(\d+|\*))?", r.mult.strip())
            lo = mt[1] if mt else None; hi = mt[2] if mt and mt[2] else lo
            if not mt or (lo.isdigit() and hi.isdigit() and int(lo) > int(hi)) or (lo == "*" and mt[2] not in (None, "*")):
                v.append(("S3", f"{r.src}-{r.dst}", f"invalid multiplicity [{r.mult}]"))
    # S4
    inh = [(r.src, r.dst) for r in m.rels if r.kind == "Inheritance"]
    if _cycle(set(names), inh): v.append(("S4", "-", "inheritance cycle"))
    for ch, pa in inh:
        if ch in by and pa in by:
            tc, tp = by[ch].type, by[pa].type
            ok = tc == tp or tp in ("IoTDevice", "Other") and tc in DEVICES | {"Other"}
            if not ok: v.append(("S4", ch, f"type {tc} incompatible with parent type {tp}"))
    # M1 / M2
    for c in m.classes:
        kinds = {_kind(n) for n, _ in c.methods} - {""}
        has_s = any("S" in k for k in kinds); has_a = any("A" in k for k in kinds)
        if c.type in ("Sensor", "Actuator") and has_s and has_a:
            v.append(("M1", c.name, "mixes sensing and actuation methods"))
        elif c.type == "Actuator" and has_s and not has_a:
            v.append(("M2", c.name, "typed Actuator but only sensing behaviour"))
        elif c.type == "Sensor" and has_a and not has_s:
            v.append(("M2", c.name, "typed Sensor but only actuation behaviour"))
    # M3 (undirected reachability to gateway/edge/cloud; gateways need downstream device)
    adj = {n: set() for n in names}
    for r in m.rels:
        if r.src in adj and r.dst in adj: adj[r.src].add(r.dst); adj[r.dst].add(r.src)
    for c in m.classes:
        if c.type in DEVICES:
            seen, st = {c.name}, [c.name]
            while st:
                u = st.pop()
                for w in adj[u]:
                    if w not in seen: seen.add(w); st.append(w)
            if not any(by[w].type in NODES_UP for w in seen if w in by):
                v.append(("M3", c.name, "device not connected to gateway/edge/cloud"))
        if c.type == "IoTGateway":
            down = DEVICES | {"EdgeNode"} | ({"IoTGateway"} if profile.get("gateway_over_gateway") else set())
            if not any(by[w].type in down for w in adj[c.name] if w in by):
                v.append(("M3", c.name, "gateway without downstream device"))
    # M4
    svc_edges = []
    for c in m.classes:
        if c.type == "IoTService":
            reach, st = {c.name}, [c.name]
            while st:  # direct neighbours only, or through chains of services when m4_transitive
                u = st.pop()
                for w in adj[u]:
                    if w in by and by[w].type == "IoTService" and profile.get("m4_transitive") and w not in reach:
                        reach.add(w); st.append(w)
            if not any(by[w].type in ("Sensor", "Actuator") for u in reach for w in adj[u] if w in by):
                v.append(("M4", c.name, "service without sensor/actuator dependency"))
    for r in m.rels:
        if r.src in by and r.dst in by and by[r.src].type == by[r.dst].type == "IoTService":
            svc_edges.append((r.src, r.dst))
    if _cycle({c.name for c in m.classes if c.type == "IoTService"}, svc_edges):
        v.append(("M4", "-", "circular service dependency"))
    # M5
    for c in m.classes:
        if c.name.lower() in PROTOCOLS and c.type != "CommunicationInterface":
            v.append(("M5", c.name, "protocol modelled as non-communication concept"))
        if c.type == "CommunicationInterface" and any(_kind(n) for n, _ in c.methods):
            v.append(("M5", c.name, "communication interface with sensing/actuation behaviour"))
    return v

def to_plantuml(m):
    out = ["@startuml"]
    for c in m.classes:
        out.append(f"class {c.name} <<{c.type}>> {{")
        out += [f"  +{a}: {t}" for a, t in c.attrs] + [f"  +{a}(): {t}" for a, t in c.methods]
        out.append("}")
    arrow = {"Association": "--", "Aggregation": "o--", "Composition": "*--", "Inheritance": "--|>"}
    out += [f"{r.src} {arrow[r.kind]} " + (f'"{r.mult}" ' if r.mult else "") + r.dst for r in m.rels] + ["@enduml"]
    return "\n".join(out)
