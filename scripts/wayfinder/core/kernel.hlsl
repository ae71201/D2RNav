// The linker runs the original 8 x 4 lighting pass in the z=0 plane.
#define WORKERS 128
#include "bindings.hlsli"
static const uint SEED_KEY=0x57465331u;
#include "seed/tables.hlsli"
#include "seed/invert.hlsli"
#include "map/common.hlsli"
#include "map/targets.hlsli"
#include "map/first.hlsli"
#include "map/field.hlsli"
#include "map/world.hlsli"
#include "frame.hlsli"
#include "map/choose.hlsli"
#include "seed/scan.hlsli"
#ifdef NAV_EDGE_CACHE
#define MU_LINKED 1
#define NAV_STYLE 2
#define NAV_EDGE 2
#define camera cam
#define pairOf unpack
#include "layout.hlsli"
#undef pairOf
#undef camera
#endif
#include "locate.hlsli"
#include "seed/dispatch.hlsli"

