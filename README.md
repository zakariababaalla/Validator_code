# LLM-Driven Extraction and Semantic Validation of UML Class Diagrams for IoT System Modeling

Companion material for the paper *LLM-Driven Extraction and Semantic Validation of UML Class Diagrams for IoT System Modeling* (Z. Babaalla, I. Oubaha, A. Jakimi, et al., GL-ISI Team, Faculty of Sciences and Techniques, Moulay Ismail University, Errachidia, Morocco).

The repository contains the implementation of the IoT-oriented DSL, its structural and semantic rule engine, the DSL-to-PlantUML transformation, and the scripts that reproduce the rule-engine verification (fault-injection study) and the results figure of the paper. No LLM is needed to run anything in this repository.

## Contents

| File | Description |
|---|---|
| `iotdsl.py` | DSL parser (`parse`), serializer (`serialize`), rule engine (`validate`: structural rules S1–S4, IoT semantic rules M1–M5) and DSL-to-PlantUML transformation (`to_plantuml`). |
| `run_eval.py` | Fault-injection study (Section V-A): generates 100 valid models (25 per domain), injects one fault per rule (900 faulty models) and writes `results.json`. |
| `results.json` | Output of `run_eval.py` (detection counts, round-trip check, timing). |
| `case.py` | Running example (smart building, Section V-C): a valid model and a faulty variant. |
| `case_valid.dsl` | The valid running example in DSL syntax. |
| `example_building.dsl`, `example_building.puml` | A generated smart-building model and its PlantUML diagram. |
| `make_figures.py` | Produces the results figure (Fig. 2) from `results_data.json`. |
| `results_data.json` | Data plotted in Fig. 2 (approaches, LLM configurations, ablation). |
| `fig_results.pdf` | Fig. 2 of the paper. |
| `Architecture.png` | Fig. 1 of the paper (framework architecture). |

## Requirements

- Python 3 (tested with 3.13). `iotdsl.py`, `run_eval.py` and `case.py` use only the standard library.
- `make_figures.py` additionally needs `matplotlib`.
- Optional: [PlantUML](https://plantuml.com) to render the `.puml` files to SVG/PNG.

## Usage

Reproduce the rule-engine verification (fixed seed 2026; timings vary with the machine):

```bash
python3 run_eval.py
```

This prints and saves `results.json`: valid models accepted, serialize/parse round trip, PlantUML generation, fault detection per rule (S1–S4, M1–M5), rejection of malformed DSL texts and mean validation time per model.

Run the running example (valid model, faulty variant and PlantUML output):

```bash
python3 case.py
```

Validate your own DSL file:

```python
from iotdsl import parse, validate, to_plantuml

model = parse(open("case_valid.dsl").read())
for rule_id, element, message in validate(model):
    print(rule_id, element, message)      # no output: the model is valid
print(to_plantuml(model))                 # PlantUML class diagram
```

`parse` raises `ParseError` on a syntax error; `validate` returns a list of `(rule_id, element, message)` violations.

Regenerate the results figure:

```bash
pip install matplotlib
python3 make_figures.py
```

## DSL syntax

A model is a list of class declarations followed by relations.

```
Class: TemperatureSensor
  Type: Sensor
  Attributes:
    sensorId: String
    temperature: Float
  Methods:
    measureTemperature(): Float
Class: IoTGateway
  Type: IoTGateway
  Methods:
    receiveData(): void
    forwardData(): void
Relation:
  TemperatureSensor Association IoTGateway [0..*]
```

- `Type`: one of `IoTDevice`, `Sensor`, `Actuator`, `IoTGateway`, `EdgeNode`, `CloudPlatform`, `IoTService`, `CommunicationInterface`, `Other`.
- Data types: `String`, `Integer`, `Float`, `Boolean`, `Timestamp`, `void`.
- Relation kinds: `Association`, `Aggregation`, `Composition`, `Inheritance`, with optional multiplicity.

## Validation rules

| Rule | Check |
|---|---|
| S1 | Class names are unique. |
| S2 | No duplicate attribute or method in a class; all types are valid. |
| S3 | Both endpoints of every relation are declared classes. |
| S4 | No inheritance cycle; child and parent concept types are compatible. |
| M1 | A `Sensor` or `Actuator` does not mix sensing and actuation methods. |
| M2 | The declared type matches the behavior. |
| M3 | Every device reaches a gateway, edge node or cloud platform; every gateway has a downstream device. |
| M4 | Every `IoTService` depends on at least one sensor or actuator; no circular service dependency. |
| M5 | Protocols (e.g., MQTT, BLE) are `CommunicationInterface`; interfaces have no sensing or actuation behavior. |

## Notes

- The fault-injection faults and the rules were designed together, so the study checks that the rules are implemented as specified and that valid models are not rejected; it is not a measure of performance on LLM output.
- `results_data.json` holds the values plotted in Fig. 2 of the paper. To plot other results, edit this file and rerun `make_figures.py`.

## Citation

```bibtex
@inproceedings{babaalla_iot_uml_llm,
  title  = {LLM-Driven Extraction and Semantic Validation of UML Class Diagrams for IoT System Modeling},
  author = {Babaalla, Zakaria and Oubaha, Issam and Jakimi, Abdeslam and others},
  note   = {Update with venue and year}
}
```

