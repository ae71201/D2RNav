// Versioned result in the unoccupied tail of bin 0. All positions are in
// subtiles. The eight-bit mask, rather than a coordinate, determines validity.
static const uint WF_CAPACITY = 8;
static const uint WF_LIMIT = 216;
static const uint WF_SEED = 217;
static const uint WF_FLAGS = 225;
static const uint WF_POSITION = 227;
static const uint WF_FILTERED = 228;
static const uint WF_FRACTION = 229;
static const uint WF_STATUS = 236;
static const uint WF_AREA = 239;
static const uint WF_ORIGIN = 240;
static const uint WF_SPAN = 241;
static const uint WF_POINTS = 244;
static const uint WF_IDS = 252;
static const uint WF_VERSION = 0x57460100u;
static const uint WF_EMPTY = 0;
static const uint WF_SEEDED = 1;
static const uint WF_LOCATED = 2;
static const uint WF_GUIDING = 3;
