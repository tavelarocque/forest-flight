#include "forest_flight/c_api.h"

#include <algorithm>
#include <array>
#include <exception>

#include "forest_flight/estimator.hpp"
#include "forest_flight/gap_pilot.hpp"
#include "forest_flight/policy.hpp"

struct ff_gap_pilot {
  ff::GapPilot pilot;
  int n_beams;
};
struct ff_policy {
  ff::Policy policy;
};
struct ff_wind_estimator {
  ff::WindEstimator est;
};
struct ff_accel_wind_estimator {
  ff::AccelWindEstimator est;
};
struct ff_tilt_wind_estimator {
  ff::TiltWindEstimator est;
};
struct ff_wind_monitor {
  ff::WindConsistencyMonitor mon;
};
struct ff_range_memory {
  ff::RangeMemoryFilter mem;
};
struct ff_unified_obs {
  ff::UnifiedObsBuilder builder;
};

namespace {
ff::Vec3 vec3(const double* p) { return {p[0], p[1], p[2]}; }
ff::Mat3 mat3(const double* p) {
  ff::Mat3 m{};
  std::copy_n(p, 9, m.begin());
  return m;
}
void write_vec3(const ff::Vec3& v, double* out) { std::copy(v.begin(), v.end(), out); }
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
  const std::size_t n_obs = static_cast<std::size_t>(policy->policy.observation_size());
  const std::size_t n_act = static_cast<std::size_t>(policy->policy.action_size());
  policy->policy.act({observation, n_obs}, {action_out, n_act});
}

ff_wind_estimator* ff_wind_estimator_create(double motor_lag, double smoothing, double control_step, int n_ranges) {
  return new ff_wind_estimator{ff::WindEstimator(ff::QuadParams{}, motor_lag, smoothing, control_step, n_ranges)};
}
void ff_wind_estimator_destroy(ff_wind_estimator* est) { delete est; }
void ff_wind_estimator_reset(ff_wind_estimator* est) { est->est.reset(); }
void ff_wind_estimator_update_obs(ff_wind_estimator* est, const float* obs, int n_obs, double* est_out) {
  write_vec3(est->est.update_obs({obs, static_cast<std::size_t>(n_obs)}), est_out);
}

ff_accel_wind_estimator* ff_accel_wind_estimator_create(double motor_lag, double smoothing, double control_step,
                                                        int n_ranges) {
  return new ff_accel_wind_estimator{
      ff::AccelWindEstimator(ff::QuadParams{}, motor_lag, smoothing, control_step, n_ranges)};
}
void ff_accel_wind_estimator_destroy(ff_accel_wind_estimator* est) { delete est; }
void ff_accel_wind_estimator_reset(ff_accel_wind_estimator* est) { est->est.reset(); }
void ff_accel_wind_estimator_update_obs(ff_accel_wind_estimator* est, const float* obs, int n_obs,
                                        const double* specific_force, double* est_out) {
  write_vec3(est->est.update_obs({obs, static_cast<std::size_t>(n_obs)}, vec3(specific_force)), est_out);
}

ff_tilt_wind_estimator* ff_tilt_wind_estimator_create(double motor_lag, double smoothing, double control_step,
                                                      int n_ranges) {
  return new ff_tilt_wind_estimator{
      ff::TiltWindEstimator(ff::QuadParams{}, motor_lag, smoothing, control_step, n_ranges)};
}
void ff_tilt_wind_estimator_destroy(ff_tilt_wind_estimator* est) { delete est; }
void ff_tilt_wind_estimator_reset(ff_tilt_wind_estimator* est) { est->est.reset(); }
void ff_tilt_wind_estimator_update_obs(ff_tilt_wind_estimator* est, const float* obs, int n_obs, double* est_out) {
  write_vec3(est->est.update_obs({obs, static_cast<std::size_t>(n_obs)}), est_out);
}

