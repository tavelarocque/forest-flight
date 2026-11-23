#include "forest_flight/controller.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace ff {

Mat4 inverse(const Mat4& m) {
  // Augment [m | I] and reduce the left half to the identity.
  double a[4][8];
  for (int i = 0; i < 4; ++i)
    for (int j = 0; j < 8; ++j) a[i][j] = j < 4 ? m[4 * i + j] : (j - 4 == i ? 1.0 : 0.0);
  for (int col = 0; col < 4; ++col) {
    int pivot = col;
    for (int r = col + 1; r < 4; ++r)
      if (std::fabs(a[r][col]) > std::fabs(a[pivot][col])) pivot = r;
    if (std::fabs(a[pivot][col]) < 1e-15) throw std::runtime_error("mixer matrix is singular");
    if (pivot != col) std::swap_ranges(a[pivot], a[pivot] + 8, a[col]);
    const double scale = 1.0 / a[col][col];
    for (int j = 0; j < 8; ++j) a[col][j] *= scale;
    for (int r = 0; r < 4; ++r) {
      if (r == col) continue;
      const double f = a[r][col];
      for (int j = 0; j < 8; ++j) a[r][j] -= f * a[col][j];
    }
  }
  Mat4 out{};
  for (int i = 0; i < 4; ++i)
    for (int j = 0; j < 4; ++j) out[4 * i + j] = a[i][j + 4];
  return out;
}

std::vector<double> QuadParams::default_beam_angles() {
  std::vector<double> angles;
  for (int a = -60; a <= 60; a += 6) angles.push_back(a);  // forward fan
  for (double a : {90.0, 135.0, 180.0, -135.0, -90.0}) angles.push_back(a);  // sides and rear
  return angles;
}

Mat4 QuadParams::mixer() const {
  const double x[4] = {arm, -arm, -arm, arm};
  const double y[4] = {-arm, -arm, arm, arm};
  const double spin[4] = {1.0, -1.0, 1.0, -1.0};
  Mat4 m{};
  for (int i = 0; i < 4; ++i) {
    m[i] = 1.0;                       // every rotor pushes along body z
    m[4 + i] = y[i];                  // a rotor on the left rolls the body about +x
    m[8 + i] = -x[i];                 // a rotor at the front pitches the nose up
    m[12 + i] = spin[i] * yaw_coeff;  // reaction torque about body z
  }
  return m;
}

namespace {

Vec4 mix_clipped(const Mat4& mixer_inv, const Vec4& wrench, double max_thrust) {
  Vec4 f{};
  for (int i = 0; i < 4; ++i) {
    double v = 0.0;
    for (int j = 0; j < 4; ++j) v += mixer_inv[4 * i + j] * wrench[j];
    f[i] = std::clamp(v, 0.0, max_thrust);
  }
  return f;
}

}  // namespace

CascadedController::CascadedController(const QuadParams& params, const Gains& gains)
    : params_(params), gains_(gains), mixer_inv_(inverse(params.mixer())) {
  const double w = gains.att_bandwidth;
  // Second-order response per axis: stiffness J*w^2, damping 2*zeta*w*J.
  k_rot_ = (w * w) * params.inertia;
  k_rate_ = (2.0 * gains.att_damping * w) * params.inertia;
}

Vec4 CascadedController::wrench(const Vec3& pos, const Vec3& vel, const Mat3& rot, const Vec3& omega,
                                const Vec3& target_pos, double target_yaw) const {
  // 1. Position loop with gravity feedforward. The target velocity is zero.
  Vec3 acc = hadamard(gains_.kp_pos, target_pos - pos) - hadamard(gains_.kd_pos, vel);
  acc[2] += kGravity;
  acc[2] = std::max(acc[2], 0.2 * kGravity);  // never ask to thrust downward
  const double max_xy = acc[2] * std::tan(gains_.max_tilt);
  const double xy = std::hypot(acc[0], acc[1]);
  if (xy > max_xy) {
    acc[0] *= max_xy / xy;
    acc[1] *= max_xy / xy;
  }

  // 2. Desired orientation: body z along the desired acceleration, nose at target_yaw.
  const Vec3 b3 = (1.0 / norm(acc)) * acc;
  const Vec3 heading = {std::cos(target_yaw), std::sin(target_yaw), 0.0};
  Vec3 b2 = cross(b3, heading);
  b2 = (1.0 / norm(b2)) * b2;
  const Vec3 b1 = cross(b2, b3);
  const Mat3 rot_des = {b1[0], b2[0], b3[0], b1[1], b2[1], b3[1], b1[2], b2[2], b3[2]};

  // Only the part of the desired force along the current up axis can be delivered.
  const double thrust = params_.mass * dot(acc, column(rot, 2));

  // 3. Attitude loop (geometric controller on rotation matrices).
  const Mat3 a = mul(transpose(rot_des), rot);
  const Mat3 b = mul(transpose(rot), rot_des);
  const Vec3 err_rot = {0.5 * (a[7] - b[7]), 0.5 * (a[2] - b[2]), 0.5 * (a[3] - b[3])};
  const Vec3 torque = cross(omega, hadamard(params_.inertia, omega)) - hadamard(k_rot_, err_rot) -
                      hadamard(k_rate_, omega);
  return {thrust, torque[0], torque[1], torque[2]};
}

Vec4 CascadedController::mix(const Vec4& w) const { return mix_clipped(mixer_inv_, w, params_.max_thrust); }

RateController::RateController(const QuadParams& params, double rate_gain)
    : params_(params), k_(rate_gain * params.inertia), mixer_inv_(inverse(params.mixer())) {}

Vec4 RateController::operator()(double thrust, const Vec3& rate_cmd, const Vec3& omega) const {
  const Vec3 torque = hadamard(k_, rate_cmd - omega) + cross(omega, hadamard(params_.inertia, omega));
  return mix_clipped(mixer_inv_, {thrust, torque[0], torque[1], torque[2]}, params_.max_thrust);
}

}  // namespace ff
