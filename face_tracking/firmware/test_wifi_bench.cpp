#include "wifi_bench/command_state.hpp"
#include <cassert>

int main() {
    BenchCommands bench;
    assert(!bench.active && bench.panDeg == 90 && bench.tiltDeg == 90);
    assert(!bench.track(34, 90, 5) && !bench.track(90, NAN, 5));
    assert(bench.accepted == 0 && bench.track(95.25f, 89, 10));
    assert(bench.active && bench.accepted == 1 && bench.panDeg == 95.25f);
    bench.step(1009, true);
    assert(bench.active);
    bench.step(1010, true);
    assert(!bench.active && bench.panDeg == 95.25f);
    assert(bench.track(88, 90, 2000));
    bench.step(2001, false);
    assert(!bench.active);
    bench.step(2002, true);
    assert(!bench.active);
    assert(bench.track(90, 90, UINT32_MAX - 500));
    bench.step(498, true);
    assert(bench.active);
    bench.step(499, true);
    assert(!bench.active);
    assert(bench.track(91, 90, 600));
    bench.stop();
    assert(!bench.active && bench.accepted == 4 && bench.panDeg == 91);
}
