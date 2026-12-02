// Timing of the components that run inside the control loop: classical pilot, rate
// controller, unified stack (range memory, wind estimators, consistency monitor,
// observation assembly), and policy inference. Reports per-call latency in microseconds.
//
//   ff_bench path/to/policy.bin
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <random>
#include <vector>

#include "forest_flight/controller.hpp"
#include "forest_flight/estimator.hpp"
#include "forest_flight/gap_pilot.hpp"
#include "forest_flight/policy.hpp"

namespace {

struct Stats {
  double mean, p50, p99, max;
};

template <typename Fn>
Stats time_calls(int calls, Fn&& fn) {
  std::vector<double> us(static_cast<std::size_t>(calls));
  for (int i = 0; i < calls; ++i) {
    const auto start = std::chrono::steady_clock::now();
    fn(i);
    us[static_cast<std::size_t>(i)] =
        std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count();
  }
  std::sort(us.begin(), us.end());
  double sum = 0.0;
  for (double v : us) sum += v;
  return {sum / calls, us[static_cast<std::size_t>(calls / 2)],
          us[static_cast<std::size_t>(calls * 0.99)], us.back()};
}

void report(const char* name, const Stats& s, double period_us) {
  std::printf("%-34s mean %7.2f  p50 %7.2f  p99 %7.2f  max %8.2f us   (p99 is %.2f%% of a %.0f us period)\n",
              name, s.mean, s.p50, s.p99, s.max, 100.0 * s.p99 / period_us, period_us);
}

}  // namespace

