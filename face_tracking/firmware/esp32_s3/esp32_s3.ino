#if !__has_include("board_config.h")
#error "Copy board_config.example.h to board_config.h and configure the actual board."
#endif
#include "board_config.h"
#include "pan_tilt.hpp"
#include <ArduinoJson.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp_camera.h>
#include <esp_http_server.h>

static_assert(PAN_MIN_DEG >= 0 && PAN_MAX_DEG <= 180 && PAN_MIN_DEG < PAN_MAX_DEG &&
    PAN_MIN_DEG <= PAN_NEUTRAL_DEG && PAN_NEUTRAL_DEG <= PAN_MAX_DEG, "Invalid pan limits");
static_assert(TILT_MIN_DEG >= 0 && TILT_MAX_DEG <= 180 && TILT_MIN_DEG < TILT_MAX_DEG &&
    TILT_MIN_DEG <= TILT_NEUTRAL_DEG && TILT_NEUTRAL_DEG <= TILT_MAX_DEG, "Invalid tilt limits");
static_assert(PAN_GPIO != TILT_GPIO && PAN_PULSE_MIN_US > 0 && PAN_PULSE_MIN_US < PAN_PULSE_MAX_US &&
    PAN_PULSE_MAX_US < 20000 && TILT_PULSE_MIN_US > 0 && TILT_PULSE_MIN_US < TILT_PULSE_MAX_US &&
    TILT_PULSE_MAX_US < 20000, "Invalid servo output calibration");

WebServer commands(80);
PanTilt rig({PAN_MIN_DEG, PAN_MAX_DEG, PAN_NEUTRAL_DEG},
            {TILT_MIN_DEG, TILT_MAX_DEG, TILT_NEUTRAL_DEG}, 1000);
bool cameraReady = false, outputsReady = false;

void reply(int code = 200) {
    JsonDocument result;
    result["pan_deg"] = rig.targetPan;
    result["tilt_deg"] = rig.targetTilt;
    result["moving"] = rig.moving();
    result["camera_ready"] = cameraReady;
    String body;
    serializeJson(result, body);
    commands.send(code, "application/json", body);
}

esp_err_t stream(httpd_req_t* request) {
    httpd_resp_set_type(request, "multipart/x-mixed-replace;boundary=frame");
    for (;;) {
        camera_fb_t* frame = esp_camera_fb_get();
        if (!frame) return ESP_FAIL;
        char header[90];
        int size = snprintf(header, sizeof(header), "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n",
                            static_cast<unsigned>(frame->len));
        esp_err_t status = httpd_resp_send_chunk(request, header, size);
        if (status == ESP_OK) status = httpd_resp_send_chunk(request, reinterpret_cast<const char*>(frame->buf), frame->len);
        esp_camera_fb_return(frame);
        if (status != ESP_OK || httpd_resp_send_chunk(request, "\r\n", 2) != ESP_OK) return ESP_FAIL;
    }
}

bool startCamera() {
    if (!psramFound()) return false;
    camera_config_t cam{};
    cam.ledc_timer = LEDC_TIMER_0;
    cam.ledc_channel = LEDC_CHANNEL_0;
    cam.pin_d0=CAM_D0; cam.pin_d1=CAM_D1; cam.pin_d2=CAM_D2; cam.pin_d3=CAM_D3;
    cam.pin_d4=CAM_D4; cam.pin_d5=CAM_D5; cam.pin_d6=CAM_D6; cam.pin_d7=CAM_D7;
    cam.pin_xclk=CAM_XCLK; cam.pin_pclk=CAM_PCLK; cam.pin_vsync=CAM_VSYNC; cam.pin_href=CAM_HREF;
    cam.pin_sccb_sda=CAM_SIOD; cam.pin_sccb_scl=CAM_SIOC; cam.pin_pwdn=CAM_PWDN; cam.pin_reset=CAM_RESET;
    cam.xclk_freq_hz=20000000; cam.pixel_format=PIXFORMAT_JPEG; cam.frame_size=FRAMESIZE_VGA;
    cam.jpeg_quality=14; cam.fb_count=2; cam.fb_location=CAMERA_FB_IN_PSRAM; cam.grab_mode=CAMERA_GRAB_LATEST;
    return esp_camera_init(&cam) == ESP_OK;
}

void writeServo(int pin, float angle, int minUs, int maxUs) {
    float pulse = minUs + (maxUs - minUs) * angle / 180;
    ledcWrite(pin, lroundf(pulse * 16383 / 20000));
}

void setup() {
    Serial.begin(115200);
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    cameraReady = startCamera();
    if (cameraReady) {
        httpd_config_t config = HTTPD_DEFAULT_CONFIG();
        config.server_port = 81;
        httpd_handle_t server = nullptr;
        httpd_uri_t uri = {};
        uri.uri = "/stream"; uri.method = HTTP_GET; uri.handler = stream;
        cameraReady = httpd_start(&server, &config) == ESP_OK && httpd_register_uri_handler(server, &uri) == ESP_OK;
    }
    commands.on("/api/status", HTTP_GET, [] { reply(); });
    commands.on("/api/stop", HTTP_POST, [] { rig.stop(); reply(); });
    commands.on("/api/track", HTTP_POST, [] {
        JsonDocument input;
        String body = commands.arg("plain");
        if (body.length() > 1024 || deserializeJson(input, body) ||
            !input["pan_deg"].is<float>() || !input["tilt_deg"].is<float>() ||
            !AxisLimits{PAN_MIN_DEG, PAN_MAX_DEG, PAN_NEUTRAL_DEG}.accepts(input["pan_deg"].as<float>()) ||
            !AxisLimits{TILT_MIN_DEG, TILT_MAX_DEG, TILT_NEUTRAL_DEG}.accepts(input["tilt_deg"].as<float>())) {
            commands.send(400, "application/json", "{\"error\":\"invalid or out-of-range target\"}");
            return;
        }
        if (!cameraReady) { commands.send(503, "application/json", "{\"error\":\"camera unavailable\"}"); return; }
        if (!outputsReady) {
            // Channels 4 and 6 avoid the camera XCLK channel and timer.
            if (!ledcAttachChannel(PAN_GPIO, 50, 14, 4)) { reply(503); return; }
            if (!ledcAttachChannel(TILT_GPIO, 50, 14, 6)) {
                ledcDetach(PAN_GPIO);
                reply(503);
                return;
            }
            outputsReady = true;
        }
        rig.track(input["pan_deg"].as<float>(), input["tilt_deg"].as<float>(), millis());
        reply();
    });
    commands.begin();
}

void loop() {
    commands.handleClient();
    static uint32_t last = 0;
    uint32_t now = millis();
    if (now - last >= 20) {
        last = now;
        if (WiFi.status() != WL_CONNECTED) rig.stop();
        rig.step(now, .25);
        if (outputsReady) {
            writeServo(PAN_GPIO, rig.pan, PAN_PULSE_MIN_US, PAN_PULSE_MAX_US);
            writeServo(TILT_GPIO, rig.tilt, TILT_PULSE_MIN_US, TILT_PULSE_MAX_US);
        }
    }
}
