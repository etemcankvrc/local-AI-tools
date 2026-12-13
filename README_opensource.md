# AI Local Translator — Free Edition (Open Source)

**100% local, offline AI subtitle translator.** Translate `.srt` subtitle files between dozens of
languages on your own PC using local [Ollama](https://ollama.com) models. No API keys, no cloud,
no character limits.

<p align="center"><img src="docs/demo.gif" alt="AI Local Translator Free Edition demo: translating two SRT files with a local Ollama model" width="720"></p>

> This is the **Free Edition** source code: **SRT subtitle translation**. Video / audio
> translation, live web-page translation and manga / webtoon OCR are part of the PRO edition and
> are **not** included here.

## ✨ Features

- **Batch SRT translation** — queue many `.srt` files and translate them in one go, with
  context-locking and zero line-skipping.
- **Any local Ollama text model** — Qwen2.5, Qwen3, Gemma, TranslateGemma, Llama, Phi-4, Mistral…
- **Keeps your subtitles intact** — timestamps, `{\an8}` positions, italics and two-speaker
  dialogue lines are preserved.
- **Smart encoding detection** — UTF-8, UTF-16, Turkish (cp1254), Cyrillic and more.
- **Built-in model downloader** — download and delete Ollama models from inside the app, with
  size and license info.
- **Remembers your settings** — the interface opens in the language you last used.
- **Multi-language UI** — English, Türkçe, 日本語.
- **Runs offline & private** — after a model is downloaded, everything stays on your machine.

## 📦 Requirements

- **Python 3.9+** with Tkinter (included in the standard Windows installer)
- **[Ollama](https://ollama.com)** — runs the local translation models
- Python packages: `pip install -r requirements.txt`

## 🚀 Install & Run

```bash
# 1) Install Ollama from https://ollama.com and pull a model
ollama pull qwen2.5:7b

# 2) Install Python dependencies
pip install -r requirements.txt

# 3) Run
python srt_translator.py
```

Pick a model, add your `.srt` files, choose an output folder and the source/target languages,
then start the queue.

## 🧠 Recommended models

- `qwen2.5:7b` — balanced & fast
- `translategemma:4b` — translation specialist, light on VRAM
- `gemma2:9b` — natural phrasing for Western languages
- `qwen2.5:14b` — higher quality for long context / anime

## 📜 License

Licensed under the **Apache License 2.0** — see [LICENSE](LICENSE).

AI models are downloaded separately through Ollama and remain subject to their own licenses.

---

## 🇹🇷 Türkçe

**%100 yerel, çevrimdışı yapay zekâ altyazı çevirmeni.** `.srt` altyazı dosyalarını kendi
bilgisayarınızda, yerel [Ollama](https://ollama.com) modelleriyle onlarca dil arasında çevirin.
API anahtarı yok, bulut yok, karakter sınırı yok.

> Bu, **Ücretsiz Sürüm**ün kaynak kodudur: **SRT altyazı çevirisi**. Video/ses çevirisi, canlı web
> çevirisi ve manga/webtoon OCR PRO sürümün parçasıdır ve burada **yer almaz**.

**Özellikler:** Toplu SRT çevirisi (bağlam korumalı, satır atlamasız); tüm yerel Ollama metin
modelleri; zaman kodu, konum, italik ve diyalog satırlarını korur; akıllı karakter kodlaması
tanıma (Türkçe cp1254 dahil); uygulama içi model indirici; son kullanılan arayüz dilini hatırlar;
çok dilli arayüz (TR/EN/JP); çevrimdışı ve gizli çalışma.

**Gereksinimler:** Python 3.9+ (Tkinter ile), Ollama, `pip install -r requirements.txt`.

**Çalıştırma:** `python srt_translator.py`

**Lisans:** Apache-2.0.
