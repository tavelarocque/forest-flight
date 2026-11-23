// Inference for the trained flight policy: a small fully connected network with tanh
// hidden layers. Weights are loaded once. Each act() call allocates nothing.
#pragma once

#include <span>
#include <string>
#include <vector>

namespace ff {

class Policy {
 public:
  // Reads the file written by scripts/export_policy.py. Throws std::runtime_error if the
  // file is missing or malformed.
  explicit Policy(const std::string& path);

  int observation_size() const { return layers_.front().cols; }
  int action_size() const { return layers_.back().rows; }
  // Deterministic action, clipped to [-1, 1] like the Python side.
  void act(std::span<const float> observation, std::span<float> action);

 private:
  struct Layer {
    int rows = 0, cols = 0;
    std::vector<float> weight;  // row-major, rows x cols
    std::vector<float> bias;
  };
  std::vector<Layer> layers_;
  std::vector<float> scratch_a_, scratch_b_;
};

}  // namespace ff
