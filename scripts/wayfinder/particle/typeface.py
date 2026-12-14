"""Native-pixel YaHei glyphs for the T5 scene pass, before UI upscaling."""
from PIL import Image, ImageDraw, ImageFont


def atlas(*, native23=False, names=None):
    if names is None:
        from catalog import read_names, T3, uint_table

        names = read_names((T3 / "atlas.hlsli").read_text(encoding="ascii"))
    else:
        from ..catalog import uint_table
    characters = sorted(set("".join(names)))
    if len(characters) > 256:
        raise ValueError("Particle glyph indices must fit in one byte")
    index = {c: i for i, c in enumerate(characters)}
    words = [int.from_bytes(bytes(index[c] for c in name), "little") for name in names]
    fonts = []
    sizes = (("yahei23", 23, 24, 26, 3),) if native23 else (
        ("regular", 19, 20, 22, 3),
        ("compact", 13, 13, 16, 2),
    )
    for name, size, width, height, bits in sizes:
        font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", size)
        rows = []
        for char in characters:
            image = Image.new("L", (width, height))
            left, top, right, bottom = font.getbbox(char)
            if right - left > width or bottom - top > height:
                raise ValueError(f"Glyph exceeds its {name} cell: {char}")
            ImageDraw.Draw(image).text(((width-left-right)//2, (height-top-bottom)//2),
                                       char, fill=255, font=font)
            if native23:
                # Ten 3-bit samples per uint. Pack across scanlines so each
                # glyph fits in 16 uint4s in the SM5 immediate buffer.
                samples = [round(7 * v / 255) for v in image.tobytes()]
                samples.extend([0] * (640 - len(samples)))
                rows.extend(sum(v << (i * 3) for i, v in enumerate(samples[j:j+10]))
                            for j in range(0, 640, 10))
                continue
            for y in range(height):
                pixels = [round(((1 << bits)-1) * image.getpixel((x, y)) / 255)
                          for x in range(width)]
                if bits == 3:
                    rows.extend(sum(v << (i*3) for i, v in enumerate(pixels[start:start+10]))
                                for start in (0, 10))
                else:
                    rows.append(sum(v << (i*2) for i, v in enumerate(pixels)))
        if len(rows) % 4:
            raise ValueError("Incomplete glyph block")
        vectors = ["uint4(" + ",".join(f"{v}u" for v in rows[i:i+4]) + ")"
                   for i in range(0, len(rows), 4)]
        fonts.append(f"static const uint4 {name}[{len(vectors)}]={{\n" +
                     ",\n".join(vectors) + "};\n")
    return uint_table("wordsById", words) + uint_table("widths", list(map(len, names))) + "".join(fonts)
