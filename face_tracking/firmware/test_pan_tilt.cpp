#include "esp32_s3/pan_tilt.hpp"
#include <cassert>

int main() {
    PanTilt rig({35, 145, 90}, {45, 135, 90}, 1000);
    assert(!rig.track(146, 90, 100));
    assert(!rig.track(NAN, 90, 100));
    assert(rig.track(100, 80, 100));
    rig.step(120, 0.25);
    assert(rig.pan == 90.25 && rig.tilt == 89.75 && rig.moving());
    rig.step(1100, 0.25);
    assert(!rig.moving() && rig.pan == 90.25 && rig.tilt == 89.75);
    assert(rig.track(35, 135, 1200));
    rig.step(1220, 0.25);
    rig.stop();
    assert(!rig.moving() && rig.pan == 90 && rig.tilt == 90);
}
