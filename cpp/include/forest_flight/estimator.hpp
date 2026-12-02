// C++20 port of the unified flight stack:
//   - WindEstimator (velocity-differencing disturbance observer)
//   - AccelWindEstimator (accelerometer + modelled thrust wind observer)
//   - TiltWindEstimator (attitude + modelled thrust arbiter)
//   - WindConsistencyMonitor (fault detection, isolation, and continuous unlatching)
//   - RangeMemoryFilter (ego-centric odometry-integrated obstacle memory for forward beams)
//   - UnifiedObsBuilder (96-float observation assembly for unified policies)
//
// Zero dynamic allocation in the control loop. Matches forest_flight/estimator.py and
// forest_flight/env.py to floating-point precision.
#pragma once

#include <array>
#include <cstddef>
#include <span>

#include "forest_flight/math.hpp"
#include "forest_flight/params.hpp"

namespace ff {

inline constexpr double kVelocityScale = 5.0;
inline constexpr double kSpinScale = 10.0;
inline constexpr double kTimestep = 0.002;
inline constexpr int kNumRanges = 27;
inline constexpr int kNumFanBeams = 21;
inline constexpr int kUnifiedObsSize = 96;

// Rotate `v` by the rotation vector `rotation` (Rodrigues' formula).
Vec3 turn(const Vec3& v, const Vec3& rotation);

class WindEstimator {
 public:
  explicit WindEstimator(QuadParams params = {}, double motor_lag = 0.07, double smoothing = 0.0,
                         double control_step = 0.02, int n_ranges = kNumRanges);

  void reset();
  Vec3 update_raw(const Vec3& vel_body, const Vec3& down, const Vec3& spin, double thrust_cmd);
  Vec3 update_obs(std::span<const float> obs);
  const Vec3& estimate() const { return estimate_; }

 private:
  QuadParams params_;
  double motor_lag_;
  double smoothing_;
  double dt_;
  double weight_;
  int substeps_;
  int command_at_;
  bool has_prev_ = false;
  Vec3 prev_velocity_ = {0.0, 0.0, 0.0};
  Vec3 prev_spin_ = {0.0, 0.0, 0.0};
  double thrust_;
  Vec3 estimate_ = {0.0, 0.0, 0.0};
};

class AccelWindEstimator {
 public:
  explicit AccelWindEstimator(QuadParams params = {}, double motor_lag = 0.07, double smoothing = 0.2,
                              double control_step = 0.02, int n_ranges = kNumRanges);

  void reset();
  Vec3 update_raw(const Vec3& down, const Vec3& spin, double thrust_cmd, const Vec3& specific_force);
  Vec3 update_obs(std::span<const float> obs, const Vec3& specific_force);
  const Vec3& estimate() const { return estimate_; }

 private:
  QuadParams params_;
  double motor_lag_;
  double smoothing_;
  double dt_;
  double weight_;
  int substeps_;
  int command_at_;
  bool has_prev_ = false;
  Vec3 prev_spin_ = {0.0, 0.0, 0.0};
  double thrust_;
  Vec3 estimate_ = {0.0, 0.0, 0.0};
};

class TiltWindEstimator {
 public:
  explicit TiltWindEstimator(QuadParams params = {}, double motor_lag = 0.07, double smoothing = 0.8,
                             double control_step = 0.02, int n_ranges = kNumRanges);

  void reset();
  Vec3 update_raw(const Vec3& down, const Vec3& spin, double thrust_cmd);
  Vec3 update_obs(std::span<const float> obs);
  const Vec3& estimate() const { return estimate_; }

 private:
  QuadParams params_;
  double motor_lag_;
  double smoothing_;
  double dt_;
  double weight_;
  int substeps_;
  int command_at_;
  bool has_prev_ = false;
  Vec3 prev_spin_ = {0.0, 0.0, 0.0};
  double thrust_;
  Vec3 estimate_ = {0.0, 0.0, 0.0};
};

enum class MonitorFallback : int {
  kBlank = 0,
  kReference = 1,
  kIsolate = 2,
};

enum class IsolatedChannel : int {
  kNone = 0,
  kPrimary = 1,
  kReference = 2,
};

struct MonitorConfig {
  double threshold = 0.15;
  int trip_steps = 5;
  int warmup_steps = 10;
  bool latch = true;
  MonitorFallback fallback = MonitorFallback::kBlank;
  double isolate_margin = 0.10;
  double isolate_max_err = 0.15;
  int isolate_steps = 5;
  int isolate_warmup = 50;
  double isolate_unlatch_err = 0.0;  // <= 0 disables unlatching (matches Python None)
  int isolate_unlatch_steps = 15;
};

class WindConsistencyMonitor {
 public:
  explicit WindConsistencyMonitor(MonitorConfig config = {});

