// Small fixed-size vector and matrix helpers. No heap, no dependencies.
#pragma once

#include <array>
#include <cmath>

namespace ff {

using Vec3 = std::array<double, 3>;
using Vec4 = std::array<double, 4>;
// Row-major 3x3 rotation matrix, body frame to world frame: world = R * body.
using Mat3 = std::array<double, 9>;
using Mat4 = std::array<double, 16>;

inline constexpr double kPi = 3.14159265358979323846;
inline constexpr double kGravity = 9.81;

inline Vec3 operator+(const Vec3& a, const Vec3& b) { return {a[0] + b[0], a[1] + b[1], a[2] + b[2]}; }
inline Vec3 operator-(const Vec3& a, const Vec3& b) { return {a[0] - b[0], a[1] - b[1], a[2] - b[2]}; }
inline Vec3 operator*(double s, const Vec3& a) { return {s * a[0], s * a[1], s * a[2]}; }
inline double dot(const Vec3& a, const Vec3& b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
inline double norm(const Vec3& a) { return std::sqrt(dot(a, a)); }
inline Vec3 cross(const Vec3& a, const Vec3& b) {
  return {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]};
}
inline Vec3 hadamard(const Vec3& a, const Vec3& b) { return {a[0] * b[0], a[1] * b[1], a[2] * b[2]}; }

inline Vec3 column(const Mat3& m, int c) { return {m[c], m[3 + c], m[6 + c]}; }
inline Vec3 mul(const Mat3& m, const Vec3& v) {
  return {m[0] * v[0] + m[1] * v[1] + m[2] * v[2], m[3] * v[0] + m[4] * v[1] + m[5] * v[2],
          m[6] * v[0] + m[7] * v[1] + m[8] * v[2]};
}
inline Mat3 transpose(const Mat3& m) { return {m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]}; }
inline Mat3 mul(const Mat3& a, const Mat3& b) {
  Mat3 out{};
  for (int i = 0; i < 3; ++i)
    for (int j = 0; j < 3; ++j)
      out[3 * i + j] = a[3 * i] * b[j] + a[3 * i + 1] * b[3 + j] + a[3 * i + 2] * b[6 + j];
  return out;
}

// Wrap an angle to [-pi, pi). std::fmod keeps the sign of its first argument, so the
// negative case needs lifting to match the mathematical modulo.
inline double wrap_angle(double a) {
  double m = std::fmod(a + kPi, 2.0 * kPi);
  if (m < 0.0) m += 2.0 * kPi;
  return m - kPi;
}

// Inverse of a 4x4 matrix by Gauss-Jordan elimination with partial pivoting.
Mat4 inverse(const Mat4& m);

}  // namespace ff
