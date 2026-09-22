"""Compose captured browser frames into a reproducible demonstration animation."""
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
frames = sorted((root / "artifacts/demo").glob("[0-9][0-9]-*.png"))
if not frames:
    raise SystemExit("Capture actual browser frames before composing the demonstration")
images = [Image.open(path).convert("RGB") for path in frames]
target = root / "docs/demo.gif"
target.parent.mkdir(exist_ok=True)
images[0].save(target, save_all=True, append_images=images[1:], duration=10000 // len(images), loop=0)
for image in images:
    image.close()
print(target)
