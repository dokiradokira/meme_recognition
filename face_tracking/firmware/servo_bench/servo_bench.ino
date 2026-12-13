constexpr int kPanPin = 4;
constexpr int kTiltPin = 5;
constexpr int kPwmHz = 50;
constexpr int kResolutionBits = 14;
constexpr unsigned kPeriodUs = 1000000 / kPwmHz;
constexpr unsigned kDutyScale = 1u << kResolutionBits;

void setup() {
    pinMode(kPanPin, OUTPUT);
    digitalWrite(kPanPin, LOW);
    pinMode(kTiltPin, OUTPUT);
    digitalWrite(kTiltPin, LOW);
    Serial.begin(115200);
}

void loop() {
    const int command = Serial.read();
    if (command == '?') {
        Serial.println("servo-bench GPIO4 pan GPIO5 tilt idle");
    }
    if (command != 'p' && command != 't') {
        delay(5);
        return;
    }
    const bool pan = command == 'p';
    const int pin = pan ? kPanPin : kTiltPin;
    if (!ledcAttach(pin, kPwmHz, kResolutionBits)) {
        Serial.println("servo-bench PWM error");
        return;
    }

    Serial.println(pan ? "servo-bench pan started" : "servo-bench tilt started");
    constexpr unsigned pulsesUs[] = {1500, 1600, 1400, 1500};
    for (const unsigned pulseUs : pulsesUs) {
        const unsigned duty = (pulseUs * kDutyScale + kPeriodUs / 2) / kPeriodUs;
        if (!ledcWrite(pin, duty)) {
            ledcDetach(pin);
            pinMode(pin, OUTPUT);
            digitalWrite(pin, LOW);
            Serial.println("servo-bench PWM error");
            return;
        }
        delay(650);
    }
    ledcDetach(pin);
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
    // Drop commands queued while the servo was moving.
    while (Serial.read() >= 0) {}
    Serial.println(pan ? "servo-bench pan done" : "servo-bench tilt done");
}
