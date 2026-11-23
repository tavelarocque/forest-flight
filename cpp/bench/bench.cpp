// Timing of the two things that run inside the control loop: policy inference and one
// planning step of the classical pilot. Reports per-call latency in microseconds.
//
//   ff_bench path/to/policy.bin
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <random>
#include <vector>

#include "forest_flight/gap_pilot.hpp"
#include "forest_flight/policy.hpp"

namespace {

struct Stats {
  double mean, p50, p99, max;
};

template <typename Fn>
Stats time_calls(int calls, Fn&& fn) {
  std::vector<double> us(calls);
  for (int i = 0; i < calls; ++i) {
    const auto start = std::chrono::steady_clock::now();
    fn(i);
    us[i] = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count();
  }
  std::sort(us.begin(), us.end());
  double sum = 0.0;
  for (double v : us) sum += v;
  return {sum / calls, us[calls / 2], us[static_cast<std::size_t>(calls * 0.99)], us.back()};
}

void report(const char* name, const Stats& s, double period_us) {
  std::printf("%-28s mean %7.2f  p50 %7.2f  p99 %7.2f  max %8.2f us   (p99 is %.2f%% of a %.0f us period)\n",
              name, s.mean, s.p50, s.p99, s.max, 100.0 * s.p99 / period_us, period_us);
}

}  // namespace

int main(int argc, char** argv) {
  const int calls = 200000;
  std::mt19937 rng(0);
  std::uniform_real_distribution<float> unit(-1.0f, 1.0f);
  std::uniform_real_distribution<double> range(0.3, 4.0);

  // Classical pilot: one planning step with every beam returning an obstacle (worst case).
  ff::GapPilot pilot;
  const std::size_t n_beams = ff::QuadParams{}.beam_angles_deg.size();
  std::vector<std::vector<double>> scans(64, std::vector<double>(n_beams));
  for (auto& scan : scans)
    for (auto& r : scan) r = range(rng);
  const ff::Mat3 level = {1, 0, 0, 0, 1, 0, 0, 0, 1};
  double sink = 0.0;
  const Stats plan = time_calls(calls, [&](int i) {
    pilot.plan({0, 0, 1}, level, scans[i % scans.size()], {10, 0, 1});
    sink += pilot.heading();
  });
  const Stats control = time_calls(calls, [&](int) {
    const ff::Vec4 f = pilot.control({0, 0, 1}, {1, 0, 0}, level, {0, 0, 0}, {10, 0, 1});
    sink += f[0];
  });
  std::printf("%d calls each, single thread\n", calls);
  report("gap pilot plan (50 Hz)", plan, 20000.0);
  report("gap pilot control (500 Hz)", control, 2000.0);

  if (argc > 1) {
    ff::Policy policy(argv[1]);
    std::vector<std::vector<float>> observations(64, std::vector<float>(policy.observation_size()));
    for (auto& obs : observations)
      for (auto& v : obs) v = unit(rng);
    std::vector<float> action(policy.action_size());
    const Stats act = time_calls(calls, [&](int i) {
      policy.act(observations[i % observations.size()], action);
      sink += action[0];
    });
    report("policy inference (50 Hz)", act, 20000.0);
  } else {
    std::printf("(pass a policy .bin file to time inference as well)\n");
  }
  return sink == 12345.678 ? 1 : 0;  // keeps the optimiser from discarding the work
}
