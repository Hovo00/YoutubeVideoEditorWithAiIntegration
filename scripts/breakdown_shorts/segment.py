"""Fighter masks for the breakdown engine's "iso" drawing (isolate one fighter: colour outline, rest dimmed/grey).

Runs in the local AI venv (torch + torchvision, CUDA):
  ~/mma-imagegen/venv/bin/python segment.py FRAMES_DIR OUT_DIR X Y [X2 Y2 ...]
FRAMES_DIR has f00000.jpg, f00001.jpg ... (the shot's output frames, 1080x1920).
For each (X, Y) point a track is written to OUT_DIR/p<i>/f00000.png ...: on the first frame the person mask
containing the point (or nearest to it), then frame to frame the person mask with the best overlap.
Model: torchvision Mask R-CNN v2 (BSD), weights download once (~180 MB) into ~/.cache/torch.
"""
import sys
from pathlib import Path

import numpy as np
import torch
import torchvision
from PIL import Image

SCALE = 0.5  # run the detector at half size (540x960), masks are upscaled back


def load_model():
    w = torchvision.models.detection.MaskRCNN_ResNet50_FPN_V2_Weights.DEFAULT
    m = torchvision.models.detection.maskrcnn_resnet50_fpn_v2(weights=w, box_detections_per_img=12)
    return m.eval().cuda() if torch.cuda.is_available() else m.eval()


def people(model, im):
    small = im.resize((int(im.width * SCALE), int(im.height * SCALE)))
    x = torchvision.transforms.functional.to_tensor(small)
    if torch.cuda.is_available(): x = x.cuda()
    with torch.no_grad():
        out = model([x])[0]
    keep = (out["labels"] == 1) & (out["scores"] > 0.45)
    ms = (out["masks"][keep, 0] > 0.5).cpu().numpy()
    return list(ms)


def iou(a, b):
    inter = np.logical_and(a, b).sum()
    return inter / max(1, np.logical_or(a, b).sum())


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    pts = [(float(sys.argv[i]), float(sys.argv[i + 1])) for i in range(3, len(sys.argv), 2)]
    frames = sorted(src.glob("f*.jpg"))
    model = load_model()
    prev = [None] * len(pts)
    for d in range(len(pts)): (dst / f"p{d}").mkdir(parents=True, exist_ok=True)
    for f in frames:
        im = Image.open(f).convert("RGB")
        ms = people(model, im)
        for d, (px, py) in enumerate(pts):
            pick = None
            if ms:
                if prev[d] is None:
                    sx, sy = int(px * SCALE), int(py * SCALE)
                    inside = [m for m in ms if 0 <= sy < m.shape[0] and 0 <= sx < m.shape[1] and m[sy, sx]]
                    if inside: pick = max(inside, key=lambda m: m.sum())
                    else:
                        def dist(m):
                            ys, xs = np.nonzero(m)
                            return (xs.mean() - sx) ** 2 + (ys.mean() - sy) ** 2 if len(xs) else 1e18
                        pick = min(ms, key=dist)
                else:
                    best = max(ms, key=lambda m: iou(m, prev[d]))
                    pick = best if iou(best, prev[d]) > 0.15 else prev[d]   # lost him for a frame: keep the old mask
            if pick is None: pick = prev[d] if prev[d] is not None else np.zeros((int(im.height * SCALE), int(im.width * SCALE)), bool)
            prev[d] = pick
            Image.fromarray((pick * 255).astype(np.uint8)).resize(im.size, Image.BILINEAR).save(dst / f"p{d}" / (f.stem + ".png"))
    print("masks", len(frames), "tracks", len(pts))


if __name__ == "__main__":
    main()