int main(int argc, char** argv) {
  const int calls = 200000;
  std::mt19937 rng(0);
  std::uniform_real_distribution<float> unit(-1.0f, 1.0f);
  std::uniform_real_distribution<double> range(0.3, 4.0);
  std::uniform_real_distribution<double> range_norm(0.1, 1.0);

  // Classical pilot: one planning step with every beam returning an obstacle (worst case).
  ff::GapPilot pilot;
  const std::size_t n_beams = ff::QuadParams{}.beam_angles_deg.size();
  std::vector<std::vector<double>> scans(64, std::vector<double>(n_beams));
  for (auto& scan : scans)
    for (auto& r : scan) r = range(rng);
  const ff::Mat3 level = {1, 0, 0, 0, 1, 0, 0, 0, 1};
  double sink = 0.0;
  const Stats plan = time_calls(calls, [&](int i) {
    pilot.plan({0, 0, 1}, level, scans[static_cast<std::size_t>(i) % scans.size()], {10, 0, 1});
    sink += pilot.heading();
  });
  const Stats control = time_calls(calls, [&](int) {
    const ff::Vec4 f = pilot.control({0, 0, 1}, {1, 0, 0}, level, {0, 0, 0}, {10, 0, 1});
    sink += f[0];
  });
  ff::RateController rate_ctrl;
  const Stats rate = time_calls(calls, [&](int) {
    const ff::Vec4 f = rate_ctrl(0.27, {0.2, -0.1, 0.05}, {0.1, 0.0, -0.05});
    sink += f[0];
  });

  // Unified stack components (50 Hz): RangeMemoryFilter + 3 wind estimators + WindConsistencyMonitor + UnifiedObsBuilder.
  std::vector<std::array<double, ff::kNumRanges>> norm_scans(64);
  for (auto& s : norm_scans)
    for (double& v : s) v = range_norm(rng);
  ff::RangeMemoryFilter mem;
  ff::AccelWindEstimator accel_est;
  ff::WindEstimator vel_est;
  ff::TiltWindEstimator tilt_est;
  ff::MonitorConfig mcfg;
  mcfg.fallback = ff::MonitorFallback::kIsolate;
  mcfg.isolate_unlatch_err = 0.15;
  ff::WindConsistencyMonitor mon(mcfg);
  ff::UnifiedObsBuilder obs_builder;
  std::array<double, ff::kNumRanges> filtered{};
  std::array<float, ff::kUnifiedObsSize> obs{};
  // Warm up ring buffer to full capacity (worst-case projection cost).
  for (int i = 0; i < 64; ++i) {
    mem.update(level, {1.5, 0.1, 0.0}, norm_scans[static_cast<std::size_t>(i)], filtered);
  }
  const Stats mem_stats = time_calls(calls, [&](int i) {
    mem.update(level, {1.5, 0.1, 0.0}, norm_scans[static_cast<std::size_t>(i) % norm_scans.size()], filtered);
    sink += filtered[0];
  });
  const Stats est_mon_stats = time_calls(calls, [&](int) {
    const ff::Vec3 p = accel_est.update_raw({0, 0, -1}, {0.1, -0.1, 0.05}, 0.05, {0.2, -0.1, 9.81});
    const ff::Vec3 r = vel_est.update_raw({1.5, 0.1, 0.0}, {0, 0, -1}, {0.1, -0.1, 0.05}, 0.05);
    const ff::Vec3 a = tilt_est.update_raw({0, 0, -1}, {0.1, -0.1, 0.05}, 0.05);
    const ff::Vec3 w = mon.check(p, r, &a);
    obs_builder.build({1.5, 0.1, 0.0}, level, {0.1, -0.1, 0.05}, {2.0, 0.0, 1.0}, {10.0, 0.0, 1.0},
                      filtered, w, obs);
    sink += obs[93];
  });

  std::printf("%d calls each, single thread\n", calls);
  report("gap pilot plan (50 Hz)", plan, 20000.0);
  report("gap pilot control (500 Hz)", control, 2000.0);
  report("rate controller (500 Hz)", rate, 2000.0);
  report("range memory filter (50 Hz)", mem_stats, 20000.0);
  report("wind est+monitor+obs (50 Hz)", est_mon_stats, 20000.0);

  if (argc > 1) {
    ff::Policy policy(argv[1]);
    std::vector<std::vector<float>> observations(64, std::vector<float>(static_cast<std::size_t>(policy.observation_size())));
    for (auto& o : observations)
      for (auto& v : o) v = unit(rng);
    std::vector<float> action(static_cast<std::size_t>(policy.action_size()));
    const Stats act = time_calls(calls, [&](int i) {
      policy.act(observations[static_cast<std::size_t>(i) % observations.size()], action);
      sink += action[0];
    });
    report("policy inference (50 Hz)", act, 20000.0);
    if (policy.observation_size() == ff::kUnifiedObsSize) {
      const Stats full = time_calls(calls, [&](int i) {
        mem.update(level, {1.5, 0.1, 0.0}, norm_scans[static_cast<std::size_t>(i) % norm_scans.size()], filtered);
        const ff::Vec3 p = accel_est.update_raw({0, 0, -1}, {0.1, -0.1, 0.05}, 0.05, {0.2, -0.1, 9.81});
        const ff::Vec3 r = vel_est.update_raw({1.5, 0.1, 0.0}, {0, 0, -1}, {0.1, -0.1, 0.05}, 0.05);
        const ff::Vec3 a = tilt_est.update_raw({0, 0, -1}, {0.1, -0.1, 0.05}, 0.05);
        const ff::Vec3 w = mon.check(p, r, &a);
        obs_builder.build({1.5, 0.1, 0.0}, level, {0.1, -0.1, 0.05}, {2.0, 0.0, 1.0}, {10.0, 0.0, 1.0},
                          filtered, w, obs);
        policy.act(obs, action);
        obs_builder.record_action({action[0], action[1], action[2], action[3]});
        sink += action[0];
      });
      report("full unified step (50 Hz)", full, 20000.0);
    }
  } else {
    std::printf("(pass a policy .bin file to time inference as well)\n");
  }
  return sink == 12345.678 ? 1 : 0;  // keeps the optimiser from discarding the work
}