  void reset();
  Vec3 check(const Vec3& primary, const Vec3& reference, const Vec3* arbiter = nullptr);

  bool tripped() const { return tripped_; }
  int trip_step() const { return trip_step_; }  // 0 if never tripped
  IsolatedChannel isolated() const { return isolated_; }
  int isolate_step() const { return isolate_step_; }  // 0 if never isolated
  IsolatedChannel ever_isolated() const { return ever_isolated_; }
  int unlatch_count() const { return unlatch_count_; }

 private:
  void update_isolation(const Vec3& primary, const Vec3& reference, const Vec3& arbiter);
  Vec3 fallback_value(const Vec3& primary, const Vec3& reference, const Vec3* arbiter);

  MonitorConfig cfg_;
  int step_ = 0;
  int above_ = 0;
  bool tripped_ = false;
  int trip_step_ = 0;
  IsolatedChannel isolated_ = IsolatedChannel::kNone;
  int isolate_step_ = 0;
  IsolatedChannel ever_isolated_ = IsolatedChannel::kNone;
  int unlatch_count_ = 0;
  IsolatedChannel iso_cand_ = IsolatedChannel::kNone;
  int iso_count_ = 0;
  int unlatch_above_ = 0;
};

struct RangeMemoryConfig {
  double ttl = 1.0;
  double half_width_deg = 2.5;
  double min_store_range = 0.35;
  double max_store_range = 3.95;
  double min_project_range = 0.15;
  double z_band = 0.50;
  double control_step = 0.02;
  bool only_fill_clear = true;
};

class RangeMemoryFilter {
 public:
  static constexpr int kMaxPoints = 256;

  explicit RangeMemoryFilter(QuadParams params = {}, RangeMemoryConfig config = {});

  void reset();
  // Reads `ranges_in` (normalised [0, 1], length n_ranges) and writes filtered values to `ranges_out`.
  void update(const Mat3& rot, const Vec3& vel_body, std::span<const double> ranges_in,
              std::span<double> ranges_out);

 private:
  struct Point {
    Vec3 pos = {0.0, 0.0, 0.0};
    double age = 0.0;
  };

  double beam_range_;
  double ttl_;
  double half_width_rad_;
  double min_store_range_;
  double max_store_range_;
  double min_project_range_;
  double z_band_;
  double dt_;
  bool only_fill_clear_;

  int n_fan_ = 0;
  std::array<int, kNumFanBeams> fan_idx_{};
  std::array<double, kNumFanBeams> fan_angles_{};
  std::array<double, kNumFanBeams> fan_cos_{};
  std::array<double, kNumFanBeams> fan_sin_{};

  Vec3 odom_pos_ = {0.0, 0.0, 0.0};
  Vec3 prev_vel_world_ = {0.0, 0.0, 0.0};
  bool has_prev_ = false;
  std::array<Point, kMaxPoints> pts_{};
  int write_idx_ = 0;
  int count_ = 0;
};

// Assembles the 96-float observation for unified policies (action_history=8, velocity_history=8, wind_shown=true).
class UnifiedObsBuilder {
 public:
  static constexpr int kActionHistory = 8;
  static constexpr int kVelocityHistory = 8;

  UnifiedObsBuilder();
  void reset();
  // Call after each control step (before the next `build`), matching ForestFlightEnv._finish_step.
  void record_action(const std::array<double, 4>& action);
  // Build the 96-float observation and shift the internal velocity history buffer.
  void build(const Vec3& vel_body, const Mat3& rot, const Vec3& omega, const Vec3& pos,
             const Vec3& goal, std::span<const double> ranges_norm, const Vec3& wind_shown,
             std::span<float> obs_out);

 private:
  std::array<std::array<double, 4>, kActionHistory> past_actions_{};
  std::array<Vec3, kVelocityHistory - 1> past_vel_{};
};

}  // namespace ff
