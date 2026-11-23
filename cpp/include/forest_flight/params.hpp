// Vehicle parameters. Defaults mirror forest_flight/model.py (a Crazyflie-scale quadrotor).
#pragma once

#include <vector>

#include "forest_flight/math.hpp"

namespace ff {

struct QuadParams {
  double mass = 0.027;                           // kg
  Vec3 inertia = {1.657e-5, 1.666e-5, 2.926e-5}; // kg m^2
  double arm = 0.0325;                           // rotor x and y offset from the centre, m
  double max_thrust = 0.15;                      // per rotor, N
  double yaw_coeff = 0.006;                      // rotor drag torque per newton of thrust, m
  double beam_range = 4.0;                       // m
  std::vector<double> beam_angles_deg = default_beam_angles();

  static std::vector<double> default_beam_angles();

  // [total thrust, torque x, torque y, torque z] = mixer() * rotor thrusts.
  // Rotor order: front-right, back-right, back-left, front-left.
  Mat4 mixer() const;
};

}  // namespace ff
