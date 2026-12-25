# Validator_code

Minimal companion code for *LLM-Driven Extraction and Semantic Validation of UML Class Diagrams for IoT System Modeling*.
Python 3 standard library only; no LLM needed.

| File | Description |
|---|---|
| `iotdsl.py` | IoT-oriented DSL parser, rule engine (S1-S4 structural, M1-M5 IoT-specific) and DSL-to-PlantUML transformation. |
| `run_eval.py` | Fault-injection study: 100 valid models, 900 injected faults, 4 malformed texts, seed 2026. Writes `results.json`, `example_building.dsl` and `example_building.puml`. |
| `example_building.dsl`, `example_building.puml` | A generated example model and its PlantUML diagram. |

## Usage
```bash
python3 run_eval.py
```
```python
from iotdsl import parse, validate, to_plantuml
m = parse(open("example_building.dsl").read())
print(validate(m))        # [] if the model satisfies all rules; else (rule, element, message) tuples
print(to_plantuml(m))
```



