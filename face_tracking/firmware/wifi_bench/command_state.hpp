#pragma once
#include <cmath>
#include <cstdint>

class BenchCommands {
public:
    bool track(float pan, float tilt, uint32_t now) {
        if (!std::isfinite(pan) || pan < 35 || pan > 145 ||
            !std::isfinite(tilt) || tilt < 45 || tilt > 135) return false;
        panDeg = pan;
        tiltDeg = tilt;
        accepted++;
        lastCommand = now;
        active = true;
        return true;
    }

    void stop() { active = false; }

    void step(uint32_t now, bool connected) {
        if (!connected || uint32_t(now - lastCommand) >= 1000) stop();
    }

    float panDeg = 90;
    float tiltDeg = 90;
    uint32_t accepted = 0;
    bool active = false;

private:
    uint32_t lastCommand = 0;
};
