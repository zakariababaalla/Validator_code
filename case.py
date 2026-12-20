from iotdsl import *
good = """Class: TemperatureSensor
  Type: Sensor
  Attributes:
    sensorId: String
    temperature: Float
  Methods:
    measureTemperature(): Float

Class: OccupancySensor
  Type: Sensor
  Attributes:
    sensorId: String
  Methods:
    measureOccupancy(): Boolean

Class: IoTGateway
  Type: IoTGateway
  Attributes:
    gatewayId: String
  Methods:
    receiveData(): void
    forwardData(): void

Class: CloudPlatform
  Type: CloudPlatform
  Methods:
    storeData(): void

Class: RegulationService
  Type: IoTService
  Attributes:
    threshold: Float
  Methods:
    evaluateRule(): Boolean

Class: HVACActuator
  Type: Actuator
  Methods:
    activate(): void
    deactivate(): void

Class: Zigbee
  Type: CommunicationInterface

Class: MQTT
  Type: CommunicationInterface

Relation:
  TemperatureSensor Association IoTGateway [0..*]
  OccupancySensor Association IoTGateway [0..*]
  HVACActuator Association IoTGateway
  IoTGateway Association CloudPlatform [1]
  RegulationService Association TemperatureSensor
  RegulationService Association HVACActuator
  IoTGateway Association Zigbee
  CloudPlatform Association MQTT
"""
m = parse(good); print("valid:", validate(m))
bad = good.replace("    measureTemperature(): Float","    measureTemperature(): Float\n    activateHVAC(): void").replace("Class: MQTT\n  Type: CommunicationInterface","Class: MQTT\n  Type: IoTDevice").replace("  OccupancySensor Association IoTGateway [0..*]\n","")
for v in validate(parse(bad)): print(v)
open("case_valid.dsl","w").write(good)
print(to_plantuml(m)[:200])
