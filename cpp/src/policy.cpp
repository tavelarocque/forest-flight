#include "forest_flight/policy.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <stdexcept>

namespace ff {

namespace {
const char kMagic[8] = {'F', 'F', 'P', 'O', 'L', '1', 0, 0};

template <typename T>
T read(std::ifstream& in) {
  T value{};
  in.read(reinterpret_cast<char*>(&value), sizeof(T));
  if (!in) throw std::runtime_error("policy file ended early");
  return value;
}
}  // namespace

Policy::Policy(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error("cannot open policy file: " + path);
  char magic[8];
  in.read(magic, 8);
  if (!in || std::memcmp(magic, kMagic, 8) != 0) throw std::runtime_error("not a forest-flight policy file");
  const auto n_layers = read<std::int32_t>(in);
  if (n_layers < 1 || n_layers > 16) throw std::runtime_error("implausible layer count");
  int widest = 0;
  for (int i = 0; i < n_layers; ++i) {
    Layer layer;
    layer.rows = read<std::int32_t>(in);
    layer.cols = read<std::int32_t>(in);
    if (layer.rows < 1 || layer.cols < 1 || layer.rows > 4096 || layer.cols > 4096)
      throw std::runtime_error("implausible layer shape");
    if (!layers_.empty() && layers_.back().rows != layer.cols)
      throw std::runtime_error("layer shapes do not chain");
    layer.weight.resize(static_cast<std::size_t>(layer.rows) * layer.cols);
    layer.bias.resize(layer.rows);
    in.read(reinterpret_cast<char*>(layer.weight.data()), layer.weight.size() * sizeof(float));
    in.read(reinterpret_cast<char*>(layer.bias.data()), layer.bias.size() * sizeof(float));
    if (!in) throw std::runtime_error("policy file ended early");
    widest = std::max({widest, layer.rows, layer.cols});
    layers_.push_back(std::move(layer));
  }
  scratch_a_.resize(widest);
  scratch_b_.resize(widest);
}

void Policy::act(std::span<const float> observation, std::span<float> action) {
  std::copy_n(observation.begin(), observation_size(), scratch_a_.begin());
  float* in = scratch_a_.data();
  float* out = scratch_b_.data();
  for (std::size_t l = 0; l < layers_.size(); ++l) {
    const Layer& layer = layers_[l];
    const bool hidden = l + 1 < layers_.size();
    for (int r = 0; r < layer.rows; ++r) {
      const float* w = &layer.weight[static_cast<std::size_t>(r) * layer.cols];
      float sum = layer.bias[r];
      for (int c = 0; c < layer.cols; ++c) sum += w[c] * in[c];
      out[r] = hidden ? std::tanh(sum) : sum;
    }
    std::swap(in, out);
  }
  for (int i = 0; i < action_size(); ++i) action[i] = std::clamp(in[i], -1.0f, 1.0f);
}

}  // namespace ff
