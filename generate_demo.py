"""Generate a generic geometric demo, independent of production artwork."""
from pathlib import Path
from PIL import Image, ImageDraw

def main():
    path = Path(__file__).resolve().parent / "assets" / "demo.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1280, 720), "#b9ddeb")
    draw = ImageDraw.Draw(image)
    draw.ellipse((940, 60, 1080, 200), fill="#f9dc8a")
    draw.ellipse((-300, 360, 1000, 1100), fill="#91b68e")
    draw.ellipse((500, 420, 1600, 1100), fill="#6f9e85")
    draw.rectangle((570, 300, 710, 500), fill="#f0e6d4")
    draw.polygon([(540, 300), (640, 210), (740, 300)], fill="#8d796e")
    image.save(path)
    sprite = Image.new("RGBA", (160, 200), (0, 0, 0, 0))
    pen = ImageDraw.Draw(sprite)
    pen.ellipse((25, 5, 135, 115), fill="#e4ad76")
    pen.rounded_rectangle((40, 105, 120, 185), radius=20, fill="#527f9c")
    pen.ellipse((52, 48, 62, 58), fill="#333333")
    pen.ellipse((98, 48, 108, 58), fill="#333333")
    sprite.save(path.parent / "sprite.png")
    pen.rectangle((50, 46, 64, 60), fill="#e4ad76")
    pen.rectangle((96, 46, 110, 60), fill="#e4ad76")
    pen.line((52, 53, 62, 53), fill="#333333", width=2)
    pen.line((98, 53, 108, 53), fill="#333333", width=2)
    sprite.save(path.parent / "sprite_blink.png")
    print(path)

if __name__ == "__main__":
    main()
