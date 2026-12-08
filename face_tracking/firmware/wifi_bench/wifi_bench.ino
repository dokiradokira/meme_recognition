#include <ArduinoJson.h>
#include <WebServer.h>
#include <WiFi.h>
#include "command_state.hpp"

#if __has_include("wifi_config.h")
#include "wifi_config.h"
#else
constexpr char WIFI_SSID[] = "";
constexpr char WIFI_PASSWORD[] = "";
#endif

namespace {
WebServer server(80);
BenchCommands bench;

void sendStatus() {
    bench.step(millis(), WiFi.status() == WL_CONNECTED);
    JsonDocument status;
    status["mode"] = "wifi-bench";
    status["pan_deg"] = bench.panDeg;
    status["tilt_deg"] = bench.tiltDeg;
    status["moving"] = false;
    status["active"] = bench.active;
    status["accepted"] = bench.accepted;
    String body;
    serializeJson(status, body);
    server.send(200, "application/json", body);
}

void track() {
    const String body = server.arg("plain");
    JsonDocument input;
    if (body.length() > 256 || deserializeJson(input, body) ||
        !input["pan_deg"].is<float>() || !input["tilt_deg"].is<float>() ||
        !bench.track(input["pan_deg"].as<float>(), input["tilt_deg"].as<float>(), millis())) {
        server.send(400, "application/json", "{\"error\":\"invalid or out-of-range target\"}");
        return;
    }
    Serial.printf("Accepted pan=%.3f tilt=%.3f\n", bench.panDeg, bench.tiltDeg);
    sendStatus();
}
}

void setup() {
    Serial.begin(115200);
    if (!WIFI_SSID[0]) return;
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    server.on("/api/status", HTTP_GET, sendStatus);
    server.on("/api/track", HTTP_POST, track);
    server.on("/api/stop", HTTP_POST, [] {
        bench.stop();
        Serial.println("Stopped");
        sendStatus();
    });
    server.begin();
}

void loop() {
    static bool printedConfig = false;
    static bool connectedBefore = false;
    if (!WIFI_SSID[0]) {
        if (!printedConfig && Serial) {
            Serial.println("Copy wifi_config.example.h to wifi_config.h and set your Wi-Fi.");
            printedConfig = true;
        }
        delay(100);
        return;
    }
    const bool connected = WiFi.status() == WL_CONNECTED;
    bench.step(millis(), connected);
    if (connected && !connectedBefore) {
        Serial.print("Open http://");
        Serial.print(WiFi.localIP());
        Serial.println("/api/status");
    }
    connectedBefore = connected;
    if (connected) server.handleClient();
    delay(2);
}
