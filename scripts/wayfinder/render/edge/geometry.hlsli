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
