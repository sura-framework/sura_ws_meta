#pragma once
#include <atomic>
#include <cstdint>
// Bytes that the driver has written to each arm and that the arm has read from the wire.
struct Wire {std::atomic<int64_t> written, consumed;};
constexpr const char * kWireName = "/sysbench_wire";
