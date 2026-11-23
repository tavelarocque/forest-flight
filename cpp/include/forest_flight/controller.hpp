// Flight controllers: a cascaded position and attitude controller, and the inner rate loop.
// Line-for-line ports of forest_flight/controller.py.
#pragma once

#include "forest_flight/math.hpp"
#include "forest_flight/params.hpp"

namespace ff {

struct Gains {
  Vec3 kp_pos = {6.0, 6.0, 10.0};
  Vec3 kd_pos = {4.0, 4.0, 5.0};
  double att_bandwidth = 25.0;  // rad/s
  double att_damping = 0.9;
  double max_tilt = 35.0 * kPi / 180.0;
};

class CascadedController {
 public:
  explicit CascadedController(const QuadParams& params = {}, const Gains& gains = {});

  // [total thrust, torque x, torque y, torque z] in the body frame.
  Vec4 wrench(const Vec3& pos, const Vec3& vel, const Mat3& rot, const Vec3& omega,
              const Vec3& target_pos, double target_yaw) const;
  // Wrench to four rotor thrusts, clipped to what the motors can deliver.
  Vec4 mix(const Vec4& wrench) const;
  Vec4 operator()(const Vec3& pos, const Vec3& vel, const Mat3& rot, const Vec3& omega,
                  const Vec3& target_pos, double target_yaw) const {
    return mix(wrench(pos, vel, rot, omega, target_pos, target_yaw));
  }
  const Gains& gains() const { return gains_; }

 private:
  QuadParams params_;
  Gains gains_;
  Vec3 k_rot_, k_rate_;
  Mat4 mixer_inv_;
};

class RateController {
 public:
  explicit RateController(const QuadParams& params = {}, double rate_gain = 40.0);
  // Collective thrust (N) and body-rate command (rad/s) to four rotor thrusts.
  Vec4 operator()(double thrust, const Vec3& rate_cmd, const Vec3& omega) const;

 private:
  QuadParams params_;
  Vec3 k_;
  Mat4 mixer_inv_;
};

}  // namespace ff
