"""OpenCV image preprocessing: blur, skew, deskew, denoise, contrast enhancement, and cropping."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np


def compute_blur_score(gray: np.ndarray) -> float:
    """Variance of Laplacian (higher = sharper)."""
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate document skew angle in degrees using minAreaRect on ink pixels."""
    try:
        inverted = cv2.bitwise_not(gray)
        _, thresh = cv2.threshold(inverted, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) < 100:
            return 0.0
        # Subsample for speed on large images
        if len(coords) > 25000:
            idx = np.linspace(0, len(coords) - 1, 25000, dtype=int)
            coords = coords[idx]
        angle = cv2.minAreaRect(coords[:, ::-1].astype(np.float32))[-1]
        if angle < -45:
            angle = 90 + angle
        elif angle > 45:
            angle = angle - 90
        return float(round(angle, 2))
    except Exception:
        return 0.0


def rotate_image(img: np.ndarray, angle_deg: float) -> np.ndarray:
    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    mat = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    return cv2.warpAffine(
        img,
        mat,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )


def preprocess_document_image(
    image_path: Path,
    output_path: Path,
    apply_deskew: bool = True,
    apply_denoise: bool = True,
    apply_clahe: bool = True,
) -> Dict[str, Any]:
    """Run non-destructive preprocessing preserving the original image."""
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not read image at {image_path}")

    gray_orig = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray_orig.shape[:2]
    orig_blur = compute_blur_score(gray_orig)
    orig_contrast = float(np.std(gray_orig))
    orig_brightness = float(np.mean(gray_orig))
    skew_deg = estimate_skew_angle(gray_orig)

    processed = img.copy()
    deskewed = False
    if apply_deskew and 1.0 <= abs(skew_deg) <= 15.0:
        processed = rotate_image(processed, skew_deg)
        deskewed = True

    if apply_denoise and orig_blur > 20.0:
        processed = cv2.fastNlMeansDenoisingColored(processed, None, 6, 6, 7, 21)

    if apply_clahe:
        lab = cv2.cvtColor(processed, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_enhanced = clahe.apply(l_ch)
        processed = cv2.cvtColor(cv2.merge((l_enhanced, a_ch, b_ch)), cv2.COLOR_LAB2BGR)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), processed)

    gray_post = cv2.cvtColor(processed, cv2.COLOR_BGR2GRAY)
    return {
        "original_path": str(image_path),
        "preprocessed_path": str(output_path),
        "width": int(w),
        "height": int(h),
        "blur_score_original": round(orig_blur, 2),
        "blur_score_processed": round(compute_blur_score(gray_post), 2),
        "contrast_original": round(orig_contrast, 2),
        "contrast_processed": round(float(np.std(gray_post)), 2),
        "brightness_mean": round(orig_brightness, 2),
        "skew_angle_deg": skew_deg,
        "deskew_applied": deskewed,
        "denoise_applied": bool(apply_denoise and orig_blur > 20.0),
        "clahe_applied": apply_clahe,
    }


def crop_and_enhance_region(
    image_path: Path,
    bbox: Tuple[float, float, float, float],
    output_path: Path,
    padding_px: int = 12,
    upscale_factor: float = 2.0,
) -> Optional[Path]:
    """Crop a bounding box with padding, upscale, and boost contrast for crop re-reading."""
    img = cv2.imread(str(image_path))
    if img is None:
        return None
    h, w = img.shape[:2]
    x1 = max(0, int(bbox[0]) - padding_px)
    y1 = max(0, int(bbox[1]) - padding_px)
    x2 = min(w, int(bbox[2]) + padding_px)
    y2 = min(h, int(bbox[3]) + padding_px)
    if x2 <= x1 + 2 or y2 <= y1 + 2:
        return None

    crop = img[y1:y2, x1:x2]
    if upscale_factor > 1.0 and max(crop.shape[:2]) < 1200:
        crop = cv2.resize(
            crop,
            None,
            fx=upscale_factor,
            fy=upscale_factor,
            interpolation=cv2.INTER_CUBIC,
        )
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(4, 4))
    enhanced = clahe.apply(gray)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), enhanced)
    return output_path
