"""Controlled verification of the DSL parser, rule engine and DSL->UML transformation (no LLM involved)."""
import copy, json, random, statistics, time, sys
from iotdsl import *

DOM = {
 "SmartHome":   dict(S=["TemperatureSensor","MotionSensor","DoorSensor","LightSensor"], A=["SmartLock","LampActuator","ThermostatActuator"], V=["SecurityService","ComfortService","EnergyService"], G="HomeGateway", C="HomeCloud"),
 "SmartBuilding": dict(S=["TemperatureSensor","OccupancySensor","CO2Sensor","HumiditySensor"], A=["HVACActuator","BlindActuator","LightingActuator"], V=["RegulationService","AirQualityService","AccessService"], G="BuildingGateway", C="BuildingCloud"),
 "SmartAgriculture": dict(S=["SoilMoistureSensor","LeafWetnessSensor","WeatherSensor","TankLevelSensor"], A=["IrrigationValve","PumpActuator","FanActuator"], V=["IrrigationService","FrostAlertService","FertigationService"], G="FieldGateway", C="FarmCloud"),
 "SmartHealthcare": dict(S=["HeartRateSensor","SpO2Sensor","TemperatureSensor","FallSensor"], A=["InsulinPumpActuator","AlarmActuator","VentilatorActuator"], V=["MonitoringService","AlertService","TelemedicineService"], G="PatientGateway", C="HospitalCloud"),
}
PROTO = ["Zigbee","MQTT","BLE","CoAP","HTTP","LoRa"]

def sensor(n): return Cls(n,"Sensor",[(n[0].lower()+n[1:]+"Id","String"),("value","Float"),("unit","String")],[("measure"+n.replace("Sensor",""),"Float")])
def actuator(n): return Cls(n,"Actuator",[(n[0].lower()+n[1:]+"Id","String"),("state","Boolean")],[("activate","void"),("deactivate","void"),("setLevel","void")])
def service(n): return Cls(n,"IoTService",[("serviceId","String"),("threshold","Float")],[("evaluateRule","Boolean"),("notify","void")])

def clean_model(rng, dom):
    d = DOM[dom]; ss = rng.sample(d["S"], rng.randint(2,4)); aa = rng.sample(d["A"], rng.randint(1,2)); vv = rng.sample(d["V"], rng.randint(1,2))
    ps = rng.sample(PROTO, 2)
    m = Model()
    m.classes += [sensor(s) for s in ss] + [actuator(a) for a in aa] + [service(v) for v in vv]
    m.classes += [Cls(d["G"],"IoTGateway",[("gatewayId","String")],[("receiveData","void"),("forwardData","void")]),
                  Cls(d["C"],"CloudPlatform",[("endpoint","String")],[("storeData","void"),("analyzeData","void")])]
    m.classes += [Cls(p,"CommunicationInterface",[("bitrate","Integer"),("secure","Boolean")],[("send","void"),("receive","void")]) for p in ps]
    for s in ss: m.rels.append(Rel(s,"Association",d["G"],"0..*"))
    for a in aa: m.rels.append(Rel(a,"Association",d["G"],"0..*"))
    m.rels.append(Rel(d["G"],"Association",d["C"],"1"))
    m.rels.append(Rel(d["G"],"Association",ps[0])); m.rels.append(Rel(d["C"],"Association",ps[1]))
    for v in vv:
        m.rels.append(Rel(v,"Association",rng.choice(ss))); m.rels.append(Rel(v,"Association",rng.choice(aa)))
    return m

# --- fault injectors: each returns (mutated model, expected rule id) or None ---
def f_S1(m,rng): m=copy.deepcopy(m); m.classes.append(copy.deepcopy(rng.choice(m.classes))); return m,"S1"
def f_S2(m,rng):
    m=copy.deepcopy(m); c=rng.choice([c for c in m.classes if c.attrs]); c.attrs.append(c.attrs[0]); return m,"S2"
