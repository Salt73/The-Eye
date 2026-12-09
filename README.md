<p align="center">
  <img src="assets/banner.svg" alt="THE EYE — All-Seeing Multilingual OCR and Visual Scene Analyzer" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-e63946?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Modes-READ_%26_DESCRIBE-1d2030?style=for-the-badge" alt="Modes">
  <img src="https://img.shields.io/badge/Works-Online_%2B_Offline-2a9d8f?style=for-the-badge" alt="Online and Offline">
  <img src="https://img.shields.io/badge/Languages-Arabic_%7C_English_%7C_Latin-f4a261?style=for-the-badge" alt="Languages">
  <img src="https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-5a3d7a?style=for-the-badge" alt="License">
</p>

<p align="center">
  <a href="#-the-twin-powers-of-the-eye">👁️ Powers</a> •
  <a href="#-online-vs-offline--how-the-eye-operates">🌐 Online vs Offline</a> •
  <a href="#-one-click-installation-no-terminal-needed">🚀 Quick Start</a> •
  <a href="#-how-to-operate-the-eye">🧭 User Guide</a> •
  <a href="#-troubleshooting">🧯 FAQ</a>
</p>

---

## 👁️ Behold THE EYE

> *“Mortals squint at blurry receipts, tangled Arabic signs, and crowded photos. **THE EYE** does not squint. THE EYE reads every syllable, counts every object, names every color — whether connected to the cloud or sealed in an offline bunker.”*

**THE EYE** is a sleek, dark-themed desktop application built for everyday users who need **accurate, reliable image intelligence** with zero command-line pain. Hand it **any image** (or an entire folder of images) — receipts, documents, screenshots, street signs, book pages, product photos, or real-world scenes — and choose one of its two powers:

---

## ⚡ The Twin Powers of THE EYE

| Mode | What THE EYE Does | Languages & Output |
|---|---|---|
| **📖 READ** *(Multilingual OCR)* | Extracts **every visible word, number, price, date, code, and symbol** from any image while preserving natural reading order and line breaks. | **Arabic**, **English**, and **Latin-script languages** (French, German, Spanish, Italian, Turkish, etc.) |
| **🔎 DESCRIBE** *(Visual Scene Analyst)* | Delivers a detailed, structured visual breakdown: **1) Scene Overview**, **2) Objects & Exact Counts**, **3) Colors & Visual Details** (colors, lighting, dimensions), and **4) Visible Text / Symbols**. | Structured report in **English** or **Arabic** |

Plus built-in quality-of-life tools:
- **🖼️ Single Image or 📁 Batch Folder Scan** (`PNG`, `JPG`, `JPEG`, `WEBP`, `BMP`, `TIFF`, `JFIF`)
- **📋 One-Click Copy**, **💾 Export TXT / Markdown**, and **📊 Export Excel-Friendly CSV** (UTF-8 with BOM so Arabic opens cleanly in Microsoft Excel!)
- **🔑 Built-in API Key Dialog** & **📦 One-Click Offline Model Downloader** — non-technical users never edit config files!

---

## 🌐 Online vs. 🔌 Offline — How THE EYE Operates

**THE EYE** is engineered so **both READ and DESCRIBE work reliably Online AND 100% Offline**:

| Feature | 🌐 Online Mode (Google Gemini Vision) | 🔌 Offline Mode (100% Local AI) |
|---|---|---|
| **Internet / API Key Needed?** | Yes (free `GOOGLE_API_KEY` from Google AI Studio) | **None** — works with Wi-Fi completely turned off! |
| **📖 READ Engine** | `google-genai` (`gemini-3.8-flash` with automatic Flash fallback) | **EasyOCR** (`ar + en` + Latin languages) with **RapidOCR ONNX** fallback |
| **🔎 DESCRIBE Engine** | Gemini Vision multimodal structured analysis (English or Arabic) | **BLIP** local captioning + **DETR** object detection (exact counts) + **Pillow HSV** dominant-color & lighting analyzer + local OCR visible-text scan |
| **Best For** | Maximum accuracy on messy handwriting, complex Arabic layouts, and rich Arabic/English scene descriptions | Private/sensitive documents, air-gapped PCs, travel, or zero-API-key everyday use |

### ⚡ Engine Mode Switcher (Inside the GUI)
- **`⚡ Auto (Online → Offline)`** *(Default)*: Automatically uses Online Gemini Vision if an API key and internet are detected, and **seamlessly falls back to 100% Offline local models** if you are disconnected or have no API key.
- **`🌐 Online (Gemini Vision)`**: Forces Online mode (gives a clear prompt if no API key is configured).
- **`🔌 Offline (100% Local)`**: Forces 100% local execution — never sends a single byte over the network.

