#include "forest_flight/c_api.h"

#include <algorithm>
#include <exception>

#include "forest_flight/gap_pilot.hpp"
#include "forest_flight/policy.hpp"

struct ff_gap_pilot {
  ff::GapPilot pilot;
  int n_beams;
};
struct ff_policy {
  ff::Policy policy;
};

namespace {
ff::Vec3 vec3(const double* p) { return {p[0], p[1], p[2]}; }
ff::Mat3 mat3(const double* p) {
  ff::Mat3 m{};
  std::copy_n(p, 9, m.begin());
  return m;
}
}  // namespace

extern "C" {

ff_gap_pilot* ff_gap_pilot_create(double cruise, double clearance, double horizon, int plan_every) {
  ff::QuadParams params;
  ff::GapPilotConfig config{cruise, clearance, horizon, plan_every};
  return new ff_gap_pilot{ff::GapPilot(params, config), static_cast<int>(params.beam_angles_deg.size())};
}
void ff_gap_pilot_destroy(ff_gap_pilot* pilot) { delete pilot; }
void ff_gap_pilot_reset(ff_gap_pilot* pilot) { pilot->pilot.reset(); }
int ff_gap_pilot_plan_due(const ff_gap_pilot* pilot) { return pilot->pilot.plan_due() ? 1 : 0; }
int ff_gap_pilot_num_beams(const ff_gap_pilot* pilot) { return pilot->n_beams; }

void ff_gap_pilot_plan(ff_gap_pilot* pilot, const double* pos, const double* rot, const double* ranges,
                       int n_ranges, const double* goal) {
  pilot->pilot.plan(vec3(pos), mat3(rot), {ranges, static_cast<std::size_t>(n_ranges)}, vec3(goal));
}

double ff_gap_pilot_heading(const ff_gap_pilot* pilot) { return pilot->pilot.heading(); }
double ff_gap_pilot_speed(const ff_gap_pilot* pilot) { return pilot->pilot.speed(); }

void ff_gap_pilot_control(ff_gap_pilot* pilot, const double* pos, const double* vel, const double* rot,
                          const double* omega, const double* goal, double* thrusts_out) {
  const ff::Vec4 f = pilot->pilot.control(vec3(pos), vec3(vel), mat3(rot), vec3(omega), vec3(goal));
  std::copy(f.begin(), f.end(), thrusts_out);
}

void ff_cascaded_control(const double* pos, const double* vel, const double* rot, const double* omega,
                         const double* target_pos, double target_yaw, double* thrusts_out) {
  static const ff::CascadedController controller;
  const ff::Vec4 f = controller(vec3(pos), vec3(vel), mat3(rot), vec3(omega), vec3(target_pos), target_yaw);
  std::copy(f.begin(), f.end(), thrusts_out);
}

void ff_rate_control(double thrust, const double* rate_cmd, const double* omega, double* thrusts_out) {
  static const ff::RateController controller;
  const ff::Vec4 f = controller(thrust, vec3(rate_cmd), vec3(omega));
  std::copy(f.begin(), f.end(), thrusts_out);
}

ff_policy* ff_policy_load(const char* path) {
  try {
    return new ff_policy{ff::Policy(path)};
  } catch (const std::exception&) {
    return nullptr;  // exceptions must not cross the C boundary
  }
}
void ff_policy_destroy(ff_policy* policy) { delete policy; }
int ff_policy_observation_size(const ff_policy* policy) { return policy->policy.observation_size(); }
void ff_policy_act(ff_policy* policy, const float* observation, float* action_out) {
  const std::size_t n_obs = policy->policy.observation_size();
  const std::size_t n_act = policy->policy.action_size();
  policy->policy.act({observation, n_obs}, {action_out, n_act});
}

}  // extern "C"
