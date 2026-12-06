"""THE EYE — Dual Online + Offline Multilingual OCR (Read) & Image Describer Engine.

Works reliably both ONLINE (Google Gemini Vision via `google-genai`) and OFFLINE
(100% local EasyOCR / RapidOCR for Arabic, English & Latin text + local BLIP
captioning, DETR object counting, and HSV dominant-color analysis for Describe).

Supported Modes:
- task="read"     : Extract every word, number, and symbol from any image.
- task="describe" : Detailed, structured scene description (overview, objects &
                    exact counts, colors & visual details, and visible text).

Supported Engine Modes:
- engine="auto"    : Online Gemini Vision when API key + internet are available;
                     seamless automatic fallback to 100% local Offline models.
- engine="online"  : Force Google Gemini Vision (requires GOOGLE_API_KEY + internet).
- engine="offline" : Force 100% local execution (zero internet, zero API key).
"""
from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass, field
from datetime import datetime
import io
import os
from pathlib import Path
import socket
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from PIL import Image, ImageOps, ImageStat

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None


SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".jfif"}

GEMINI_MODEL_DEFAULT = "gemini-3.8-flash"
GEMINI_MODEL_FALLBACKS = ("gemini-3.7-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite")

BLIP_MODEL_ID = "Salesforce/blip-image-captioning-base"
DETR_MODEL_ID = "facebook/detr-resnet-50"

# EasyOCR language packs supported out of the box (Arabic + English + Latin scripts)
READ_LANGUAGE_PROFILES = {
    "Auto (Arabic + English)": ["ar", "en"],
    "English / Latin (EN, FR, DE, ES, IT, TR)": ["en", "fr", "de", "es", "it", "tr"],
    "Arabic + English": ["ar", "en"],
    "English Only": ["en"],
}


@dataclass
class EyeResult:
    """Structured output returned by THE EYE for one analyzed image."""

    image_path: str
    task: str                  # "read" or "describe"
    engine_used: str           # e.g. "Online (Gemini Vision: gemini-3.8-flash)" or "Offline (EasyOCR + BLIP/DETR)"
    text: str                  # Full extracted text or formatted structured description
    language: str = "Auto"
    timestamp: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    warnings: List[str] = field(default_factory=list)


# ------------------------------------------------------------------ color utils
_COLOR_PALETTE: Tuple[Tuple[str, Tuple[int, int, int]], ...] = (
    ("Black", (20, 20, 20)),
    ("Dark Gray", (80, 80, 80)),
    ("Gray", (140, 140, 140)),
    ("Light Gray", (200, 200, 200)),
    ("White", (245, 245, 245)),
    ("Red", (205, 45, 45)),
    ("Dark Red", (125, 25, 30)),
    ("Orange", (235, 130, 35)),
    ("Brown", (130, 80, 45)),
    ("Beige", (220, 200, 165)),
    ("Yellow", (235, 210, 45)),
    ("Green", (50, 160, 65)),
    ("Dark Green", (25, 95, 45)),
    ("Teal", (35, 160, 165)),
    ("Sky Blue", (85, 175, 235)),
    ("Blue", (45, 95, 205)),
    ("Navy Blue", (25, 45, 110)),
    ("Purple", (130, 65, 185)),
    ("Pink", (230, 120, 170)),
)


def nearest_color_name(rgb: Tuple[int, int, int]) -> str:
    """Map an (R, G, B) tuple to a clear human-readable color name."""
    r, g, b = rgb
    best_name = "Gray"
    best_dist = 10**9
    for name, (pr, pg, pb) in _COLOR_PALETTE:
        dist = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def analyze_dominant_colors(img: Image.Image, top_k: int = 5) -> List[Tuple[str, float]]:
    """Return top human-readable dominant colors and their approximate % coverage."""
    rgb_img = img.convert("RGB")
    rgb_img.thumbnail((160, 160))
    pixels = list(rgb_img.getdata())
    if not pixels:
        return []
    counts = Counter(nearest_color_name(px) for px in pixels)
    total = len(pixels)
    ranked = [(name, round((cnt / total) * 100.0, 1)) for name, cnt in counts.most_common(top_k)]
    return [(n, p) for n, p in ranked if p >= 3.0] or ranked[:1]


def analyze_brightness_and_size(img: Image.Image) -> Tuple[int, int, str]:
    """Return (width, height, lighting_label) for an image."""
    w, h = img.size
    gray = img.convert("L")
    mean_luma = ImageStat.Stat(gray).mean[0]
    if mean_luma < 65:
        lighting = "Dark / low-light"
    elif mean_luma < 145:
        lighting = "Balanced / medium lighting"
    elif mean_luma < 205:
        lighting = "Bright / well-lit"
    else:
        lighting = "Very bright / high-key"
    return w, h, lighting


