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
    print(path)

if __name__ == "__main__":
    main()