ff_wind_monitor* ff_wind_monitor_create(double threshold, int trip_steps, int warmup_steps, int latch,
                                        int fallback, double isolate_margin, double isolate_max_err,
                                        int isolate_steps, int isolate_warmup,
                                        double isolate_unlatch_err, int isolate_unlatch_steps) {
  ff::MonitorConfig cfg;
  cfg.threshold = threshold;
  cfg.trip_steps = trip_steps;
  cfg.warmup_steps = warmup_steps;
  cfg.latch = (latch != 0);
  cfg.fallback = static_cast<ff::MonitorFallback>(fallback);
  cfg.isolate_margin = isolate_margin;
  cfg.isolate_max_err = isolate_max_err;
  cfg.isolate_steps = isolate_steps;
  cfg.isolate_warmup = isolate_warmup;
  cfg.isolate_unlatch_err = isolate_unlatch_err;
  cfg.isolate_unlatch_steps = isolate_unlatch_steps;
  return new ff_wind_monitor{ff::WindConsistencyMonitor(cfg)};
}
void ff_wind_monitor_destroy(ff_wind_monitor* mon) { delete mon; }
void ff_wind_monitor_reset(ff_wind_monitor* mon) { mon->mon.reset(); }
void ff_wind_monitor_check(ff_wind_monitor* mon, const double* primary, const double* reference,
                           const double* arbiter, double* out) {
  const ff::Vec3 p = vec3(primary);
  const ff::Vec3 r = vec3(reference);
  if (arbiter != nullptr) {
    const ff::Vec3 a = vec3(arbiter);
    write_vec3(mon->mon.check(p, r, &a), out);
  } else {
    write_vec3(mon->mon.check(p, r, nullptr), out);
  }
}
int ff_wind_monitor_tripped(const ff_wind_monitor* mon) { return mon->mon.tripped() ? 1 : 0; }
int ff_wind_monitor_trip_step(const ff_wind_monitor* mon) { return mon->mon.trip_step(); }
int ff_wind_monitor_isolated(const ff_wind_monitor* mon) { return static_cast<int>(mon->mon.isolated()); }
int ff_wind_monitor_isolate_step(const ff_wind_monitor* mon) { return mon->mon.isolate_step(); }
int ff_wind_monitor_ever_isolated(const ff_wind_monitor* mon) { return static_cast<int>(mon->mon.ever_isolated()); }
int ff_wind_monitor_unlatch_count(const ff_wind_monitor* mon) { return mon->mon.unlatch_count(); }

ff_range_memory* ff_range_memory_create(double ttl, double half_width_deg, double min_store_range,
                                        double max_store_range, double min_project_range,
                                        double z_band, double control_step, int only_fill_clear) {
  ff::RangeMemoryConfig cfg;
  cfg.ttl = ttl;
  cfg.half_width_deg = half_width_deg;
  cfg.min_store_range = min_store_range;
  cfg.max_store_range = max_store_range;
  cfg.min_project_range = min_project_range;
  cfg.z_band = z_band;
  cfg.control_step = control_step;
  cfg.only_fill_clear = (only_fill_clear != 0);
  return new ff_range_memory{ff::RangeMemoryFilter(ff::QuadParams{}, cfg)};
}
void ff_range_memory_destroy(ff_range_memory* mem) { delete mem; }
void ff_range_memory_reset(ff_range_memory* mem) { mem->mem.reset(); }
void ff_range_memory_update(ff_range_memory* mem, const double* rot, const double* vel_body,
                            const double* ranges_in, int n_ranges, double* ranges_out) {
  const auto n = static_cast<std::size_t>(n_ranges);
  mem->mem.update(mat3(rot), vec3(vel_body), {ranges_in, n}, {ranges_out, n});
}

ff_unified_obs* ff_unified_obs_create(void) { return new ff_unified_obs{ff::UnifiedObsBuilder()}; }
void ff_unified_obs_destroy(ff_unified_obs* builder) { delete builder; }
void ff_unified_obs_reset(ff_unified_obs* builder) { builder->builder.reset(); }
void ff_unified_obs_record_action(ff_unified_obs* builder, const double* action4) {
  builder->builder.record_action({action4[0], action4[1], action4[2], action4[3]});
}
void ff_unified_obs_build(ff_unified_obs* builder, const double* vel_body, const double* rot,
                          const double* omega, const double* pos, const double* goal,
                          const double* ranges_norm, int n_ranges, const double* wind_shown,
                          float* obs_out) {
  builder->builder.build(vec3(vel_body), mat3(rot), vec3(omega), vec3(pos), vec3(goal),
                         {ranges_norm, static_cast<std::size_t>(n_ranges)}, vec3(wind_shown),
                         {obs_out, static_cast<std::size_t>(ff::kUnifiedObsSize)});
}

}  // extern "C"
