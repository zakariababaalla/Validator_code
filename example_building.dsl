Class: OccupancySensor
  Type: Sensor
  Attributes:
    occupancySensorId: String
    value: Float
    unit: String
  Methods:
    measureOccupancy(): Float

Class: TemperatureSensor
  Type: Sensor
  Attributes:
    temperatureSensorId: String
    value: Float
    unit: String
  Methods:
    measureTemperature(): Float

Class: CO2Sensor
  Type: Sensor
  Attributes:
    cO2SensorId: String
    value: Float
    unit: String
  Methods:
    measureCO2(): Float

Class: BlindActuator
  Type: Actuator
  Attributes:
    blindActuatorId: String
    state: Boolean
  Methods:
    activate(): void
    deactivate(): void
    setLevel(): void

Class: AirQualityService
  Type: IoTService
  Attributes:
    serviceId: String
    threshold: Float
  Methods:
    evaluateRule(): Boolean
    notify(): void

Class: AccessService
  Type: IoTService
  Attributes:
    serviceId: String
    threshold: Float
  Methods:
    evaluateRule(): Boolean
    notify(): void

Class: BuildingGateway
  Type: IoTGateway
  Attributes:
    gatewayId: String
  Methods:
    receiveData(): void
    forwardData(): void

Class: BuildingCloud
  Type: CloudPlatform
  Attributes:
    endpoint: String
  Methods:
    storeData(): void
    analyzeData(): void

Class: BLE
  Type: CommunicationInterface
  Attributes:
    bitrate: Integer
    secure: Boolean
  Methods:
    send(): void
    receive(): void

Class: MQTT
  Type: CommunicationInterface
  Attributes:
    bitrate: Integer
    secure: Boolean
  Methods:
    send(): void
    receive(): void

Relation:
  OccupancySensor Association BuildingGateway [0..*]
  TemperatureSensor Association BuildingGateway [0..*]
  CO2Sensor Association BuildingGateway [0..*]
  BlindActuator Association BuildingGateway [0..*]
  BuildingGateway Association BuildingCloud [1]
  BuildingGateway Association BLE
  BuildingCloud Association MQTT
  AirQualityService Association CO2Sensor
  AirQualityService Association BlindActuator
  AccessService Association OccupancySensor
  AccessService Association BlindActuator