def load_image_safe(image_path: str | Path) -> Image.Image:
    """Open an image, apply EXIF orientation, and convert cleanly to RGB."""
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")
    with Image.open(path) as raw:
        oriented = ImageOps.exif_transpose(raw)
        return oriented.convert("RGB")


def list_images_in_folder(folder: str | Path) -> List[Path]:
    """Return sorted list of supported image files inside a directory."""
    root = Path(folder)
    if not root.is_dir():
        return []
    return sorted(
        p for p in root.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def has_internet(timeout: float = 2.0) -> bool:
    """Quick, low-latency connectivity probe (used only in Auto mode)."""
    try:
        with socket.create_connection(("generativelanguage.googleapis.com", 443), timeout=timeout):
            return True
    except OSError:
        return False


def get_api_key(env_path: Optional[Path] = None) -> str:
    """Read GOOGLE_API_KEY / GEMINI_API_KEY from environment or local .env."""
    if load_dotenv is not None:
        target = env_path or (Path(__file__).resolve().parent / ".env")
        if target.exists():
            load_dotenv(target, override=True)
    key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    if not key or "your-" in key.lower():
        return ""
    return key


def save_api_key(api_key: str, env_path: Optional[Path] = None) -> Path:
    """Persist GOOGLE_API_KEY cleanly to local .env (preserving other lines)."""
    target = env_path or (Path(__file__).resolve().parent / ".env")
    lines: List[str] = []
    if target.exists():
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    updated = False
    new_lines: List[str] = []
    for line in lines:
        if line.strip().startswith("GOOGLE_API_KEY="):
            new_lines.append(f"GOOGLE_API_KEY={api_key.strip()}")
            updated = True
        else:
            new_lines.append(line)
    if not updated:
        new_lines.append(f"GOOGLE_API_KEY={api_key.strip()}")
    target.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    os.environ["GOOGLE_API_KEY"] = api_key.strip()
    return target


# ------------------------------------------------------------------ main engine
class TheEyeEngine:
    """Unified Online + Offline Vision & OCR engine for THE EYE."""

    def __init__(self, env_path: Optional[Path] = None) -> None:
        self.env_path = env_path or (Path(__file__).resolve().parent / ".env")
        self._easyocr_readers: dict[tuple[str, ...], object] = {}
        self._rapidocr = None
        self._blip_processor = None
        self._blip_model = None
        self._detr_processor = None
        self._detr_model = None

    # ---------- Online (Gemini Vision) ----------
    def _build_read_prompt(self, language_hint: str) -> str:
        return (
            "You are THE EYE, a high-precision multilingual OCR engine. "
            "Extract ALL visible words, numbers, dates, prices, codes, punctuation, and symbols "
            "from this image with maximum accuracy.\n"
            f"Language preference/hint: {language_hint}.\n"
            "Rules:\n"
            "1. Support Arabic (preserve exact right-to-left Arabic wording and digits), English, "
            "and any Latin-script languages (French, German, Spanish, Italian, Turkish, etc.).\n"
            "2. Preserve natural reading order, line breaks, and table rows where applicable.\n"
            "3. Output ONLY the extracted text/numbers/symbols — no intro, no commentary, no markdown fences.\n"
            "4. If no readable text is present, reply exactly: [No readable text detected]"
        )

    def _build_describe_prompt(self, output_language: str) -> str:
        lang_instruction = (
            "Write the entire response in clear, natural Arabic."
            if output_language.lower().startswith("arab")
            else "Write the entire response in clear, natural English."
        )
        return (
            "You are THE EYE, an ultra-accurate visual analyst. Provide a thorough, factual, "
            "and structured description of this image.\n"
            f"{lang_instruction}\n"
            "Use these exact sections:\n"
            "1. Scene Overview: What the image shows, setting/environment, and overall composition.\n"
            "2. Objects & Exact Counts: Bullet list of every noticeable object, person, or item with exact counts (e.g., '- 2 × coffee mugs', '- 1 × silver laptop').\n"
            "3. Colors & Visual Details: Specific colors of the main objects, background, textures, and lighting.\n"
            "4. Visible Text / Symbols: Any text, labels, signs, or numbers visible in the image (or state 'None').\n"
            "Be strictly accurate — never invent objects that are not clearly visible."
        )

    def _run_online_gemini(
        self,
        img: Image.Image,
        prompt: str,
        api_key: str,
    ) -> Tuple[str, str]:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        preferred = os.getenv("GEMINI_MODEL", GEMINI_MODEL_DEFAULT)
        candidates = list(dict.fromkeys([preferred, GEMINI_MODEL_DEFAULT, *GEMINI_MODEL_FALLBACKS]))

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        img_part = types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png")

        last_exc: Optional[Exception] = None
        for model_name in candidates:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=[prompt, img_part],
                )
                text = (resp.text or "").strip()
                if text:
                    return text, f"Online (Gemini Vision: {model_name})"
            except Exception as exc:
                last_exc = exc
                err = str(exc).lower()
                recoverable = any(
                    tok in err
                    for tok in ("404", "503", "not found", "not_found", "unavailable", "overloaded", "high demand", "deprecated")
                )
                if not recoverable:
                    raise
                continue
        raise RuntimeError(f"All Gemini Vision models failed: {last_exc}")

    # ---------- Offline READ (EasyOCR Arabic+English/Latin + RapidOCR fallback) ----------
    def _get_easyocr_reader(self, lang_codes: Sequence[str]):
        key = tuple(sorted(lang_codes))
        if key not in self._easyocr_readers:
            import easyocr
            self._easyocr_readers[key] = easyocr.Reader(list(lang_codes), gpu=False, verbose=False)
        return self._easyocr_readers[key]

    def _run_offline_read(
        self,
        img: Image.Image,
        language_profile: str,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> Tuple[str, str, List[str]]:
        import numpy as np

        warnings: List[str] = []
        np_img = np.array(img)
        lang_codes = READ_LANGUAGE_PROFILES.get(language_profile, ["ar", "en"])

        # Try EasyOCR first (supports Arabic + English + Latin scripts locally!)
        try:
            if progress_cb:
                progress_cb(f"Loading local EasyOCR ({', '.join(lang_codes)})...")
            reader = self._get_easyocr_reader(lang_codes)
            results = reader.readtext(np_img, detail=1, paragraph=False)
            # Sort top-to-bottom, then left-to-right (grouping lines within ~18px vertically)
            def _sort_key(item):
                bbox = item[0]
                y_top = min(pt[1] for pt in bbox)
                x_left = min(pt[0] for pt in bbox)
                return (int(y_top // 18), x_left)

            results.sort(key=_sort_key)
            lines: List[str] = []
            current_band: Optional[int] = None
            band_tokens: List[str] = []
            for bbox, text, conf in results:
                cleaned = str(text).strip()
                if not cleaned:
                    continue
                band = int(min(pt[1] for pt in bbox) // 18)
                if current_band is None or band == current_band:
                    band_tokens.append(cleaned)
                    current_band = band
                else:
                    lines.append(" ".join(band_tokens))
                    band_tokens = [cleaned]
                    current_band = band
            if band_tokens:
                lines.append(" ".join(band_tokens))

            output = "\n".join(lines).strip() or "[No readable text detected]"
            return output, f"Offline (EasyOCR: {'+'.join(lang_codes)})", warnings
        except Exception as exc:
            warnings.append(f"EasyOCR unavailable ({exc}); trying RapidOCR fallback.")

        # Secondary offline fallback: RapidOCR (ONNX PP-OCRv4 — great for printed English/Latin)
        try:
            if progress_cb:
                progress_cb("Loading local RapidOCR fallback...")
            if self._rapidocr is None:
                from rapidocr_onnxruntime import RapidOCR
                self._rapidocr = RapidOCR()
            res, _ = self._rapidocr(np_img)
            if not res:
                return "[No readable text detected]", "Offline (RapidOCR ONNX)", warnings
            lines = [str(item[1]).strip() for item in res if len(item) >= 2 and str(item[1]).strip()]
            return "\n".join(lines) or "[No readable text detected]", "Offline (RapidOCR ONNX)", warnings
        except Exception as exc2:
            raise RuntimeError(
                "Offline OCR requires `easyocr` or `rapidocr-onnxruntime`. "
                f"Run `pip install -r requirements.txt` first. Details: {exc2}"
            ) from exc2

    # ---------- Offline DESCRIBE (BLIP caption + DETR object counts + HSV colors + OCR) ----------
    def _ensure_offline_vision_models(self, progress_cb: Optional[Callable[[str], None]] = None) -> None:
        from transformers import (
            AutoImageProcessor,
            AutoModelForObjectDetection,
            BlipForConditionalGeneration,
            BlipProcessor,
        )

        if self._blip_processor is None or self._blip_model is None:
            if progress_cb:
                progress_cb("Loading local BLIP image captioning model...")
            self._blip_processor = BlipProcessor.from_pretrained(BLIP_MODEL_ID)
            self._blip_model = BlipForConditionalGeneration.from_pretrained(BLIP_MODEL_ID)

        if self._detr_processor is None or self._detr_model is None:
            if progress_cb:
                progress_cb("Loading local DETR object counting model...")
            self._detr_processor = AutoImageProcessor.from_pretrained(DETR_MODEL_ID)
            self._detr_model = AutoModelForObjectDetection.from_pretrained(DETR_MODEL_ID)

    def _run_offline_describe(
        self,
        img: Image.Image,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> Tuple[str, str, List[str]]:
        warnings: List[str] = []
        w, h, lighting = analyze_brightness_and_size(img)
        dominant_colors = analyze_dominant_colors(img, top_k=5)

        caption = None
        detected_objects: Counter[str] = Counter()
        object_colors: dict[str, Counter[str]] = {}

        try:
            import torch

            self._ensure_offline_vision_models(progress_cb=progress_cb)

            # 1. Scene caption via BLIP
            if progress_cb:
                progress_cb("Generating local scene description (BLIP)...")
            inputs = self._blip_processor(images=img, return_tensors="pt")
            with torch.no_grad():
                out = self._blip_model.generate(**inputs, max_new_tokens=60)
            caption = self._blip_processor.decode(out[0], skip_special_tokens=True).strip()
            if caption:
                caption = caption[0].upper() + caption[1:]

            # 2. Exact object detection & counts + per-object dominant color via DETR
            if progress_cb:
                progress_cb("Detecting and counting objects locally (DETR)...")
            det_inputs = self._detr_processor(images=img, return_tensors="pt")
            with torch.no_grad():
                det_outputs = self._detr_model(**det_inputs)
            target_sizes = torch.tensor([[h, w]])
            parsed = self._detr_processor.post_process_object_detection(
                det_outputs, target_sizes=target_sizes, threshold=0.65
            )[0]

            for score, label_id, box in zip(parsed["scores"], parsed["labels"], parsed["boxes"]):
                label = str(self._detr_model.config.id2label[int(label_id)])
                detected_objects[label] += 1
                x1, y1, x2, y2 = [max(0, int(round(v))) for v in box.tolist()]
                x2, y2 = min(w, x2), min(h, y2)
                if x2 > x1 + 4 and y2 > y1 + 4:
                    crop = img.crop((x1, y1, x2, y2))
                    crop_colors = analyze_dominant_colors(crop, top_k=1)
                    if crop_colors:
                        object_colors.setdefault(label, Counter())[crop_colors[0][0]] += 1
        except Exception as exc:
            warnings.append(
                f"Local BLIP/DETR models not cached or unavailable ({exc}). "
                "Click 'Download Offline Models' while online once to enable full offline scene & object detection."
            )

        # 3. Quick offline visible-text scan
        visible_text = "None"
        try:
            ocr_text, _, _ = self._run_offline_read(img, "Auto (Arabic + English)")
            if ocr_text and ocr_text != "[No readable text detected]":
                visible_text = ocr_text
        except Exception:
            pass

        # Assemble structured report matching Online Describe layout
        sections: List[str] = []
        overview_line = caption or "Local visual summary (install/cache BLIP+DETR for full scene captioning)."
        sections.append(
            f"1. Scene Overview\n"
            f"- Summary: {overview_line}\n"
            f"- Image Size: {w} × {h} px | Lighting: {lighting}"
        )

        if detected_objects:
            obj_lines = []
            for label, count in detected_objects.most_common():
                color_hint = ""
                if label in object_colors:
                    top_c = ", ".join(c for c, _ in object_colors[label].most_common(2))
                    color_hint = f" (mostly {top_c})"
                obj_lines.append(f"- {count} × {label}{color_hint}")
            sections.append("2. Objects & Exact Counts\n" + "\n".join(obj_lines))
        else:
            sections.append("2. Objects & Exact Counts\n- No distinct standard objects detected above confidence threshold.")

        color_str = ", ".join(f"{name} ({pct}%)" for name, pct in dominant_colors) or "Unavailable"
        sections.append(f"3. Colors & Visual Details\n- Dominant Colors: {color_str}\n- Lighting: {lighting}")
        sections.append(f"4. Visible Text / Symbols\n{visible_text}")

        engine_label = "Offline (BLIP + DETR + Color/OCR)" if caption else "Offline (Color + Local OCR)"
        return "\n\n".join(sections), engine_label, warnings

    # ---------- Pre-cache helper for Offline Mode ----------
    def prepare_offline_models(
        self,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> List[str]:
        """Download and cache all local offline models (EasyOCR ar+en, BLIP, DETR) once while online."""
        status_log: List[str] = []
        if progress_cb:
            progress_cb("Downloading offline OCR weights (Arabic + English)...")
        self._get_easyocr_reader(["ar", "en"])
        status_log.append("EasyOCR (Arabic + English) cached.")

        if progress_cb:
            progress_cb("Downloading offline Describe models (BLIP + DETR)...")
        self._ensure_offline_vision_models(progress_cb=progress_cb)
        status_log.append("BLIP captioning + DETR object detection cached.")
        return status_log

    # ---------- Public unified entry point ----------
    def analyze(
        self,
        image_path: str | Path,
        task: str = "read",
        engine: str = "auto",
        language: str = "Auto (Arabic + English)",
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> EyeResult:
        """Analyze one image in `read` or `describe` mode using `auto`, `online`, or `offline`."""
        task_norm = task.strip().lower()
        if task_norm not in {"read", "describe"}:
            raise ValueError(f"Unsupported task '{task}'. Choose 'read' or 'describe'.")

        engine_norm = engine.strip().lower()
        if engine_norm not in {"auto", "online", "offline"}:
            raise ValueError(f"Unsupported engine '{engine}'. Choose 'auto', 'online', or 'offline'.")

        img = load_image_safe(image_path)
        warnings: List[str] = []
        api_key = get_api_key(self.env_path)

        use_online = False
        if engine_norm == "online":
            if not api_key:
                raise RuntimeError(
                    "Online mode requires a GOOGLE_API_KEY. Click 'API Key' in THE EYE (free from Google AI Studio), "
                    "or switch Engine Mode to 'Offline' or 'Auto'."
                )
            use_online = True
        elif engine_norm == "auto":
            if api_key and has_internet():
                use_online = True
            elif not api_key:
                warnings.append("No GOOGLE_API_KEY configured — running in 100% Offline mode.")
            else:
                warnings.append("No internet connection detected — switched seamlessly to 100% Offline mode.")

        if use_online:
            try:
                if progress_cb:
                    progress_cb("Analyzing image online via Gemini Vision...")
                prompt = (
                    self._build_read_prompt(language)
                    if task_norm == "read"
                    else self._build_describe_prompt(language)
                )
                text, used = self._run_online_gemini(img, prompt, api_key)
                return EyeResult(
                    image_path=str(Path(image_path).resolve()),
                    task=task_norm,
                    engine_used=used,
                    text=text,
                    language=language,
                    warnings=warnings,
                )
            except Exception as exc:
                if engine_norm == "online":
                    raise
                warnings.append(f"Online Gemini Vision failed ({exc}); fell back to Offline mode.")

        # Offline execution
        if task_norm == "read":
            text, used, off_warn = self._run_offline_read(img, language, progress_cb=progress_cb)
        else:
            text, used, off_warn = self._run_offline_describe(img, progress_cb=progress_cb)

        return EyeResult(
            image_path=str(Path(image_path).resolve()),
            task=task_norm,
            engine_used=used,
            text=text,
            language=language,
            warnings=warnings + off_warn,
        )


# ----------------------------------------------------------------- export utils
def export_results_txt(results: Sequence[EyeResult], dest: str | Path) -> Path:
    """Save one or more EyeResult items to a clean UTF-8 text/Markdown file."""
    path = Path(dest)
    blocks = []
    for r in results:
        blocks.append(
            f"=== {Path(r.image_path).name} ===\n"
            f"Mode: {r.task.upper()} | Engine: {r.engine_used} | Time: {r.timestamp}\n"
            f"{'-' * 60}\n"
            f"{r.text}\n"
        )
    path.write_text("\n".join(blocks), encoding="utf-8")
    return path


def export_results_csv(results: Sequence[EyeResult], dest: str | Path) -> Path:
    """Save single or batch EyeResult items to a UTF-8-SIG CSV (Excel-friendly for Arabic!)."""
    path = Path(dest)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["file_name", "file_path", "mode", "engine", "language", "timestamp", "output"])
        for r in results:
            writer.writerow([
                Path(r.image_path).name,
                r.image_path,
                r.task,
                r.engine_used,
                r.language,
                r.timestamp,
                r.text,
            ])
    return path
