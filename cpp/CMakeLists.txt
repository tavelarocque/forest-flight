cmake_minimum_required(VERSION 3.16)
project(forest_flight LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_library(forest_flight SHARED
  src/controller.cpp
  src/gap_pilot.cpp
  src/policy.cpp
  src/estimator.cpp
  src/c_api.cpp
)
target_include_directories(forest_flight PUBLIC include)
target_compile_options(forest_flight PRIVATE -Wall -Wextra -Wpedantic -Wconversion -Wshadow)

add_executable(ff_bench bench/bench.cpp)
target_link_libraries(ff_bench PRIVATE forest_flight)
target_compile_options(ff_bench PRIVATE -Wall -Wextra -Wpedantic)