def f_S3(m,rng): m=copy.deepcopy(m); m.rels.append(Rel(rng.choice(m.classes).name,"Association","GhostNode")); return m,"S3"
def f_S4(m,rng):
    m=copy.deepcopy(m); a,b=[c.name for c in rng.sample(m.classes,2)]
    m.rels += [Rel(a,"Inheritance",b),Rel(b,"Inheritance",a)]; return m,"S4"
def f_M1(m,rng):
    m=copy.deepcopy(m); c=rng.choice([c for c in m.classes if c.type=="Sensor"]); c.methods.append(("activate","void")); return m,"M1"
def f_M2(m,rng):
    m=copy.deepcopy(m); c=rng.choice([c for c in m.classes if c.type=="Actuator"]); c.methods=[("measureValue","Float")]; return m,"M2"
def f_M3(m,rng):
    m=copy.deepcopy(m); c=rng.choice([c for c in m.classes if c.type=="Sensor"])
    m.rels=[r for r in m.rels if c.name not in (r.src,r.dst)]
    return m,"M3"
def f_M4(m,rng):
    m=copy.deepcopy(m); c=rng.choice([c for c in m.classes if c.type=="IoTService"])
    m.rels=[r for r in m.rels if c.name not in (r.src,r.dst) or r.kind!="Association"]
    return m,"M4"
def f_M5(m,rng):
    m=copy.deepcopy(m); c=rng.choice([c for c in m.classes if c.type=="CommunicationInterface"]); c.type="IoTDevice"; return m,"M5"
FAULTS = dict(S1=f_S1,S2=f_S2,S3=f_S3,S4=f_S4,M1=f_M1,M2=f_M2,M3=f_M3,M4=f_M4,M5=f_M5)

def main(seed=2026, per_domain=25):
    rng = random.Random(seed); clean=[]
    for dom in DOM:
        for _ in range(per_domain): clean.append((dom, clean_model(rng, dom)))
    res = dict(n_clean=len(clean))
    # round trip + false positives + timing
    fp=0; rt=0; puml=0; times=[]; sizes=[]
    for dom,m in clean:
        txt = serialize(m); t=time.perf_counter(); p = parse(txt); viol = validate(p); times.append((time.perf_counter()-t)*1000)
        rt += serialize(p)==txt; fp += len(viol)>0; puml += to_plantuml(p).startswith("@startuml"); sizes.append(len(m.classes))
    res.update(roundtrip_ok=rt, clean_models_with_violations=fp, plantuml_ok=puml,
               mean_ms=statistics.mean(times), p95_ms=sorted(times)[int(.95*len(times))], mean_classes=statistics.mean(sizes))
    # fault injection (each clean model mutated once per fault type)
    det={}
    for rid, f in FAULTS.items():
        n=hit=exact=0
        for dom,m in clean:
            mm, exp = f(m, rng); n+=1
            try: viol = validate(parse(serialize(mm)))
            except ParseError: viol=[]
            ids = {v[0] for v in viol}
            hit += exp in ids; exact += ids=={exp}
        det[rid]=dict(n=n, detected=hit, detected_only_expected=exact)
    res["fault_injection"]=det
    tot_n=sum(d["n"] for d in det.values()); tot_h=sum(d["detected"] for d in det.values())
    res["overall_detection"]=tot_h/tot_n
    # syntax errors
    bad=["Class: X\n  Type: Sensor\n  Attributes:\n    id String\n", "Class: X\n  Type: Gizmo\n", "Relation:\n  A Link B\n", "Class: X\n  Methods:\n    f: Float\n"]
    res["syntax_errors_rejected"]=sum(1 for b in bad if _raises(b)); res["syntax_errors_total"]=len(bad)
    json.dump(res, open("results.json","w"), indent=1); print(json.dumps(res, indent=1))
    open("example_building.dsl","w").write(serialize(clean[25][1])); open("example_building.puml","w").write(to_plantuml(clean[25][1]))
def _raises(t):
    try: parse(t); return False
    except ParseError: return True
if __name__=="__main__": main()
