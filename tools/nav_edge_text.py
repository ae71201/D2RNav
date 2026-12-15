"""Fit multilingual captions into the existing Edge layout and cache."""
from tools.display import adaptive


def line_breaks(names, style):
    """Return the ink end of row one and start of row two in atlas pixels.

    The original 105.6 by 36 plate leaves 94 pixels between side margins.
    Prefer word breaks in Latin text, and never split a glyph. The shader
    samples the same run twice without storing a second copy of any bitmap.
    """
    _, _, glyphs, layouts = adaptive._measure(names, style, "edge")
    for text, (width, letters) in zip(names, layouts):
        if width <= 94 or len(letters) < 2:
            yield 0, 0
            continue
        visible = [i for i, c in enumerate(text) if glyphs[c].ink]
        # English words can include an apostrophe. Keep each word together
        # whenever the label has an inter-word space to wrap at.
        words = any(c.isascii() and c.isalpha() for c in text) and any(c.isspace() for c in text)
        candidates = []
        for i in range(1, len(letters)):
            x, _, char = letters[i-1]
            end = x + glyphs[char].width
            start = letters[i][0]
            gap = visible[i]-visible[i-1] > 1
            if words and not gap:
                continue
            cost = max(end, width-start) + (0 if gap else 3)
            candidates.append((cost, abs(end+start-width), end, start))
        _, _, end, start = min(candidates)
        if not 0 < end <= start < width < 1024:
            raise ValueError("Edge label exceeds wrap table range")
        yield end, start


def wrap_table(names, style):
    return adaptive._array("edgeBreaks", [a | b << 10 for a, b in line_breaks(names, style)])
