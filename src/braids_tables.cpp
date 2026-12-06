// A translation unit of its own for Braids' braids/resources.cc (MIT, see VENDORED.md):
// analog_oscillator.cc and digital_oscillator.cc both define kHighestNote and friends, so
// the Braids sources cannot share one .cpp file. The SDK build compiles every .cpp in src/.
#define TEST 1
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wunused-variable"
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wsign-compare"
#endif
#include "braids/resources.cc"
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic pop
#endif
