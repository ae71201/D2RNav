static const uint TOP=0, BOTTOM=1, LEFT=2, RIGHT=3, FIELD=4;
// The panel places its text centre at +14 in a [-58,58] panel. Removing the
// arrow leaves [-30,58], with the same four-unit corner cuts on both ends.
static const float magnify = 1.2;
static const float extraWidth = 0.;
static const float2 labelBounds = float2(44,15) * magnify + float2(extraWidth,0);
// Include rotated arrow tails and the outside half-pixel of coverage.
static const float reach = 19. * magnify;
static const float2 captionOffset = labelBounds + 20. * magnify;
static const float2 strip = captionOffset + labelBounds + 1.;
static const float2 spacing = float2(2. * labelBounds.x, 2. * reach) + 4.;
static const float corner = strip.y + reach + 2.;
static const float groundOffset = 29. * magnify;
static const float groundRange = groundOffset + labelBounds.y + 1.;
static const float bevelMargin = labelBounds.y + 1.;

// Only the perimeter moves. Classify targets against the original HUD-safe
// viewport, then pull distant bearings toward its screen centre. Keep the
// label size, spacing and corner clearance in the original drawing units.
static const float arrowRadius = .8;
static const float rightStrip = strip.x + labelBounds.y + 1.;
struct ArrowFrame {
    float2 lo, hi;
    float bevel;
};

ArrowFrame arrowFrame(float2 pivot, float inset, float right, float bottom, float bevel) {
    ArrowFrame a;
    a.lo = lerp(pivot, inset.xx, arrowRadius);
    a.hi = lerp(pivot, float2(right, bottom), arrowRadius);
    // The chamfer lies on x - y = bevel.
    a.bevel = lerp(pivot.x - pivot.y, bevel, arrowRadius);
    return a;
}

uint arrowSide(ArrowFrame a, float2 px) {
    if (any(px < a.lo - reach) || any(px > a.hi + reach)) return FIELD;
    if (px.y <= a.lo.y + strip.y) return TOP;
    if (px.y >= a.hi.y - strip.y) return BOTTOM;
    if (px.x <= a.lo.x + strip.x) return LEFT;
    if (px.x >= min(a.hi.x, a.bevel + px.y) - rightStrip) return RIGHT;
    return FIELD;
}

float2 arrowRange(ArrowFrame a, uint side) {
    float pad = labelBounds.x + 2. - reach;
    if (side < 2) return float2(a.lo.x + pad, side == TOP ? a.bevel + a.lo.y : a.hi.x - pad);
    return float2(a.lo.y + corner, a.hi.y - corner);
}

// Interval of arrow centres whose marker or caption could cover this fixed
// ground rectangle. Only the right lane changes X along its length.
float2 groundBlock(ArrowFrame a, uint side, float2 lo, float2 hi) {
    if (side < 2) {
        float top = side == TOP ? a.lo.y - reach : a.hi.y - strip.y;
        float bottom = side == TOP ? a.lo.y + strip.y : a.hi.y + reach;
        if (hi.y <= top || lo.y >= bottom) return 0;
        return float2(lo.x, hi.x) + float2(-1, 1) * (labelBounds.x + 4.);
    }
    float2 span = float2(lo.y, hi.y) + float2(-1, 1) * (reach + 4.);
    if (side == LEFT) {
        if (hi.x <= a.lo.x - reach || lo.x >= a.lo.x + strip.x) return 0;
    } else {
        if (lo.x >= a.hi.x + reach) return 0;
        span.x = max(span.x, lo.x - reach - a.bevel);
        if (hi.x + strip.x < a.hi.x) span.y = min(span.y, hi.x + strip.x - a.bevel);
    }
    return span;
}

// Keep sorted arrows separated. If the tail of the lane is blocked, reserve
// enough room on the near side of the obstruction for the rest of the queue.
float avoidGround(float along, float2 block, float low, float high, float gap, uint remaining) {
    if (block.x >= block.y || along >= block.y || gap <= 0.) return along;
    float limit = high - remaining * gap;
    if (block.y > limit) {
        float room = max(0., floor((high - block.y) / gap) + 1.);
        block.x -= max(0., float(remaining) - room) * gap;
    }
    if (along <= block.x) return along;
    if (block.x >= low && (block.y > limit || along - block.x <= block.y - along)) return block.x;
    return block.y <= limit ? block.y : along;
}

void placeArrow(ArrowFrame a, uint side, float along, out float2 mark, out float2 lab) {
    if (side < 2) {
        mark = float2(along, side == TOP ? a.lo.y : a.hi.y);
        lab = mark + float2(0, side == TOP ? captionOffset.y : -captionOffset.y);
    } else {
        mark = float2(side == LEFT ? a.lo.x : min(a.hi.x, a.bevel + along), along);
        lab = mark + float2(side == LEFT ? captionOffset.x : -captionOffset.x, 0);
    }
}