---

## 🚀 One-Click Installation (No Terminal Needed!)

### 🪄 Option A: Windows One-Click Launch *(Recommended for Non-Technical Users)*

1. Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/) *(tick **"Add python.exe to PATH"** during setup)*.
2. Click the green **Code** button at the top of this page → **Download ZIP**, then extract the folder anywhere.
3. Double-click **`Start_The_Eye.bat`**.
4. On the first launch, THE EYE automatically creates its own isolated `venv`, installs all packages from `requirements.txt`, and opens the desktop window! 👁️✨

### 💻 Option B: Terminal Setup (Windows / macOS / Linux)

```bash
git clone https://github.com/Salt73/The-Eye.git
cd The-Eye
python -m venv venv
# Windows: .\venv\Scripts\activate  |  macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python the_eye.pyw
```

---

## 🧭 How to Operate THE EYE

### 🌐 Operating in Online Mode (Fastest & Highest Accuracy)
1. Open THE EYE via `Start_The_Eye.bat`.
2. Click **🔑 API Key** in the top-right corner.
3. Click the link to grab a free key from [Google AI Studio](https://aistudio.google.com/apikey), paste it, and click **💾 Save Key** (the top badge turns green: `🌐 Online Key Ready`).
4. Pick **📖 READ** or **🔎 DESCRIBE**, choose your image/folder, and click **👁️ ANALYZE WITH THE EYE**.

### 🔌 Operating in 100% Offline Mode (Zero Internet, Zero API Key)
1. **One-time preparation (while online):** Open THE EYE and click **📦 Download Offline Models** in the top-right corner. Wait once while EasyOCR (Arabic + English), BLIP, and DETR cache locally on your PC.
2. **Anytime after that (even with Wi-Fi OFF!):** Set **ENGINE** to **`🔌 Offline (100% Local)`** (or leave on **`⚡ Auto`**).
3. Pick **📖 READ** or **🔎 DESCRIBE**, select any image or folder, and click **👁️ ANALYZE WITH THE EYE** — everything runs completely on your machine!

---

## 🗂️ Inside THE EYE's Lair

```text
The-Eye/
├── Start_The_Eye.bat    🚀 One-click Windows setup & launcher
├── the_eye.pyw          👁️ Dark-villain Tkinter desktop GUI
├── eye_engine.py        🧠 Dual Online + Offline Read & Describe engine
├── requirements.txt     📦 Python dependencies
├── .env.example         🔑 Optional Online API key template
├── assets/banner.svg    🎨 THE EYE banner artwork
├── tests/test_eye.py    ✅ Automated Online & Offline test suite
└── LICENSE              ⚖️ CC BY-NC-SA 4.0 (Non-Commercial)
```

---

## 🧯 Troubleshooting

<details>
<summary><b>Offline DESCRIBE says "Local BLIP/DETR models not cached"</b></summary>
<br>
Connect to the internet once, open THE EYE, and click <b>📦 Download Offline Models</b> in the top-right corner. After that one-time download, Offline DESCRIBE works forever with zero internet!
</details>

<details>
<summary><b>Arabic characters look garbled when opening exported CSV in Excel</b></summary>
<br>
THE EYE exports CSV files with <b>UTF-8 BOM (<code>utf-8-sig</code>)</b> specifically so Microsoft Excel displays Arabic text cleanly when double-clicked.
</details>

<details>
<summary><b>Online mode shows a high-demand (503) error</b></summary>
<br>
THE EYE automatically steps through its Gemini Flash fallback chain (<code>gemini-3.8-flash</code> → <code>gemini-3.7-flash</code> → <code>gemini-3.5-flash-lite</code> → <code>gemini-2.5-flash-lite</code>), and in <b>⚡ Auto</b> mode falls back smoothly to Offline local models!
</details>

---

## 📜 License

Licensed under [CC BY-NC-SA 4.0](LICENSE) — free for personal, academic, and non-commercial use with attribution; commercial use and resale are prohibited.

---

<h3 align="center">👁️ Nothing Escapes THE EYE.</h3>
<p align="center">Made with 👁️ and Python by <b>Mohammed Sultan</b></p>
<p align="center">
  <img src="https://forthebadge.com/images/badges/built-with-love.svg" alt="Built with Love">
  <img src="https://forthebadge.com/images/badges/powered-by-coffee.svg" alt="Powered by Coffee">
</p>
