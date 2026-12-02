#include "forest_flight/estimator.hpp"

#include <algorithm>
#include <cmath>

namespace ff {

Vec3 turn(const Vec3& v, const Vec3& rotation) {
  const double angle = norm(rotation);
  if (angle < 1e-12) return v;
  const Vec3 k = (1.0 / angle) * rotation;
  const double c = std::cos(angle);
  const double s = std::sin(angle);
  return c * v + s * cross(k, v) + (dot(k, v) * (1.0 - c)) * k;
}

namespace {
double clamp_cmd(double v) { return std::clamp(v, -1.0, 1.0); }
}  // namespace

// ---------------------------------------------------------------- WindEstimator

WindEstimator::WindEstimator(QuadParams params, double motor_lag, double smoothing,
                             double control_step, int n_ranges)
    : params_(std::move(params)),
      motor_lag_(motor_lag),
      smoothing_(smoothing),
      dt_(control_step),
      weight_(params_.mass * kGravity),
      substeps_(static_cast<int>(std::llround(control_step / kTimestep))),
      command_at_(13 + n_ranges),
      thrust_(weight_) {
  reset();
}

void WindEstimator::reset() {
  has_prev_ = false;
  prev_velocity_ = {0.0, 0.0, 0.0};
  prev_spin_ = {0.0, 0.0, 0.0};
  thrust_ = weight_;
  estimate_ = {0.0, 0.0, 0.0};
}

Vec3 WindEstimator::update_raw(const Vec3& vel_body, const Vec3& down, const Vec3& spin,
                               double thrust_cmd) {
  if (!has_prev_) {
    has_prev_ = true;
    prev_velocity_ = vel_body;
    prev_spin_ = spin;
    return estimate_;
  }

  const double asked = weight_ * (1.0 + clamp_cmd(thrust_cmd));
  double thrust = asked;
  if (motor_lag_ > 0.0) {
    const double alpha = kTimestep / motor_lag_;
    double total = 0.0;
    for (int i = 0; i < substeps_; ++i) {
      thrust_ += alpha * (asked - thrust_);
      total += thrust_;
    }
    thrust = total / static_cast<double>(substeps_);
  } else {
    thrust_ = asked;
  }

  const Vec3 turned = (0.5 * dt_) * (spin + prev_spin_);
  const Vec3 neg_turned = -1.0 * turned;
  const Vec3 acceleration = (1.0 / dt_) * (vel_body - turn(prev_velocity_, neg_turned));
  const Vec3 thrust_axis = turn({0.0, 0.0, 1.0}, -0.5 * turned);
  const Vec3 push = acceleration - kGravity * down - (thrust / params_.mass) * thrust_axis;
  Vec3 raw = (1.0 / kGravity) * push;
  raw = raw - dot(raw, down) * down;

  const Vec3 carried = turn(estimate_, neg_turned);
  const double gain = smoothing_ > 0.0 ? dt_ / (smoothing_ + dt_) : 1.0;
  estimate_ = carried + gain * (raw - carried);
  prev_velocity_ = vel_body;
  prev_spin_ = spin;
  return estimate_;
}

Vec3 WindEstimator::update_obs(std::span<const float> obs) {
  const Vec3 vel = {static_cast<double>(obs[0]) * kVelocityScale,
                    static_cast<double>(obs[1]) * kVelocityScale,
                    static_cast<double>(obs[2]) * kVelocityScale};
  const Vec3 down = {static_cast<double>(obs[3]), static_cast<double>(obs[4]),
                     static_cast<double>(obs[5])};
  const Vec3 spin = {static_cast<double>(obs[6]) * kSpinScale,
                     static_cast<double>(obs[7]) * kSpinScale,
                     static_cast<double>(obs[8]) * kSpinScale};
  const double cmd = static_cast<double>(obs[static_cast<std::size_t>(command_at_)]);
  return update_raw(vel, down, spin, cmd);
}

// ------------------------------------------------------------ AccelWindEstimator

AccelWindEstimator::AccelWindEstimator(QuadParams params, double motor_lag, double smoothing,
                                       double control_step, int n_ranges)
    : params_(std::move(params)),
      motor_lag_(motor_lag),
      smoothing_(smoothing),
      dt_(control_step),
      weight_(params_.mass * kGravity),
      substeps_(static_cast<int>(std::llround(control_step / kTimestep))),
      command_at_(13 + n_ranges),
      thrust_(weight_) {
  reset();
}

void AccelWindEstimator::reset() {
  has_prev_ = false;
  prev_spin_ = {0.0, 0.0, 0.0};
  thrust_ = weight_;
  estimate_ = {0.0, 0.0, 0.0};
}

Vec3 AccelWindEstimator::update_raw(const Vec3& down, const Vec3& spin, double thrust_cmd,
                                    const Vec3& specific_force) {
  if (!has_prev_) {
    has_prev_ = true;
    prev_spin_ = spin;
    return estimate_;
  }

  const double asked = weight_ * (1.0 + clamp_cmd(thrust_cmd));
  double thrust = asked;
  if (motor_lag_ > 0.0) {
    const double alpha = kTimestep / motor_lag_;
    for (int i = 0; i < substeps_; ++i) {
      thrust_ += alpha * (asked - thrust_);
    }
    thrust = thrust_;
  } else {
    thrust_ = asked;
  }

  const Vec3 push = specific_force - Vec3{0.0, 0.0, thrust / params_.mass};
  Vec3 raw = (1.0 / kGravity) * push;
  raw = raw - dot(raw, down) * down;

  const Vec3 turned = (0.5 * dt_) * (spin + prev_spin_);
  const Vec3 carried = turn(estimate_, -1.0 * turned);
  const double gain = smoothing_ > 0.0 ? dt_ / (smoothing_ + dt_) : 1.0;
  estimate_ = carried + gain * (raw - carried);
  prev_spin_ = spin;
  return estimate_;
}

Vec3 AccelWindEstimator::update_obs(std::span<const float> obs, const Vec3& specific_force) {
  const Vec3 down = {static_cast<double>(obs[3]), static_cast<double>(obs[4]),
                     static_cast<double>(obs[5])};
  const Vec3 spin = {static_cast<double>(obs[6]) * kSpinScale,
                     static_cast<double>(obs[7]) * kSpinScale,
                     static_cast<double>(obs[8]) * kSpinScale};
  const double cmd = static_cast<double>(obs[static_cast<std::size_t>(command_at_)]);
  return update_raw(down, spin, cmd, specific_force);
}

// ------------------------------------------------------------- TiltWindEstimator

TiltWindEstimator::TiltWindEstimator(QuadParams params, double motor_lag, double smoothing,
                                     double control_step, int n_ranges)
    : params_(std::move(params)),
      motor_lag_(motor_lag),
      smoothing_(smoothing),
      dt_(control_step),
      weight_(params_.mass * kGravity),
      substeps_(static_cast<int>(std::llround(control_step / kTimestep))),
      command_at_(13 + n_ranges),
      thrust_(weight_) {
  reset();
}

void TiltWindEstimator::reset() {
  has_prev_ = false;
  prev_spin_ = {0.0, 0.0, 0.0};
  thrust_ = weight_;
  estimate_ = {0.0, 0.0, 0.0};
}

Vec3 TiltWindEstimator::update_raw(const Vec3& down, const Vec3& spin, double thrust_cmd) {
  if (!has_prev_) {
    has_prev_ = true;
    prev_spin_ = spin;
    return estimate_;
  }

  const double asked = weight_ * (1.0 + clamp_cmd(thrust_cmd));
  double thrust = asked;
  if (motor_lag_ > 0.0) {
    const double alpha = kTimestep / motor_lag_;
    for (int i = 0; i < substeps_; ++i) {
      thrust_ += alpha * (asked - thrust_);
    }
    thrust = thrust_;
  } else {
    thrust_ = asked;
  }

  Vec3 raw = {0.0, 0.0, -(thrust / weight_)};
  raw = raw - dot(raw, down) * down;

  const Vec3 turned = (0.5 * dt_) * (spin + prev_spin_);
  const Vec3 carried = turn(estimate_, -1.0 * turned);
  const double gain = smoothing_ > 0.0 ? dt_ / (smoothing_ + dt_) : 1.0;
  estimate_ = carried + gain * (raw - carried);
  prev_spin_ = spin;
  return estimate_;
}

Vec3 TiltWindEstimator::update_obs(std::span<const float> obs) {
  const Vec3 down = {static_cast<double>(obs[3]), static_cast<double>(obs[4]),
                     static_cast<double>(obs[5])};
  const Vec3 spin = {static_cast<double>(obs[6]) * kSpinScale,
                     static_cast<double>(obs[7]) * kSpinScale,
                     static_cast<double>(obs[8]) * kSpinScale};
  const double cmd = static_cast<double>(obs[static_cast<std::size_t>(command_at_)]);
  return update_raw(down, spin, cmd);
}

// -------------------------------------------------------- WindConsistencyMonitor

WindConsistencyMonitor::WindConsistencyMonitor(MonitorConfig config) : cfg_(config) { reset(); }

void WindConsistencyMonitor::reset() {
  step_ = 0;
  above_ = 0;
  tripped_ = false;
  trip_step_ = 0;
  isolated_ = IsolatedChannel::kNone;
  isolate_step_ = 0;
  ever_isolated_ = IsolatedChannel::kNone;
  unlatch_count_ = 0;
  iso_cand_ = IsolatedChannel::kNone;
  iso_count_ = 0;
  unlatch_above_ = 0;
}

void WindConsistencyMonitor::update_isolation(const Vec3& primary, const Vec3& reference,
                                              const Vec3& arbiter) {
  const double dp = norm(primary - arbiter);
  const double dr = norm(reference - arbiter);
  if (isolated_ != IsolatedChannel::kNone) {
    if (cfg_.isolate_unlatch_err <= 0.0) return;
    const double err = (isolated_ == IsolatedChannel::kPrimary) ? dp : dr;
    if (err > cfg_.isolate_unlatch_err) {
      ++unlatch_above_;
      if (unlatch_above_ >= cfg_.isolate_unlatch_steps) {
        isolated_ = IsolatedChannel::kNone;
        iso_cand_ = IsolatedChannel::kNone;
        iso_count_ = 0;
        unlatch_above_ = 0;
        ++unlatch_count_;
      }
    } else {
      unlatch_above_ = 0;
    }
    return;
  }
  if (step_ <= cfg_.isolate_warmup) return;

  if (std::min(dp, dr) <= cfg_.isolate_max_err && std::abs(dp - dr) >= cfg_.isolate_margin) {
    const IsolatedChannel winner = (dp < dr) ? IsolatedChannel::kPrimary : IsolatedChannel::kReference;
    if (winner == iso_cand_) {
      ++iso_count_;
    } else {
      iso_cand_ = winner;
      iso_count_ = 1;
    }
    if (iso_count_ >= cfg_.isolate_steps) {
      isolated_ = winner;
      if (isolate_step_ == 0) isolate_step_ = step_;
      if (ever_isolated_ == IsolatedChannel::kNone) ever_isolated_ = winner;
      unlatch_above_ = 0;
    }
  } else {
    iso_cand_ = IsolatedChannel::kNone;
    iso_count_ = 0;
  }
}

Vec3 WindConsistencyMonitor::fallback_value(const Vec3& primary, const Vec3& reference,
                                            const Vec3* arbiter) {
  if (cfg_.fallback == MonitorFallback::kReference) return reference;
  if (cfg_.fallback == MonitorFallback::kIsolate && arbiter != nullptr) {
    update_isolation(primary, reference, *arbiter);
    if (isolated_ == IsolatedChannel::kPrimary) return primary;
    if (isolated_ == IsolatedChannel::kReference) return reference;
    return {0.0, 0.0, 0.0};
  }
  return {0.0, 0.0, 0.0};
}

Vec3 WindConsistencyMonitor::check(const Vec3& primary, const Vec3& reference,
                                   const Vec3* arbiter) {
  ++step_;
  if (tripped_ && cfg_.latch) return fallback_value(primary, reference, arbiter);
  const double residual = norm(primary - reference);
  if (step_ > cfg_.warmup_steps) {
    if (residual > cfg_.threshold) {
      ++above_;
      if (above_ >= cfg_.trip_steps) {
        tripped_ = true;
        if (trip_step_ == 0) trip_step_ = step_;
      }
    } else {
      above_ = 0;
      if (!cfg_.latch) tripped_ = false;
    }
  }
  return tripped_ ? fallback_value(primary, reference, arbiter) : primary;
}

// ------------------------------------------------------------- RangeMemoryFilter

RangeMemoryFilter::RangeMemoryFilter(QuadParams params, RangeMemoryConfig config)
    : beam_range_(params.beam_range),
      ttl_(config.ttl),
      half_width_rad_(config.half_width_deg * kPi / 180.0),
      min_store_range_(config.min_store_range),
      max_store_range_(config.max_store_range),
      min_project_range_(config.min_project_range),
      z_band_(config.z_band),
      dt_(config.control_step),
      only_fill_clear_(config.only_fill_clear) {
  n_fan_ = 0;
  for (std::size_t i = 0; i < params.beam_angles_deg.size() && n_fan_ < kNumFanBeams; ++i) {
    const double deg = params.beam_angles_deg[i];
    if (std::abs(deg) <= 60.0) {
      const double rad = deg * kPi / 180.0;
      fan_idx_[static_cast<std::size_t>(n_fan_)] = static_cast<int>(i);
      fan_angles_[static_cast<std::size_t>(n_fan_)] = rad;
      fan_cos_[static_cast<std::size_t>(n_fan_)] = std::cos(rad);
      fan_sin_[static_cast<std::size_t>(n_fan_)] = std::sin(rad);
      ++n_fan_;
    }
  }
  reset();
}

void RangeMemoryFilter::reset() {
  odom_pos_ = {0.0, 0.0, 0.0};
  prev_vel_world_ = {0.0, 0.0, 0.0};
  has_prev_ = false;
  write_idx_ = 0;
  count_ = 0;
}

void RangeMemoryFilter::update(const Mat3& rot, const Vec3& vel_body,
                               std::span<const double> ranges_in,
                               std::span<double> ranges_out) {
  std::copy(ranges_in.begin(), ranges_in.end(), ranges_out.begin());
  const Vec3 vel_world = mul(rot, vel_body);
  if (has_prev_) {
    odom_pos_ = odom_pos_ + (0.5 * dt_) * (prev_vel_world_ + vel_world);
    for (int k = 0; k < count_; ++k) pts_[static_cast<std::size_t>(k)].age += dt_;
  }
  prev_vel_world_ = vel_world;
  has_prev_ = true;

  for (int k = 0; k < n_fan_; ++k) {
    const auto uk = static_cast<std::size_t>(k);
    const auto idx = static_cast<std::size_t>(fan_idx_[uk]);
    if (idx >= ranges_out.size()) continue;
    const double r = ranges_out[idx] * beam_range_;
    if (r >= min_store_range_ && r <= max_store_range_) {
      const Vec3 b_hit = {r * fan_cos_[uk], r * fan_sin_[uk], 0.0};
      pts_[static_cast<std::size_t>(write_idx_)] = {odom_pos_ + mul(rot, b_hit), 0.0};
      write_idx_ = (write_idx_ + 1) % kMaxPoints;
      if (count_ < kMaxPoints) ++count_;
    }
  }

  if (count_ == 0 || ttl_ <= 0.0) return;

  const double clear_thresh = max_store_range_ / beam_range_;
  const Mat3 rot_t = transpose(rot);
  for (int p = 0; p < count_; ++p) {
    const Point& pt = pts_[static_cast<std::size_t>(p)];
    if (pt.age > ttl_) continue;
    const Vec3 rel_body = mul(rot_t, pt.pos - odom_pos_);
    if (rel_body[0] <= 0.0 || std::abs(rel_body[2]) > z_band_) continue;
    const double d = std::hypot(rel_body[0], rel_body[1]);
    if (d < min_project_range_ || d >= beam_range_) continue;
    const double phi = std::atan2(rel_body[1], rel_body[0]);
    const double d_norm = d / beam_range_;
    for (int k = 0; k < n_fan_; ++k) {
      const auto uk = static_cast<std::size_t>(k);
      const auto idx = static_cast<std::size_t>(fan_idx_[uk]);
      if (idx >= ranges_out.size()) continue;
      if (only_fill_clear_ && ranges_in[idx] < clear_thresh) continue;
      if (std::abs(phi - fan_angles_[uk]) <= half_width_rad_ && d_norm < ranges_out[idx]) {
        ranges_out[idx] = d_norm;
      }
    }
  }
}

// ------------------------------------------------------------- UnifiedObsBuilder

UnifiedObsBuilder::UnifiedObsBuilder() { reset(); }

void UnifiedObsBuilder::reset() {
  for (auto& a : past_actions_) a = {0.0, 0.0, 0.0, 0.0};
  for (auto& v : past_vel_) v = {0.0, 0.0, 0.0};
}

void UnifiedObsBuilder::record_action(const std::array<double, 4>& action) {
  for (int i = kActionHistory - 1; i > 0; --i) {
    past_actions_[static_cast<std::size_t>(i)] = past_actions_[static_cast<std::size_t>(i - 1)];
  }
  past_actions_[0] = action;
}

void UnifiedObsBuilder::build(const Vec3& vel_body, const Mat3& rot, const Vec3& omega,
                              const Vec3& pos, const Vec3& goal,
                              std::span<const double> ranges_norm, const Vec3& wind_shown,
                              std::span<float> obs_out) {
  const Vec3 vel_scaled = (1.0 / kVelocityScale) * vel_body;
  const Vec3 down = {-rot[6], -rot[7], -rot[8]};
  const Vec3 spin_scaled = (1.0 / kSpinScale) * omega;
  const Vec3 to_goal = goal - pos;
  const double dist = norm(to_goal);
  const double denom = std::max(dist, 1e-6);
  const Vec3 goal_dir = mul(transpose(rot), (1.0 / denom) * to_goal);

  std::size_t k = 0;
  for (int i = 0; i < 3; ++i) obs_out[k++] = static_cast<float>(vel_scaled[static_cast<std::size_t>(i)]);
  for (int i = 0; i < 3; ++i) obs_out[k++] = static_cast<float>(down[static_cast<std::size_t>(i)]);
  for (int i = 0; i < 3; ++i) obs_out[k++] = static_cast<float>(spin_scaled[static_cast<std::size_t>(i)]);
  for (int i = 0; i < 3; ++i) obs_out[k++] = static_cast<float>(goal_dir[static_cast<std::size_t>(i)]);
  obs_out[k++] = static_cast<float>(std::min(dist, 10.0) / 10.0);
  for (int i = 0; i < kNumRanges; ++i) {
    obs_out[k++] = static_cast<float>(ranges_norm[static_cast<std::size_t>(i)]);
  }
  for (int i = 0; i < kActionHistory; ++i) {
    for (int j = 0; j < 4; ++j) {
      obs_out[k++] = static_cast<float>(past_actions_[static_cast<std::size_t>(i)][static_cast<std::size_t>(j)]);
    }
  }
  for (int i = 0; i < kVelocityHistory - 1; ++i) {
    for (int j = 0; j < 3; ++j) {
      obs_out[k++] = static_cast<float>(past_vel_[static_cast<std::size_t>(i)][static_cast<std::size_t>(j)]);
    }
  }
  for (int i = 0; i < 3; ++i) obs_out[k++] = static_cast<float>(wind_shown[static_cast<std::size_t>(i)]);

  // Shift velocity history after writing observation (matches ForestFlightEnv._observe).
  for (int i = kVelocityHistory - 2; i > 0; --i) {
    past_vel_[static_cast<std::size_t>(i)] = past_vel_[static_cast<std::size_t>(i - 1)];
  }
  past_vel_[0] = vel_scaled;
}

}  // namespace ff
