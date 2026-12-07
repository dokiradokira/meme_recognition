#pragma once
#include <cmath>
#include <cstdint>

struct AxisLimits {
    float min, max, neutral;
    bool accepts(float value) const { return std::isfinite(value) && value >= min && value <= max; }
};

class PanTilt {
public:
    PanTilt(AxisLimits pan, AxisLimits tilt, uint32_t watchdog)
        : pan{pan.neutral}, tilt{tilt.neutral}, targetPan{pan.neutral}, targetTilt{tilt.neutral},
          panLimits{pan}, tiltLimits{tilt}, watchdogMs{watchdog} {}

    bool track(float p, float t, uint32_t now) {
        if (!panLimits.accepts(p) || !tiltLimits.accepts(t)) return false;
        targetPan = p;
        targetTilt = t;
        lastCommand = now;
        return true;
    }

    void stop() { targetPan = pan; targetTilt = tilt; }
    bool moving() const { return pan != targetPan || tilt != targetTilt; }

    void step(uint32_t now, float maxStep) {
        if (uint32_t(now - lastCommand) >= watchdogMs) stop();
        pan += limit(targetPan - pan, maxStep);
        tilt += limit(targetTilt - tilt, maxStep);
    }

    float pan, tilt, targetPan, targetTilt;
private:
    static float limit(float d, float maxStep) { return fminf(maxStep, fmaxf(-maxStep, d)); }
    AxisLimits panLimits, tiltLimits;
    uint32_t watchdogMs, lastCommand = 0;
};
