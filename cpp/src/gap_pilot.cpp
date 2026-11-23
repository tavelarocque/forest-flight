#include "forest_flight/gap_pilot.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace ff {

GapPilot::GapPilot(const QuadParams& params, const GapPilotConfig& config)
    : params_(params), config_(config), ctrl_(params) {
  for (double deg : params.beam_angles_deg) {
    const double a = deg * kPi / 180.0;
    beam_dirs_.push_back({std::cos(a), std::sin(a), 0.0});
  }
  for (int deg = -60; deg <= 60; deg += 5) offsets_.push_back(deg * kPi / 180.0);
  px_.reserve(beam_dirs_.size());
  py_.reserve(beam_dirs_.size());
  // A carrot placed this many seconds of travel ahead makes the position loop cruise at
  // the requested speed.
  seconds_ahead_ = ctrl_.gains().kd_pos[0] / ctrl_.gains().kp_pos[0];
}

void GapPilot::reset() {
  count_ = 0;
  heading_.reset();
  speed_ = 0.0;
}

void GapPilot::plan(const Vec3& pos, const Mat3& rot, std::span<const double> ranges, const Vec3& goal) {
  // Obstacle points: every beam that hit something other than the ground.
  px_.clear();
  py_.clear();
  const std::size_t n = std::min(ranges.size(), beam_dirs_.size());
  for (std::size_t i = 0; i < n; ++i) {
    const double r = ranges[i];
    if (!(r < params_.beam_range - 1e-6)) continue;  // no return
    const Vec3 dir = mul(rot, beam_dirs_[i]);        // beam direction in the world frame
    // A beam pointing downward should meet flat ground at height / slope. A reading near
    // that distance is the ground, not an obstacle.
    if (dir[2] < -1e-3) {
      const double ground = pos[2] / std::max(-dir[2], 1e-3);
      if (!(r < ground - 0.15)) continue;
    }
    px_.push_back(dir[0] * r);
    py_.push_back(dir[1] * r);
  }

  const double gx = goal[0] - pos[0], gy = goal[1] - pos[1];
  const double goal_dist = std::hypot(gx, gy);
  const double goal_bearing = std::atan2(gy, gx);
  const double nose = std::atan2(rot[3], rot[0]);
  const double previous = heading_.value_or(nose);
  const double needed = std::min(config_.horizon, goal_dist);

  double best = nose, best_cost = std::numeric_limits<double>::infinity(), best_free = 0.0;
  for (double offset : offsets_) {
    const double heading = nose + offset;
    const double ux = std::cos(heading), uy = std::sin(heading);
    double free = config_.horizon;
    for (std::size_t k = 0; k < px_.size(); ++k) {
      const double along = px_[k] * ux + py_[k] * uy;
      const double across = std::fabs(px_[k] * uy - py_[k] * ux);
      if (along > 0.0 && across < config_.clearance) free = std::min(free, along);
    }
    double cost = std::fabs(wrap_angle(heading - goal_bearing)) + 0.3 * std::fabs(wrap_angle(heading - previous));
    if (free < needed) cost += 10.0 + (needed - free);  // blocked headings lose to any clear one
    if (cost < best_cost) {
      best = heading;
      best_cost = cost;
      best_free = free;
    }
  }
  heading_ = best;
  speed_ = std::clamp(1.5 * (best_free - config_.clearance), 0.3, config_.cruise);
}

Vec4 GapPilot::control(const Vec3& pos, const Vec3& vel, const Mat3& rot, const Vec3& omega, const Vec3& goal) {
  ++count_;
  const double h = heading_.value_or(0.0);
  Vec3 target = goal;  // final approach: go straight in
  if (std::hypot(goal[0] - pos[0], goal[1] - pos[1]) >= 0.8) {
    const double step = speed_ * seconds_ahead_;
    target = {pos[0] + step * std::cos(h), pos[1] + step * std::sin(h), goal[2]};
  }
  return ctrl_(pos, vel, rot, omega, target, h);
}

}  // namespace ff
