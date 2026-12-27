# pyright: reportArgumentType=false, reportCallIssue=false
# (OpenCV and regex results are loosely typed; the behaviour is covered by tests)
"""Clean up phone photos of InBody sheets before OCR (flatten, straighten, contrast)."""

import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageOps

try:  # optional: lets us open iPhone HEIC photos (pip install pillow-heif)
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:
    pass


def load_image(path):
    """Open a photo as an OpenCV image. Returns None if the file is not a readable image."""
    image = cv2.imread(str(path))
    if image is not None:
        return image
    # OpenCV can't read some formats (e.g. HEIC) - try Pillow instead
    try:
        with Image.open(path) as pil:
            pil = ImageOps.exif_transpose(pil).convert("RGB")
            return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def find_angle(gray):
    """Try angles from -8 to +8 degrees and keep the one where text lines are straightest."""
    small = cv2.resize(gray, None, fx=0.5, fy=0.5)
    ink = 255 - cv2.adaptiveThreshold(small, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    h, w = small.shape
    best_score, best_angle = -1, 0
    for angle in np.arange(-8, 8.25, 0.25):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        turned = cv2.warpAffine(ink, M, (w, h))
        score = np.var(turned.sum(axis=1))
        if score > best_score:
            best_score, best_angle = score, angle
    return best_angle


def straighten(gray):
    angle = find_angle(gray)
    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    return cv2.warpAffine(gray, M, (w, h), borderValue=255)


def best_channel(image):
    """Use the color channel with the most contrast (helps with colored light)."""
    channels = [image[:, :, i] for i in range(3)]
    return max(channels, key=lambda c: c.std())


def order_corners(points):
    """Sort 4 corners as: top-left, top-right, bottom-right, bottom-left."""
    s = points.sum(axis=1)
    d = np.diff(points, axis=1).ravel()
    return np.array(
        [points[np.argmin(s)], points[np.argmin(d)], points[np.argmax(s)], points[np.argmax(d)]],
        dtype="float32",
    )


def find_paper(image):
    """Find the 4 corners of the paper (the biggest bright area). Returns None if not found."""
    scale = 1000 / max(image.shape[:2])
    small = cv2.resize(image, None, fx=scale, fy=scale)
    bright = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[:, :, 2]
    bright = cv2.GaussianBlur(bright, (5, 5), 0)
    _, mask = cv2.threshold(bright, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    paper = max(contours, key=cv2.contourArea)
    if cv2.contourArea(paper) < 0.15 * mask.size:
        return None

    hull = cv2.convexHull(paper)
    for eps in [0.02, 0.03, 0.04, 0.05, 0.07]:
        corners = cv2.approxPolyDP(hull, eps * cv2.arcLength(hull, True), True)
        if len(corners) == 4:
            return order_corners(corners.reshape(4, 2) / scale)
    return order_corners(cv2.boxPoints(cv2.minAreaRect(hull)) / scale)


def flatten(image):
    """Make a sheet photographed at an angle look flat, at A4 size (300 dpi)."""
    corners = find_paper(image)
    if corners is None:
        return None
    W, H = 2480, 3508
    target = np.array([[0, 0], [W, 0], [W, H], [0, H]], dtype="float32")
    M = cv2.getPerspectiveTransform(corners, target)
    return cv2.warpPerspective(image, M, (W, H), borderValue=(255, 255, 255))


MAX_SIDE = 4000  # pixels. Bigger photos are shrunk first, so the 3x versions stay small enough for Tesseract


def limit_size(image):
    """Shrink very large images (e.g. 48 MP phone photos or big scanned PDFs)."""
    longest = max(image.shape[:2])
    if longest <= MAX_SIDE:
        return image
    scale = MAX_SIDE / longest
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)


SHEET_WORDS = ["inbody", "weight", "body", "mass", "fat", "agirlik", "vucut", "yag", "kas"]


def count_sheet_words(gray):
    """Quick OCR on a small copy: how many typical InBody words can we see?"""
    small = cv2.resize(gray, None, fx=0.5, fy=0.5)
    text = pytesseract.image_to_string(small, config="--psm 3").lower()
    return sum(text.count(word) for word in SHEET_WORDS)


def fix_orientation(image):
    """An InBody sheet is taller than wide. If the image is sideways, turn it the right way."""
    h, w = image.shape[:2]
    if w <= h * 1.1:
        return image
    options = [cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE), cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)]
    scores = [count_sheet_words(cv2.cvtColor(o, cv2.COLOR_BGR2GRAY)) for o in options]
    return options[scores.index(max(scores))]


def enlarge(gray, times, longest):
    """Make small photos bigger for OCR, but never past `longest` pixels.

    Phone photos are already large. Enlarging them further reads the same values and takes more than twice as long
    (45 test photos and the 5 fixtures at phone size, 26 Dec 2026; smaller limits lose values).
    """
    scale = min(times, longest / max(gray.shape[:2]))
    method = cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA
    return cv2.resize(gray, None, fx=scale, fy=scale, interpolation=method)


def make_versions(image):
    """Make a few cleaned versions of the photo. OCR reads each one, then we combine the results.

    `image` is an OpenCV image (or a file path, for convenience).
    """
    if not isinstance(image, np.ndarray):
        image = load_image(image)
    image = fix_orientation(limit_size(image))
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    versions = []
    # 1. straightened + up to 2x bigger (the old method)
    versions.append(enlarge(straighten(gray), 2, 3840))

    # 2. flattened paper (fixes photos taken at an angle)
    flat = flatten(image)
    if flat is not None:
        versions.append(straighten(best_channel(flat)))

    # 3. best color channel + up to 3x bigger (helps with colored light and far photos)
    versions.append(enlarge(straighten(best_channel(image)), 3, 5760))
    return versions
