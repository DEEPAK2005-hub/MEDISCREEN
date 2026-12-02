"""Local OCR (no outside AI): OpenCV clean-up -> Tesseract LSTM engine (an open-source neural network, runs on this computer).
Several pre-processing variants are tried and the one with the best word-level confidence wins. Every word keeps its confidence so the app can
ask the user to confirm doubtful values instead of guessing. Handwriting is NOT supported by this engine and is detected and refused honestly."""
import io, re, shutil, subprocess, tempfile, os
import numpy as np

TESS = shutil.which("tesseract")
def available(): return TESS is not None

def _decode(data):
    import cv2
    arr = np.frombuffer(data, np.uint8); img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None: raise ValueError("Could not open this image.")
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB"); img = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    except Exception: pass
    return img

def _deskew(gray):
    import cv2
    th = cv2.threshold(cv2.GaussianBlur(gray, (5, 5), 0), 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    pts = cv2.findNonZero(th)
    if pts is None or len(pts) < 500: return gray
    ang = cv2.minAreaRect(pts)[-1]; ang = ang - 90 if ang > 45 else ang
    if abs(ang) < 0.3 or abs(ang) > 20: return gray
    h, w = gray.shape; M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    return cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

def variants(img):
    """Yield (name, binary/gray image) pre-processing variants. Target height ~ 2400 px keeps small print readable."""
    import cv2
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); h, w = g.shape; s = 2400 / max(h, w)
    if s > 1.0 or s < 0.6: g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
    g = _deskew(g)
    bg = cv2.medianBlur(g, 51); flat = cv2.divide(g, bg, scale=255)                      # remove shadows / uneven light
    yield "flat", flat
    yield "otsu", cv2.threshold(cv2.GaussianBlur(flat, (3, 3), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    yield "adaptive", cv2.adaptiveThreshold(flat, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 15)
    yield "clahe", cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(g)

def _tess(img, psm=6, timeout=90):
    import cv2
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "in.png"); cv2.imwrite(p, img)
        r = subprocess.run([TESS, p, "-", "--oem", "1", "--psm", str(psm), "-c", "preserve_interword_spaces=1", "tsv"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    words = []
    for ln in r.stdout.splitlines()[1:]:
        c = ln.split("\t")
        if len(c) < 12 or c[0] != "5": continue
        t = c[11].strip()
        if not t: continue
        try: conf = float(c[10])
        except ValueError: continue
        if conf < 0: continue
        words.append(dict(text=t, conf=conf / 100.0, block=int(c[2]), par=int(c[3]), line=int(c[4]), x=int(c[6]), y=int(c[7]), w=int(c[8]), h=int(c[9])))
    return words

def _lines(words):
    """Group words into text lines (tesseract line ids), keep per-word confidence."""
    out = {}
    for w in words: out.setdefault((w["block"], w["par"], w["line"]), []).append(w)
    lines = []
    for k, ws in out.items():
        ws.sort(key=lambda w: w["x"]); lines.append(dict(text=" ".join(w["text"] for w in ws), conf=sum(w["conf"] for w in ws) / len(ws), words=ws, y=min(w["y"] for w in ws)))
    lines.sort(key=lambda l: l["y"]); return lines

def _score(words):
    good = [w for w in words if w["conf"] >= 0.6 and re.search(r"[A-Za-z0-9]{2,}", w["text"])]
    return len(good) * (sum(w["conf"] for w in good) / len(good) if good else 0)

HAND_NOTE = "This looks handwritten or very low quality. Local OCR cannot read handwriting reliably, so please type the medicines/values yourself or upload a printed copy."

def read_image(data, quality_floor=0.55):
    """Returns dict(lines, text, mean_conf, variant, legible, note)."""
    if not available(): return dict(lines=[], text="", mean_conf=0.0, variant="", legible=False, note="Tesseract OCR is not installed on this computer (see README).")
    img = _decode(data); best = (-1, None, "", None)
    for name, im in variants(img):
        try: ws = _tess(im, 6)
        except Exception: continue
        sc = _score(ws)
        if sc > best[0]: best = (sc, ws, name, im)
    ws = best[1] or []; lines = _lines(ws)
    confs = [w["conf"] for w in ws]; mean = sum(confs) / len(confs) if confs else 0.0
    letters = sum(1 for w in ws if re.fullmatch(r"[A-Za-z]{3,}", w["text"]) and w["conf"] >= 0.7)
    legible = bool(ws) and mean >= quality_floor and letters >= 8
    return dict(lines=lines, text="\n".join(l["text"] for l in lines), mean_conf=mean, variant=best[2], legible=legible, note="" if legible else HAND_NOTE, _img=best[3])

def read_pdf_pages(data, max_pages=6):
    import pymupdf
    out = []
    with pymupdf.open(stream=data, filetype="pdf") as d:
        for pg in list(d)[:max_pages]:
            import report_reader as _RR; t = _RR.fix_pua(pg.get_text()).strip()
            if len(t) > 40: out.append(dict(lines=[dict(text=x, conf=1.0, words=[]) for x in t.splitlines() if x.strip()], text=t, mean_conf=1.0, variant="pdf-text", legible=True, note=""))
            else: out.append(read_image(pg.get_pixmap(dpi=250).tobytes("png")))
    return out

def reocr_digits(img, x0, y0, y1, pad=8):
    """Digits-only second pass over the right part of one row."""
    import cv2
    h, w = img.shape[:2]; x0 = max(0, int(x0)); y0 = max(0, int(y0) - pad); y1 = min(h, int(y1) + pad)
    if x0 >= w - 10 or y1 - y0 < 8: return ""
    crop = cv2.resize(img[y0:y1, x0:w], None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC); crop = cv2.copyMakeBorder(crop, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "r.png"); cv2.imwrite(p, crop)
        r = subprocess.run([TESS, p, "-", "--oem", "1", "--psm", "7", "-c", "tessedit_char_whitelist=0123456789.<>-/%", "-c", "preserve_interword_spaces=1"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    return re.sub(r"\s+", " ", r.stdout).strip()
