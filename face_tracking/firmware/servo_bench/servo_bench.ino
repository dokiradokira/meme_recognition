constexpr int kServoPin = 4;
constexpr int kPwmHz = 50;
constexpr int kResolutionBits = 14;
constexpr unsigned kPeriodUs = 1000000 / kPwmHz;
constexpr unsigned kDutyScale = 1u << kResolutionBits;

void setup() {
    pinMode(kServoPin, OUTPUT);
    digitalWrite(kServoPin, LOW);
    Serial.begin(115200);
}

void loop() {
    const int command = Serial.read();
    if (command == '?') {
        Serial.println("servo-bench GPIO4 idle");
    }
    if (command != 't') {
        delay(5);
        return;
    }
    if (!ledcAttach(kServoPin, kPwmHz, kResolutionBits)) {
        Serial.println("servo-bench PWM error");
        return;
    }

    Serial.println("servo-bench started");
    constexpr unsigned pulsesUs[] = {1500, 1600, 1400, 1500};
    for (const unsigned pulseUs : pulsesUs) {
        const unsigned duty = (pulseUs * kDutyScale + kPeriodUs / 2) / kPeriodUs;
        if (!ledcWrite(kServoPin, duty)) {
            ledcDetach(kServoPin);
            pinMode(kServoPin, OUTPUT);
            digitalWrite(kServoPin, LOW);
            Serial.println("servo-bench PWM error");
            return;
        }
        delay(650);
    }
    ledcDetach(kServoPin);
    pinMode(kServoPin, OUTPUT);
    digitalWrite(kServoPin, LOW);
    // Drop commands queued while the servo was moving.
    while (Serial.read() >= 0) {}
    Serial.println("servo-bench done");
}
