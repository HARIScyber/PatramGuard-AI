"""Prepare CPU OCR inputs and map detections back to original page pixels."""
import cv2
import numpy as np

from backend.processing.image_preprocessing import estimate_skew_angle


def prepare(gray):
    height, width = gray.shape
    scale = min(1.8 if max(gray.shape) < 950 else 1.0, 2400 / max(gray.shape))
    # Prefer horizontal lines when a page has a strong vertical text projection.
    thumb = cv2.resize(gray, (max(1, int(width * scale)), max(1, int(height * scale))))
    thumb = cv2.medianBlur(thumb, 3)
    ink = thumb < min(210, float(thumb.mean()) * 0.85)
    vertical = ink.sum(axis=0).std() > 1.8 * ink.sum(axis=1).std()
    skew = estimate_skew_angle(thumb)
    angle = (90 if vertical else 0) + (skew if 0.8 <= abs(skew) <= 15 else 0)
    transform = cv2.getRotationMatrix2D((width / 2, height / 2), angle, scale)
    w, h = np.ceil(np.abs(transform[:, :2]) @ [width, height]).astype(int)
    transform[:, 2] += [(w - width) / 2, (h - height) / 2]
    image = cv2.warpAffine(gray, transform, (int(w), int(h)), borderValue=255, flags=cv2.INTER_CUBIC)
    image = cv2.medianBlur(image, 3)
    return image, cv2.invertAffineTransform(transform), {"angle": angle, "scale": scale}


def original_box(box, inverse, shape):
    x1, y1, x2, y2 = box
    points = np.array([[x, y, 1] for x in (x1, x2) for y in (y1, y2)]) @ inverse.T
    points = points.clip([0, 0], [shape[1], shape[0]])
    return tuple(float(v) for v in np.r_[points.min(axis=0), points.max(axis=0)])
