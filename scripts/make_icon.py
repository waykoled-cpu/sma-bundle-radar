from PIL import Image, ImageDraw, ImageFont

def build_icon(size, out_path):
    img = Image.new("RGBA", (size, size), (11, 15, 20, 255))
    draw = ImageDraw.Draw(img)

    cx, cy = size // 2, size // 2

    # Radar / Scanner rings
    for r, col in [
        (int(size * 0.44), (35, 48, 66, 255)),
        (int(size * 0.34), (22, 199, 132, 95)),
        (int(size * 0.24), (22, 199, 132, 55)),
    ]:
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=max(2, size // 64))

    # Scanner sweep line
    draw.line(
        (cx, cy, int(cx + size * 0.36), int(cy - size * 0.24)),
        fill=(22, 199, 132, 220),
        width=max(3, size // 56),
    )

    # Bold 'S' letter
    font_size = int(size * 0.50)
    font = None
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ]:
        try:
            font = ImageFont.truetype(path, font_size)
            break
        except Exception:
            pass
    if font is None:
        font = ImageFont.load_default()

    text = "S"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = cx - tw // 2 - bbox[0]
    ty = cy - th // 2 - bbox[1]

    # Subtle glow + crisp S
    draw.text((tx + 2, ty + 3), text, fill=(0, 0, 0, 180), font=font)
    draw.text((tx, ty), text, fill=(230, 237, 243, 255), font=font)

    # Scanner dot
    dot_r = max(4, size // 32)
    draw.ellipse(
        (int(cx + size * 0.28) - dot_r, int(cy - size * 0.28) - dot_r,
         int(cx + size * 0.28) + dot_r, int(cy - size * 0.28) + dot_r),
        fill=(22, 199, 132, 255),
    )

    img.save(out_path)

if __name__ == "__main__":
    build_icon(192, "icon-192.png")
    build_icon(512, "icon-512.png")
    build_icon(180, "apple-touch-icon.png")
    print("Icons generated.")
