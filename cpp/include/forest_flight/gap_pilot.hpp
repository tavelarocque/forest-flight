// Classical sense-and-avoid pilot: steer for the free heading nearest the goal.
// A port of GapPilot in forest_flight/pilots.py, split the way flight code usually is:
// a slow planning step (50 Hz) and a fast control step (500 Hz).
#pragma once

#include <optional>
#include <span>
#include <vector>

#include "forest_flight/controller.hpp"

namespace ff {

struct GapPilotConfig {
  double cruise = 2.5;     // m/s
  double clearance = 0.35; // m kept between the vehicle centre and any obstacle point
  double horizon = 2.5;    // m a heading must be clear for to count as free
  int plan_every = 10;     // control steps between plans
};

class GapPilot {
 public:
  explicit GapPilot(const QuadParams& params = {}, const GapPilotConfig& config = {});

  void reset();
  // True when the next control step should be preceded by a plan().
  bool plan_due() const { return count_ % config_.plan_every == 0; }
  // Choose a heading and a speed from the current range readings (metres, one per beam).
  void plan(const Vec3& pos, const Mat3& rot, std::span<const double> ranges, const Vec3& goal);
  // One control step: four rotor thrusts that fly the planned heading.
  Vec4 control(const Vec3& pos, const Vec3& vel, const Mat3& rot, const Vec3& omega, const Vec3& goal);

  double heading() const { return heading_.value_or(0.0); }
  double speed() const { return speed_; }

 private:
  QuadParams params_;
  GapPilotConfig config_;
  CascadedController ctrl_;
  std::vector<Vec3> beam_dirs_;   // unit vectors in the body frame
  std::vector<double> offsets_;   // candidate headings relative to the nose, rad
  std::vector<double> px_, py_;   // obstacle points, reused between plans (no allocation)
  double seconds_ahead_;
  long count_ = 0;
  std::optional<double> heading_;
  double speed_ = 0.0;
};

}  // namespace ff
