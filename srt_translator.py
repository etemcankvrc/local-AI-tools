import os, sys, re, threading, time, json, subprocess, ctypes, socket, shutil, tempfile, atexit, codecs
import requests
from requests.adapters import HTTPAdapter

APP_NAME = "AI Local Translator"
APP_VERSION = "1.0.7"

for _k in list(os.environ.keys()):
    if _k.upper().startswith(("_PYI", "_MEI", "PYINSTALLER")):
        os.environ.pop(_k, None)


TEMP_DIR = tempfile.mkdtemp(prefix="ai_local_tr_")
ACTIVE_HOST = "http://localhost:11434"
APP_DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share"), "AI_Local_Translator")
SETTINGS_FILE = os.path.join(APP_DATA_DIR, "settings.json")

def load_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def save_settings(**values):
    try:
        os.makedirs(APP_DATA_DIR, exist_ok=True)
        data = load_settings()
        data.update(values)
        tmp_path = SETTINGS_FILE + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, SETTINGS_FILE)
    except Exception:
        pass

def unload_all_ollama_models(ollama_base_url=None, fast_exit=False):
    base_u = (ollama_base_url or ACTIVE_HOST).rstrip("/")
    t_out = 1.2 if fast_exit else 3.0
    try:
        r = requests.get(f"{base_u}/api/ps", timeout=t_out)
        if r.status_code == 200:
            for m in r.json().get("models", []):
                m_name = m.get("name")
                if m_name:
                    try:
                        requests.post(f"{base_u}/api/generate", json={"model": m_name, "keep_alive": 0}, timeout=t_out)
                    except:
                        pass
    except:
        pass
    if fast_exit and os.name == "nt" and ("localhost" in base_u or "127.0.0.1" in base_u):
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            subprocess.run(["taskkill", "/F", "/IM", "ollama_llama_server.exe", "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.5, startupinfo=si)
        except:
            pass

_CLEANUP_DONE = False

def cleanup_on_exit():
    global _CLEANUP_DONE
    if _CLEANUP_DONE:
        return
    _CLEANUP_DONE = True
    try:
        unload_all_ollama_models(ACTIVE_HOST, fast_exit=True)
    except:
        pass
    try:
        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
    except:
        pass

atexit.register(cleanup_on_exit)

SHUTDOWN_TIMER_ACTIVE = False

def cancel_pc_shutdown():
    global SHUTDOWN_TIMER_ACTIVE
    SHUTDOWN_TIMER_ACTIVE = False
    if os.name == "nt":
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            subprocess.Popen(["shutdown", "/a"], startupinfo=si, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except:
            pass
    else:
        try:
            subprocess.Popen(["shutdown", "-c"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except:
            pass

def trigger_pc_shutdown_with_cancel(parent_win, chk_var, ui_lang="English"):
    global SHUTDOWN_TIMER_ACTIVE
    if not chk_var.get():
        return
    SHUTDOWN_TIMER_ACTIVE = True
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        subprocess.Popen(["shutdown", "/s", "/t", "60"], startupinfo=si)
    else:
        subprocess.Popen(["shutdown", "-h", "+1"])

    def _show_cancel_dlg():
        if not parent_win.winfo_exists():
            return
        dlg = tk.Toplevel(parent_win)
        dlg.title("⚠️ Shutdown Scheduled" if ui_lang != "Türkçe" else "⚠️ Bilgisayar Kapatılıyor")
        dlg.geometry("440x190")
        dlg.configure(bg="#181818")
        dlg.attributes("-topmost", True)
        dlg.resizable(False, False)

        msg = (
            "🔌 İşlem tamamlandı! Bilgisayar 60 saniye içinde kapanacak.\nİptal etmek için aşağıdaki butona basın veya kutucuğu kaldırın."
            if ui_lang == "Türkçe" else
            "🔌 Process finished! PC will shut down in 60 seconds.\nClick the button below or uncheck the box to cancel."
        )
        tk.Label(dlg, text=msg, bg="#181818", fg="#ffb74d", font=("Segoe UI", 10, "bold"), justify="center", pady=16).pack(fill="x", padx=12)

        def _do_abort():
            chk_var.set(False)
            cancel_pc_shutdown()
            if dlg.winfo_exists():
                dlg.destroy()

        btn_txt = "❌ KAPATMAYI İPTAL ET (DURDUR)" if ui_lang == "Türkçe" else "❌ CANCEL SHUTDOWN NOW"
        tk.Button(dlg, text=btn_txt, bg="#c62828", fg="white", font=("Segoe UI", 11, "bold"), relief="flat", cursor="hand2", command=_do_abort).pack(fill="x", padx=24, pady=8, ipady=8)

        def _poll_chk():
            if not dlg.winfo_exists():
                return
            if not chk_var.get() or not SHUTDOWN_TIMER_ACTIVE:
                cancel_pc_shutdown()
                dlg.destroy()
                return
            dlg.after(400, _poll_chk)

        dlg.protocol("WM_DELETE_WINDOW", _do_abort)
        dlg.after(400, _poll_chk)

    parent_win.after(0, _show_cancel_dlg)


def create_http_session():
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"})
    adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=2)
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    return s

HTTP = create_http_session()


def sanitize_filename(name, max_len=85):
    cleaned = re.sub(r'[\x00-\x1f\\/*?:"<>|]+', "_", str(name or "subtitle"))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ._")
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].strip(" ._")
    return cleaned if cleaned else "subtitle"


def _decode_text_bytes_smart(raw_bytes):
    if raw_bytes.startswith(codecs.BOM_UTF8):
        return raw_bytes[len(codecs.BOM_UTF8):].decode("utf-8", errors="replace")
    if raw_bytes.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return raw_bytes.decode("utf-32", errors="replace")
    if raw_bytes.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw_bytes.decode("utf-16", errors="replace")
    sample = raw_bytes[:4096]
    if len(sample) >= 8:
        half = len(sample) / 2.0
        even_nul = sample[0::2].count(0)
        odd_nul = sample[1::2].count(0)
        if odd_nul > half * 0.3 and even_nul < half * 0.05:
            return raw_bytes.decode("utf-16-le", errors="replace")
        if even_nul > half * 0.3 and odd_nul < half * 0.05:
            return raw_bytes.decode("utf-16-be", errors="replace")
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        pass
    enc = None
    try:
        from charset_normalizer import from_bytes
        best = from_bytes(raw_bytes).best()
        if best is not None:
            enc = (best.encoding or "").lower().replace("-", "_")
    except Exception:
        enc = None
    turkish_specific = any(b in raw_bytes for b in (b"\xd0", b"\xdd", b"\xde", b"\xf0", b"\xfd", b"\xfe"))
    latin_family = {"", "cp1252", "latin_1", "iso8859_1", "iso8859_15", "iso8859_9", "cp1254", "cp1250", "iso8859_2", "mac_roman", "cp850", "cp437", "ascii"}
    if not enc or (enc in latin_family and turkish_specific):
        enc = "cp1254"
    for cand in (enc, "cp1254", "cp1252"):
        try:
            return raw_bytes.decode(cand)
        except Exception:
            continue
    return raw_bytes.decode("latin-1", errors="replace")

def read_srt_file_smart(file_path):
    with open(file_path, "rb") as f:
        raw_bytes = f.read()
    txt = _decode_text_bytes_smart(raw_bytes)
    return txt.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿").replace("\x00", "")

try:
    from PIL import Image, ImageTk
    PIL_OK = True
except ImportError:
    PIL_OK = False


import tkinter as tk
from tkinter import filedialog, messagebox, ttk

class WinTaskbarProgress:
    TBPF_NOPROGRESS = 0x0
    TBPF_NORMAL = 0x2
    def __init__(self):
        self.ptr = ctypes.c_void_p()
        self.ok = False
        if os.name != "nt":
            return
        try:
            ole32 = ctypes.windll.ole32
            ole32.CoInitialize(None)
            class GUID(ctypes.Structure):
                _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]
            clsid = GUID(0x56FDF344, 0xFD6D, 0x11D0, (ctypes.c_ubyte * 8)(0x95, 0x8A, 0x00, 0x60, 0x97, 0xC9, 0xA0, 0x90))
            iid = GUID(0xEA1AFB91, 0x9E28, 0x4B86, (ctypes.c_ubyte * 8)(0x90, 0xE9, 0x9E, 0x9F, 0x8A, 0x5E, 0xEF, 0xAF))
            if ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(self.ptr)) == 0 and self.ptr.value:
                vtable = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
                ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[3])(self.ptr)
                self.ok = True
        except:
            self.ok = False

    def _get_top_hwnd(self, w):
        try:
            hwnd = w if isinstance(w, int) else int(w.winfo_id())
            p = ctypes.windll.user32.GetParent(hwnd)
            return p if p else hwnd
        except:
            return 0

    def set_progress(self, w, cur, tot=100, state=2):
        if not self.ok or not self.ptr.value:
            return
        try:
            hwnd = self._get_top_hwnd(w)
            if not hwnd:
                return
            vt = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)(vt[10])(self.ptr, ctypes.c_void_p(hwnd), state)
            if state != self.TBPF_NOPROGRESS:
                ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulonglong, ctypes.c_ulonglong)(vt[9])(self.ptr, ctypes.c_void_p(hwnd), max(0, int(cur)), max(1, int(tot)))
        except:
            pass

    def clear(self, w):
        self.set_progress(w, 0, 100, self.TBPF_NOPROGRESS)

TASKBAR = WinTaskbarProgress()

URL = f"{ACTIVE_HOST}/api/chat"
T_URL = f"{ACTIVE_HOST}/api/tags"
P_URL = f"{ACTIVE_HOST}/api/pull"
D_URL = f"{ACTIVE_HOST}/api/delete"
LAN_LOCK = threading.Lock()
MODEL_CACHE = {"models": [], "ts": 0.0, "checked": False}

def set_active_ollama_host(host_url):
    global ACTIVE_HOST, URL, T_URL, P_URL, D_URL
    ACTIVE_HOST = host_url.rstrip("/")
    URL = f"{ACTIVE_HOST}/api/chat"
    T_URL = f"{ACTIVE_HOST}/api/tags"
    P_URL = f"{ACTIVE_HOST}/api/pull"
    D_URL = f"{ACTIVE_HOST}/api/delete"

def _probe_ollama_ip(ip_str, timeout_sec=0.6):
    try:
        with socket.create_connection((ip_str, 11434), timeout=0.35):
            pass
        r = requests.get(f"http://{ip_str}:11434/api/tags", timeout=timeout_sec)
        if r.status_code == 200:
            models = [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
            return (ip_str, models)
    except:
        pass
    return None

def _is_private_lan_ip(ip):
    try:
        a, b, _c, _d = [int(x) for x in ip.split(".")]
    except Exception:
        return False
    return a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)

def get_arp_neighbor_ips():
    ips = []
    try:
        si = None
        if os.name == "nt":
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        out = subprocess.check_output(["arp", "-a"], universal_newlines=True, timeout=1.5, startupinfo=si)
        for line in out.splitlines():
            if "dynamic" in line.lower() or "dinamik" in line.lower():
                m = re.search(r"(\d+\.\d+\.\d+\.\d+)", line)
                if m:
                    ip = m.group(1)
                    if _is_private_lan_ip(ip) and not ip.endswith((".255", ".1", ".0")):
                        ips.append(ip)
    except:
        pass
    return ips[:4]

def get_cached_models():
    return list(MODEL_CACHE["models"])

def get_installed_ollama_models(force_refresh=False):
    with LAN_LOCK:
        now = time.time()
        if not force_refresh and MODEL_CACHE["checked"] and (now - MODEL_CACHE["ts"] < 25.0):
            return list(MODEL_CACHE["models"])

        MODEL_CACHE["checked"] = True
        MODEL_CACHE["ts"] = now

        res_local = _probe_ollama_ip("127.0.0.1", 1.2)
        if res_local is not None:
            set_active_ollama_host("http://localhost:11434")
            MODEL_CACHE["models"] = res_local[1]
            return list(res_local[1])

        for ip in get_arp_neighbor_ips():
            out = _probe_ollama_ip(ip, 0.6)
            if out and out[1]:
                set_active_ollama_host(f"http://{out[0]}:11434")
                MODEL_CACHE["models"] = out[1]
                return list(out[1])

        return list(MODEL_CACHE["models"])

def wait_until_ollama_ready(abort_check=None, status_cb=None, max_wait_sec=90):
    start_t = time.time()
    tried_spawn = False
    while True:
        if abort_check and abort_check():
            return False
        try:
            r = requests.get(T_URL, timeout=2.5)
            if r.status_code == 200:
                return True
        except:
            pass
        if not tried_spawn and ("localhost" in ACTIVE_HOST or "127.0.0.1" in ACTIVE_HOST):
            tried_spawn = True
            try:
                ollama_bin = shutil.which("ollama") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")
                if ollama_bin and os.path.exists(ollama_bin):
                    si = subprocess.STARTUPINFO() if os.name == "nt" else None
                    if si:
                        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    cflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                    subprocess.Popen([ollama_bin, "serve"], startupinfo=si, creationflags=cflags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except:
                pass
        if status_cb:
            try:
                status_cb("⏳ Ollama yanıt bekleniyor / yeniden bağlanılıyor...")
            except:
                pass
        if time.time() - start_t > max_wait_sec:
            return False
        time.sleep(2.0)

_MODEL_CAPS_CACHE = {}
_MODEL_CAPS_LOCK = threading.Lock()
_VISION_NAME_HINTS = ("vision", "-vl", "vl:", "llava", "bakllava", "minicpm-v", "moondream", "gemma3:", "gemma3n", "gemma4",
                      "translategemma", "qwen2.5vl", "qwen3-vl", "mistral-small3", "llama4", "pixtral", "granite3.2-vision")

class OllamaError(Exception):
    pass

class OllamaModelMissing(OllamaError):
    pass

def get_model_capabilities(model, session=None, timeout=6.0):
    key = (ACTIVE_HOST, model)
    with _MODEL_CAPS_LOCK:
        if key in _MODEL_CAPS_CACHE:
            return _MODEL_CAPS_CACHE[key]
    caps = None
    try:
        r = (session or HTTP).post(f"{ACTIVE_HOST}/api/show", json={"model": model, "name": model}, timeout=timeout)
        if r.status_code == 200:
            caps = [str(c).lower() for c in (r.json().get("capabilities") or [])]
    except Exception:
        caps = None
    if caps is not None:
        with _MODEL_CAPS_LOCK:
            _MODEL_CAPS_CACHE[key] = caps
    return caps

def is_vision_model_name(model):
    m = str(model or "").lower()
    if m.startswith(("gemma3:1b", "gemma3:270m")):
        return False
    return any(h in m for h in _VISION_NAME_HINTS)


def model_supports_thinking(model, session=None):
    caps = get_model_capabilities(model, session)
    return bool(caps) and "thinking" in caps

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)

def strip_reasoning(text):
    if not text:
        return ""
    t = _THINK_BLOCK_RE.sub("", str(text))
    t = re.sub(r"<think>.*\Z", "", t, flags=re.DOTALL | re.IGNORECASE)
    if re.search(r"</think>", t, flags=re.IGNORECASE):
        t = re.split(r"</think>", t, flags=re.IGNORECASE)[-1]
    t = re.sub(r"<\|channel\|?>.*?<\|?channel\|>", "", t, flags=re.DOTALL)
    return t.strip()

def ollama_chat(model, messages, session=None, options=None, timeout=180, keep_alive="30m", disable_thinking=True):
    sess = session or HTTP
    payload = {"model": model, "messages": messages, "stream": False, "keep_alive": keep_alive}
    if options:
        payload["options"] = options
    if disable_thinking and model_supports_thinking(model, sess):
        payload["think"] = False
    for attempt in range(3):
        r = sess.post(URL, json=payload, timeout=timeout)
        if r.status_code == 400 and "think" in payload and "think" in (r.text or "").lower():
            payload.pop("think", None)
            with _MODEL_CAPS_LOCK:
                old = _MODEL_CAPS_CACHE.get((ACTIVE_HOST, model)) or []
                _MODEL_CAPS_CACHE[(ACTIVE_HOST, model)] = [c for c in old if c != "thinking"]
            continue
        if r.status_code != 200:
            try:
                err = str(r.json().get("error", ""))
            except Exception:
                err = (r.text or "")[:240]
            if r.status_code == 404 or "not found" in err.lower():
                raise OllamaModelMissing(f"'{model}': {err}")
            raise OllamaError(f"HTTP {r.status_code}: {err}")
        data = r.json()
        content = strip_reasoning((data.get("message") or {}).get("content") or "")
        if not content and "think" in payload and attempt == 0:
            payload.pop("think", None)
            continue
        return content
    return ""

def ollama_preload(model, session=None, timeout=420):
    try:
        (session or HTTP).post(f"{ACTIVE_HOST}/api/generate", json={"model": model, "keep_alive": "30m"}, timeout=timeout)
        return True
    except Exception:
        return False

L = {
    "Auto": ("Auto", "auto"),
    "Turkish": ("Turkish", "tr"),
    "English": ("English", "en"),
    "German": ("German", "de"),
    "French": ("French", "fr"),
    "Japanese": ("Japanese", "ja"),
    "Korean": ("Korean", "ko"),
    "Chinese": ("Chinese", "zh"),
    "Spanish": ("Spanish", "es"),
    "Russian": ("Russian", "ru")
}

MODEL_CATALOG = [
    ("translategemma:12b", "~8.1 GB", "Gemma ToU", True, ("srt",),
     "🌍 Google Çeviri Uzmanı - 55 Dilde En Doğal Çeviri",
     "🌍 Google Translation Specialist - Most Natural in 55 Languages"),
    ("translategemma:4b", "~3.3 GB", "Gemma ToU", True, ("srt",),
     "⚡ Hafif Çeviri Uzmanı - Düşük VRAM'de Hızlı ve Doğal",
     "⚡ Light Translation Specialist - Fast & Natural on Low VRAM"),
    ("translategemma:27b", "~17 GB", "Gemma ToU", True, ("srt",),
     "👑 Stüdyo Çeviri - 55 Dilde En Yüksek Kalite",
     "👑 Studio Translation - Top Quality in 55 Langs"),
    ("qwen2.5:14b", "~9.0 GB", "Apache-2.0", False, ("srt",),
     "🏆 Kusursuz SRT & Anime - Uzun Cümle ve Bağlam Korumalı",
     "🏆 Flawless SRT & Anime - Best Context Preservation"),
    ("qwen2.5:32b", "~20 GB", "Apache-2.0", False, ("srt",),
     "👑 Stüdyo Kalitesi - Profesyonel Dizi, Anime ve Film",
     "👑 Studio Grade - Pro Series, Anime & Film"),
    ("qwen2.5:7b", "~4.7 GB", "Apache-2.0", False, ("srt",),
     "⚡ Dengeli & Hızlı - Doğal ve Seri Çeviri",
     "⚡ Balanced & Fast - Natural & Rapid Translation"),
    ("qwen3:8b", "~5.2 GB", "Apache-2.0", False, ("srt",),
     "🧠 Yeni Nesil Çok Dilli - 100+ Dil (Düşünme Kapalı Hızlı Mod)",
     "🧠 Next-Gen Multilingual - 100+ Langs (Fast, Thinking Off)"),
    ("qwen3:4b", "~2.5 GB", "Apache-2.0", False, ("srt",),
     "🪶 Hafif & Hızlı - Zayıf Donanımda Toplu Çeviri",
     "🪶 Light & Fast - Batch Translation on Low-End PCs"),
    ("qwen3:14b", "~9.3 GB", "Apache-2.0", False, ("srt",),
     "🎯 İleri Çok Dilli - Karmaşık Metin ve Diyaloglar",
     "🎯 Advanced Multilingual - Complex Text & Dialogue"),
    ("gemma2:9b", "~5.4 GB", "Gemma ToU", False, ("srt",),
     "🎭 Sinematik - Batı Dillerinden En Doğal Cümle Akışı",
     "🎭 Cinematic - Most Natural Western-Language Flow"),
    ("gemma2:27b", "~16 GB", "Gemma ToU", False, ("srt",),
     "🏛️ Edebiyat & Belgesel Pro - Uzun Cümlelerde Akıcılık",
     "🏛️ Literature & Docs Pro - Fluent Long Sentences"),
    ("gemma4:12b", "~8 GB", "Apache-2.0", True, ("srt",),
     "💎 Gemma 4 - Çok Dilli, Yüksek Kalite",
     "💎 Gemma 4 - Multilingual, High Quality"),
    ("gemma4:26b", "~18 GB", "Apache-2.0", True, ("srt",),
     "🚀 Gemma 4 MoE - Büyük Model Kalitesi, Hızlı Çıkarım",
     "🚀 Gemma 4 MoE - Big-Model Quality, Fast Inference"),
    ("mistral-nemo:12b", "~7.1 GB", "Apache-2.0", False, ("srt",),
     "🧭 Uzun Bağlam - Karakter İsimlerini Unutmayan Model",
     "🧭 Long Context - Remembers Names & Plot"),
    ("phi4:14b", "~9.1 GB", "MIT", False, ("srt",),
     "🔬 Bilim & Teknik - Terimleri Doğru Çeviren Model",
     "🔬 Science & Tech - Accurate Terminology"),
    ("llama3.1:8b", "~4.9 GB", "Llama 3.1 License", False, ("srt",),
     "🛠️ Batı Dilleri - YouTube, Podcast ve Forumlar",
     "🛠️ Western Langs - YouTube, Podcasts & Forums"),
    ("mistral:7b", "~4.1 GB", "Apache-2.0", False, ("srt",),
     "🚀 Seri Batı Dilleri - Maksimum Hız",
     "🚀 Rapid Western Langs - Max Speed"),
    ("deepseek-r1:8b", "~5.2 GB", "MIT", False, ("srt",),
     "🧠 Analitik - Karmaşık Konular (Düşünme Kapalı)",
     "🧠 Analytical - Complex Topics (Thinking Off)"),
    ("deepseek-r1:14b", "~9.0 GB", "MIT", False, ("srt",),
     "🧠 Derin Bağlam - Teknik ve Felsefi Metinler",
     "🧠 Deep Context - Technical & Philosophical"),
]

NON_COMMERCIAL_MODELS = {
    "aya-expanse": "CC-BY-NC-4.0",
    "aya": "CC-BY-NC-4.0",
    "command-r": "CC-BY-NC-4.0",
    "command-r7b": "CC-BY-NC-4.0",
    "c4ai-command-r": "CC-BY-NC-4.0",
    "qwen2.5:3b": "Qwen Research License",
    "qwen2.5vl:3b": "Qwen Research License",
    "minicpm-v": "MiniCPM Model License",
    "llava": "LLaVA (non-commercial data)",
    "llava-llama3": "LLaVA (non-commercial data)",
    "llava-phi3": "LLaVA (non-commercial data)",
    "bakllava": "LLaVA (non-commercial data)",
}

def model_license_warning(model_code):
    m = str(model_code or "").strip().lower()
    base = m.split(":")[0]
    for key, lic in NON_COMMERCIAL_MODELS.items():
        if ":" in key:
            if m == key or m.startswith(key + "-"):
                return lic
        elif base == key:
            return lic
    return None


_GROUP_HEADERS = {
    "srt": {
        "Türkçe": ["|--- PROFESYONEL DİZİ / FİLM / ANİME SRT ÇEVİRİ MODELLERİ ---|"],
        "English": ["|--- PRO SERIES / MOVIE / ANIME SRT SUBTITLE MODELS ---|"],
    },
    "manage": {
        "Türkçe": ["|--- METİN VE ALTYAZI MODELLERİ (İNDİR / SİL) ---|"],
        "English": ["|--- TEXT & SUBTITLE MODELS (DOWNLOAD / DELETE) ---|"],
    },
}

def _catalog_entry_text(entry, lang_key, with_size):
    code, size, lic, _vis, _groups, d_tr, d_en = entry
    desc = d_tr if lang_key == "Türkçe" else d_en
    if with_size:
        return f"{code} (📦 {size} | {desc} | 📜 {lic})"
    return f"{code} ({desc} | 📜 {lic})"

def _build_model_lists():
    srt, manage = {}, {}
    for lang_key in ("Türkçe", "English"):
        srt[lang_key] = _GROUP_HEADERS["srt"][lang_key] + [_catalog_entry_text(e, lang_key, False) for e in MODEL_CATALOG]
        manage[lang_key] = _GROUP_HEADERS["manage"][lang_key] + [_catalog_entry_text(e, lang_key, True) for e in MODEL_CATALOG]
    return srt, manage

MODELS_SRT, MODELS_MANAGE = _build_model_lists()

def _build_desc_map(lang):
    lang_key = "Türkçe" if lang == "Türkçe" else "English"
    exact_map, base_map = {}, {}
    for src_dct in (MODELS_MANAGE, MODELS_SRT):
        for entry in src_dct.get(lang_key, []):
            if entry.startswith("|"):
                continue
            parts = entry.split(" ", 1)
            if len(parts) == 2:
                code, desc = parts[0], parts[1]
                exact_map.setdefault(code, desc)
                base_map.setdefault(code.split(":")[0], desc)
    return exact_map, base_map

LATEST_ALIASES = {
    "qwen2.5": "7b", "qwen3": "8b", "gemma2": "9b", "gemma4": "e4b", "translategemma": "4b",
    "llama3.1": "8b", "mistral": "7b", "mistral-nemo": "12b", "phi4": "14b", "deepseek-r1": "8b",
}

def _installed_alias_for(code, installed):
    base, _, tag = str(code).partition(":")
    if tag and f"{base}:latest" in installed and LATEST_ALIASES.get(base) == tag:
        return f"{base}:latest"
    return None

def get_loc_list(dct, lang, include_custom=True, allow_vision=False):
    lang_key = "Türkçe" if lang == "Türkçe" else "English"
    raw_list = list(dct.get(lang_key, dct["Türkçe"]))
    installed = get_cached_models()
    is_manage_list = (dct is MODELS_MANAGE)
    show_headers = is_manage_list

    exact_map, _base_map = _build_desc_map(lang)
    final_list = []
    covered_installed = set()

    for opt in raw_list:
        if opt.startswith("|"):
            if show_headers:
                final_list.append(opt)
            continue
        code, desc = opt.split(" ", 1)
        if code in installed:
            if code in covered_installed and not is_manage_list:
                continue
            prefix = "✅ " if is_manage_list else ""
            final_list.append(f"{code} {prefix}{desc}")
            covered_installed.add(code)
            continue
        alias = _installed_alias_for(code, installed)
        if alias and alias not in covered_installed:
            prefix = "✅ " if is_manage_list else ""
            final_list.append(f"{alias} {prefix}{desc}")
            covered_installed.add(alias)
        elif is_manage_list:
            final_list.append(opt)

    if include_custom:
        custom_lbl = "(✅ Yüklü Özel Model)" if lang == "Türkçe" else "(✅ Installed Custom Model)"
        for im in installed:
            if im in covered_installed:
                continue
            if not allow_vision and is_vision_model_name(im) and not im.startswith(("translategemma", "gemma4")):
                continue
            base = im.split(":")[0]
            desc = exact_map.get(im)
            if not desc and im.endswith(":latest") and base in LATEST_ALIASES:
                desc = exact_map.get(f"{base}:{LATEST_ALIASES[base]}")
            desc = desc or custom_lbl
            warn = model_license_warning(im)
            if warn:
                desc = f"{desc} ⚠️ {'Ticari kullanım kısıtlı' if lang == 'Türkçe' else 'Restricted commercial use'}: {warn}"
            final_list.append(f"{im} {desc}")

    if show_headers and not is_manage_list:
        cleaned = []
        for idx, opt in enumerate(final_list):
            if opt.startswith("|"):
                nxt = final_list[idx + 1] if idx + 1 < len(final_list) else None
                if nxt is None or nxt.startswith("|"):
                    continue
            cleaned.append(opt)
        final_list = cleaned

    if not final_list or all(o.startswith("|") for o in final_list):
        empty_msg = "⚠️ Kurulu model yok (6. Bölümden indirin)" if lang == "Türkçe" else "⚠️ No installed models (Download from Sec. 6)"
        return [empty_msg]
    return final_list

def resolve_installed_model_name(selected_code, installed_list=None):
    if installed_list is None:
        installed_list = get_cached_models()
    if selected_code in installed_list:
        return selected_code
    alias = _installed_alias_for(selected_code, installed_list)
    if alias:
        return alias
    if ":" not in selected_code and f"{selected_code}:latest" in installed_list:
        return f"{selected_code}:latest"
    return selected_code

def pick_best_installed_option(options_list, installed_names):
    for opt in options_list:
        if opt.startswith("|") or opt.startswith("⚠️"):
            continue
        code = opt.split(" ")[0]
        if code in installed_names:
            return opt
    for opt in options_list:
        if not opt.startswith("|"):
            return opt
    return options_list[0] if options_list else ""

UIT = {
    "English": [
        "1. Select SRT Files (Multi-Queue Supported)",
        "2. Output Folder",
        "3. Languages",
        "4. AI & Chunk Settings",
        "5. Style / Prompt",
        "6. Download / Delete Model (Size, Features & License)",
        "7. UI Language",
        "🚀 START TRANSLATION QUEUE",
        "Model:",
        "Source:",
        "Target:",
        "Select SRTs",
        "Select Folder",
        "System Logs",
        "Chunk:",
        "🔌 Shutdown PC When Done"
    ],
    "Türkçe": [
        "1. Hazır SRT Dosyaları Seçimi (Çoklu Kuyruk Destekli)",
        "2. Çıktı Klasörü Seçimi",
        "3. Çeviri Dilleri",
        "4. Yapay Zeka ve Parça Ayarları",
        "5. Çeviri Üslubu / Özel Talimat",
        "6. Model İndir / Sil (Boyut, Özellik & Lisans)",
        "7. Arayüz Dili",
        "🚀 ÇEVİRİ KUYRUĞUNU BAŞLAT",
        "Model:",
        "Kaynak:",
        "Hedef:",
        "Çoklu SRT Seç",
        "Klasör Seç",
        "Sistem Kayıtları (Log)",
        "Parça:",
        "🔌 İşlem Bittiğinde Bilgisayarı Kapat"
    ],
    "日本語": [
        "1. SRTファイルを選択 (複数対応)",
        "2. 出力フォルダ",
        "3. 翻訳言語",
        "4. AIとチャンク設定",
        "5. 翻訳スタイル",
        "6. モデルの管理 (サイズ情報)",
        "7. UI言語",
        "🚀 翻訳キューを開始",
        "モデル:",
        "元の言語:",
        "対象言語:",
        "SRT選択",
        "フォルダ選択",
        "システムログ",
        "チャンク:",
        "🔌 完了後にPCをシャットダウン"
    ]
}


EXTRA_UI = {
    "Türkçe": {
        "stop": "⏹ DURDUR",
        "stopping": "⏳ Durduruluyor...",
        "licenses": "📜 Lisanslar",
        "lic_title": "Lisans Uyarısı",
        "lic_warn": "'{m}' modelinin lisansı ({lic}) ticari kullanımı kısıtlar.\n\nBu modeli ücretli ürününüzle birlikte önermeniz/dağıtmanız lisans ihlali olabilir. Yalnızca kişisel/ticari olmayan kullanım içindir.\n\nYine de indirilsin mi?",
        "no_model": "Lütfen geçerli ve kurulu bir model seçin.",
        "model_missing": "Seçilen model Ollama'da bulunamadı: {m}\nModeli 6. bölümden indirin.",
        "notices_missing": "THIRD_PARTY_NOTICES.txt dosyası uygulama klasöründe bulunamadı.",
        "gpu_install_frozen": "GPU kütüphaneleri paketlenmiş sürümde otomatik kurulamaz.\nLütfen NVIDIA sürücünüzü güncelleyin ve uygulamanın GPU paketini kullanın.",
        "gpu_installing": "⏳ GPU kütüphaneleri arka planda kuruluyor (birkaç dakika sürebilir)...",
        "gpu_install_done": "✅ GPU kütüphaneleri kuruldu.",
        "gpu_install_fail": "❌ GPU kütüphaneleri kurulamadı: {e}",
    },
    "English": {
        "stop": "⏹ STOP",
        "stopping": "⏳ Stopping...",
        "licenses": "📜 Licenses",
        "lic_title": "License Warning",
        "lic_warn": "The license of '{m}' ({lic}) restricts commercial use.\n\nOffering/distributing it with your paid product may violate its license. It is for personal / non-commercial use only.\n\nDownload anyway?",
        "no_model": "Please select a valid installed model.",
        "model_missing": "The selected model was not found in Ollama: {m}\nDownload it from section 6.",
        "notices_missing": "THIRD_PARTY_NOTICES.txt was not found in the application folder.",
        "gpu_install_frozen": "GPU libraries cannot be installed automatically in the packaged build.\nPlease update your NVIDIA driver and use the GPU package of the app.",
        "gpu_installing": "⏳ Installing GPU libraries in the background (may take a few minutes)...",
        "gpu_install_done": "✅ GPU libraries installed.",
        "gpu_install_fail": "❌ GPU libraries could not be installed: {e}",
    },
}

def xui(lang, key, **fmt):
    tbl = EXTRA_UI.get(lang) or EXTRA_UI["English"]
    txt = tbl.get(key) or EXTRA_UI["English"].get(key, key)
    return txt.format(**fmt) if fmt else txt

def find_notices_file():
    names = ("THIRD_PARTY_NOTICES.txt", "THIRD_PARTY_NOTICES.md")
    dirs = []
    if getattr(sys, 'frozen', False):
        dirs += [os.path.dirname(sys.executable), getattr(sys, '_MEIPASS', "")]
    try:
        dirs.append(os.path.dirname(os.path.abspath(__file__)))
    except Exception:
        pass
    dirs.append(os.getcwd())
    for d in dirs:
        for n in names:
            p = os.path.join(d, n) if d else ""
            if p and os.path.isfile(p):
                return p
    return None

def open_path_with_os(path):
    try:
        if os.name == "nt":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True
    except Exception:
        return False

BG, FRM, TXT, LBL, BTN = "#121212", "#1e1e1e", "#ffffff", "#cccccc", "#333333"

def set_dark(rt):
    s = ttk.Style(rt)
    s.theme_use("clam")
    s.configure("TFrame", background=BG)
    s.configure("TLabelframe", background=BG, foreground=TXT)
    s.configure("TLabelframe.Label", background=BG, foreground=TXT, font=("Segoe UI", 10, "bold"))
    s.configure("TLabel", background=BG, foreground=LBL)
    s.configure("TRadiobutton", background=BG, foreground=LBL)
    s.configure("TCheckbutton", background=BG, foreground=LBL)
    s.configure("TButton", background=BTN, foreground=TXT, font=("Segoe UI", 9))
    s.map("TButton", background=[("active", "#555555")])
    rt.configure(bg=BG)

def get_icon_path():
    candidates = [
        os.path.join(os.getcwd(), "simge.ico"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "simge.ico")
    ]
    if getattr(sys, 'frozen', False):
        candidates.insert(0, os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(sys.executable)), "simge.ico"))
        candidates.insert(1, os.path.join(os.path.dirname(sys.executable), "simge.ico"))
    for p in candidates:
        if os.path.exists(p):
            return p
    return None

def set_icon(win):
    try:
        ic = get_icon_path()
        if ic:
            win.iconbitmap(ic)
    except:
        pass

def load_header_icon_photo(size=(28, 28)):
    if not PIL_OK:
        return None
    try:
        ic = get_icon_path()
        if ic and os.path.exists(ic):
            im = Image.open(ic).convert("RGBA").resize(size, Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(im)
    except:
        pass
    return None

def format_srt_time(sec):
    total_ms = max(0, int(round(float(sec) * 1000.0)))
    h, rem = divmod(total_ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def parse_srt_time_to_sec(t_str):
    try:
        t_str = t_str.strip().replace(".", ",")
        hms, ms = t_str.split(",")
        h, m, s = hms.split(":")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms[:3].ljust(3, "0")) / 1000.0
    except:
        return None

def clamp_srt_timestamp_line(ts_line, text_content):
    if "-->" not in ts_line:
        return ts_line
    parts = ts_line.split("-->")
    if len(parts) != 2:
        return ts_line
    st = parse_srt_time_to_sec(parts[0])
    en = parse_srt_time_to_sec(parts[1])
    if st is None or en is None or en <= st:
        return ts_line
    char_len = len(re.sub(r"\s+", " ", text_content.strip()))
    max_allowed = min(8.0, max(2.6, 1.6 + char_len * 0.11))
    if (en - st) > max_allowed:
        en = st + max_allowed
    return f"{format_srt_time(st)} --> {format_srt_time(en)}"


_TS_LINE_RE = re.compile(r"^\s*(\d{1,2}:\d{1,2}:\d{1,2}[,.:]\d{1,3})\s*-->\s*(\d{1,2}:\d{1,2}:\d{1,2}[,.:]\d{1,3})(.*)$")
_ASS_TAG_RE = re.compile(r"\{\\[^}]*\}")
_HTML_TAG_RE = re.compile(r"</?(?:font|i|b|u|s)\b[^>]*>", re.IGNORECASE)

def clean_subtitle_tags(txt_str):
    s = _ASS_TAG_RE.sub("", str(txt_str or ""))
    s = _HTML_TAG_RE.sub("", s)
    return s.strip()

def normalize_srt_timestamp_line(ts_line):
    m = _TS_LINE_RE.match(ts_line or "")
    if not m:
        return (ts_line or "").strip()
    def _fix(t):
        t = t.strip()
        parts = re.split(r"[:,.]", t)
        if len(parts) != 4:
            return t
        h, mi, s, ms = parts
        return f"{int(h):02d}:{int(mi):02d}:{int(s):02d},{ms[:3].ljust(3, '0')}"
    tail = (m.group(3) or "").strip()
    return f"{_fix(m.group(1))} --> {_fix(m.group(2))}" + (f" {tail}" if tail else "")

def _extract_subtitle_style(raw_txt):
    raw = str(raw_txt or "").strip()
    m = re.match(r"^\s*(\{\\an\d\})", raw)
    pos_tag = m.group(1) if m else ""
    body = _ASS_TAG_RE.sub("", raw).strip()
    italic = bool(re.match(r"^<i>", body, re.I) and re.search(r"</i>$", body, re.I) and body.lower().count("<i>") == 1)
    lines = [ln for ln in clean_subtitle_tags(raw).split("\n") if ln.strip()]
    dialogue = len(lines) >= 2 and all(ln.lstrip().startswith(("-", "–", "—")) for ln in lines)
    return {"pos": pos_tag, "italic": italic, "lines": max(1, len(lines)), "dialogue": dialogue}

def parse_srt_blocks(raw_srt, clamp=False):
    norm_srt = str(raw_srt or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    lines = norm_srt.split("\n")
    ts_idx = [k for k, ln in enumerate(lines) if _TS_LINE_RE.match(ln)]
    parsed = []
    seq = 1
    for j, k in enumerate(ts_idx):
        end = ts_idx[j + 1] if j + 1 < len(ts_idx) else len(lines)
        if j + 1 < len(ts_idx):
            p = end - 1
            while p > k and not lines[p].strip():
                p -= 1
            if p > k and lines[p].strip().isdigit():
                prev_blank = (p - 1 <= k) or not lines[p - 1].strip()
                cur_num = lines[k - 1].strip() if k > 0 else ""
                expected = cur_num.isdigit() and int(lines[p].strip()) == int(cur_num) + 1
                if prev_blank or expected:
                    end = p
        text_lines = [ln.strip() for ln in lines[k + 1:end] if ln.strip()]
        if not text_lines:
            continue
        raw_text = "\n".join(text_lines)
        txt_content = clean_subtitle_tags(raw_text)
        if not txt_content:
            continue
        ts_line = normalize_srt_timestamp_line(lines[k])
        if clamp:
            ts_line = clamp_srt_timestamp_line(ts_line, txt_content)
        parsed.append((seq, ts_line, txt_content, _extract_subtitle_style(raw_text)))
        seq += 1
    return parsed

def _has_translatable_letters(text_str):
    return bool(re.search(r"[^\W\d_]", str(text_str or ""), flags=re.UNICODE))

def _norm_cmp(s):
    return re.sub(r"\s+", " ", str(s or "").strip()).lower()

def _is_line_untranslated(orig_txt, cand_txt, src_lang=None, tgt_lang=None):
    if not cand_txt or not str(cand_txt).strip():
        return True
    if src_lang and tgt_lang and src_lang == tgt_lang:
        return False
    o_clean, c_clean = _norm_cmp(orig_txt), _norm_cmp(cand_txt)
    return o_clean == c_clean and len(o_clean) > 3 and _has_translatable_letters(o_clean)

_LABEL_LINE_RE = re.compile(r"^\s*(?:sure|of course|here(?:'s| is| are)|translation|translated text|çeviri|tercüme|türkçe(?: çeviri)?|output)\b[^\n:]{0,60}:\s*$", re.IGNORECASE)
_NOTE_LINE_RE = re.compile(r"^\s*\(?\s*(?:note|not|explanation|açıklama|t/n|tn|translator'?s? note|çevirmen notu)\b", re.IGNORECASE)

def clean_model_output(text, single_line=True):
    t = strip_reasoning(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t, flags=re.DOTALL)
    t = re.sub(r"^\s*(?:translation|çeviri|tercüme)\s*[:：]\s*", "", t, flags=re.IGNORECASE)
    out_lines = []
    for ln in t.split("\n"):
        s = ln.strip()
        if not s or _LABEL_LINE_RE.match(s) or _NOTE_LINE_RE.match(s):
            continue
        s = re.sub(r"^\s*(?:\[\d{1,4}\]|<<<\d{1,4}>>>|\(\d{1,4}\))\s*", "", s)
        out_lines.append(s)
    if single_line:
        t = " ".join(out_lines)
    else:
        t = "\n".join(out_lines)
    t = t.strip().strip('"\'«»“”„`').strip()
    return t

_NUM_LINE_RE = re.compile(r"^\s*(?:\[|\(|<<<|【)?\s*(\d{1,4})\s*(?:\]|\)|>>>|】|\.|:|：|-)\s*(.*)$")

def _parse_numbered_response(resp_text, count, global_offset=None):
    got = {}
    unnumbered = []
    for line in str(resp_text or "").split("\n"):
        s = line.strip()
        if not s:
            continue
        m = _NUM_LINE_RE.match(s)
        if m:
            k = int(m.group(1))
            val = clean_model_output(m.group(2))
            if not val:
                continue
            if 1 <= k <= count:
                got.setdefault(k, val)
            elif global_offset and 1 <= (k - global_offset) <= count:
                got.setdefault(k - global_offset, val)
        elif not _LABEL_LINE_RE.match(s):
            unnumbered.append(clean_model_output(s))
    if not got and len(unnumbered) == count:
        got = {i: v for i, v in enumerate(unnumbered, 1) if v}
    return got

def _lang_code_for(name, default="auto"):
    try:
        return L[name][1]
    except Exception:
        return default

def _translategemma_messages(model, text, src_lang, tgt_lang, custom_prompt="", numbered_count=0, images=None):
    s_name = src_lang if src_lang and src_lang != "Auto" else "multilingual (auto-detected)"
    s_code = _lang_code_for(src_lang) if src_lang and src_lang != "Auto" else "auto"
    t_code = _lang_code_for(tgt_lang, "en")
    extra = ""
    if numbered_count:
        extra += f" The text has {numbered_count} numbered lines; keep every [number] prefix exactly and output exactly one line per number."
    if custom_prompt:
        extra += f" Style: {custom_prompt}."
    what = "the text in the image" if images else f"the following {s_name} text"
    content = (f"You are a professional {s_name} ({s_code}) to {tgt_lang} ({t_code}) translator. "
               f"Your goal is to accurately convey the meaning and nuances of the original {s_name} text "
               f"while adhering to {tgt_lang} grammar, vocabulary, and cultural sensitivities.{extra} "
               f"Produce only the {tgt_lang} translation, without any additional explanations or commentary. "
               f"Please translate {what} into {tgt_lang}:\n\n\n{text}")
    msg = {"role": "user", "content": content}
    if images:
        msg["images"] = images
    return [msg]

def _is_translategemma(model):
    return str(model or "").lower().startswith("translategemma")

def _batch_messages(model, payload_text, count, src_lang, tgt_lang, custom_prompt, purpose):
    if _is_translategemma(model):
        return _translategemma_messages(model, payload_text, src_lang, tgt_lang, custom_prompt, numbered_count=count)
    if src_lang == "Auto":
        lang_instruction = (f"The input lines may contain MULTIPLE different languages mixed together. "
                            f"Detect the language of EACH line individually and translate EVERY single line completely into {tgt_lang}.")
    else:
        lang_instruction = f"Translate every line from {src_lang} (and any mixed foreign phrases) completely into {tgt_lang}."
    role = {
        "subtitle": "You are a professional multilingual subtitle translator.",
    }.get(purpose, "You are a professional multilingual translator.")
    sys_prompt = (
        f"{role} {lang_instruction}\n"
        "CRITICAL RULES:\n"
        f"1. Keep the exact [1] to [{count}] prefix at the start of each line.\n"
        f"2. Translate EVERY line into {tgt_lang}. Never skip or merge lines.\n"
        "3. Output ONLY the translated lines with their [number] prefix."
    )
    if custom_prompt:
        sys_prompt += f"\n4. CONTEXT / STYLE INSTRUCTION: {custom_prompt}"
    return [{"role": "system", "content": sys_prompt}, {"role": "user", "content": payload_text}]

def _single_messages(model, text, src_lang, tgt_lang, custom_prompt, purpose, keep_lines):
    if _is_translategemma(model):
        return _translategemma_messages(model, text, src_lang, tgt_lang, custom_prompt)
    what = {"subtitle": "subtitle line"}.get(purpose, "text")
    src_part = f" from {src_lang}" if src_lang and src_lang != "Auto" else ""
    sys_s = (f"You are a professional translator. Translate the user's {what}{src_part} into natural {tgt_lang}. "
             + ("Keep the paragraph structure. " if keep_lines else f"Output ONLY the final {tgt_lang} translation on a single line ")
             + "without quotes, prefixes, notes or explanations.")
    if custom_prompt:
        sys_s += f" Style: {custom_prompt}"
    return [{"role": "system", "content": sys_s}, {"role": "user", "content": text}]

def translate_single_text(orig_txt, real_model, src_lang, tgt_lang, custom_prompt="", session=None, abort_check=None,
                          status_cb=None, purpose="subtitle", keep_lines=False, max_attempts=4):
    sess = session or HTTP
    if keep_lines:
        clean_in = clean_subtitle_tags(orig_txt).strip()
    else:
        clean_in = clean_subtitle_tags(orig_txt).replace("\n", " ").strip()
    if not _has_translatable_letters(clean_in):
        return clean_in
    messages = _single_messages(real_model, clean_in, src_lang, tgt_lang, custom_prompt, purpose, keep_lines)
    echo_count = 0
    last_ans = ""
    for retry in range(max_attempts):
        if abort_check and abort_check():
            return orig_txt
        try:
            ans = ollama_chat(real_model, messages, session=sess,
                              options={"temperature": min(0.4, 0.1 + retry * 0.08), "repeat_penalty": 1.1},
                              timeout=180)
            ans = clean_model_output(ans, single_line=not keep_lines)
            if ans:
                last_ans = ans
                if not _is_line_untranslated(clean_in, ans, src_lang, tgt_lang):
                    return ans
                echo_count += 1
                if echo_count >= 2:
                    return ans
        except OllamaModelMissing:
            raise
        except Exception:
            if abort_check and abort_check():
                return orig_txt
            wait_until_ollama_ready(abort_check=abort_check, status_cb=status_cb, max_wait_sec=45)
            time.sleep(1.0)
    return last_ans or orig_txt


def _estimate_tokens(text):
    s = str(text or "")
    wide = sum(1 for ch in s if ord(ch) > 0x2E80)
    return int((len(s) - wide) / 3.5) + wide + 4

def _split_by_token_budget(texts, budget=1400, max_items=100):
    groups, cur, cur_tok = [], [], 0
    for i, t in enumerate(texts):
        tk = _estimate_tokens(t)
        if cur and (cur_tok + tk > budget or len(cur) >= max_items):
            groups.append(cur)
            cur, cur_tok = [], 0
        cur.append(i)
        cur_tok += tk
    if cur:
        groups.append(cur)
    return groups

def translate_lines_batch(texts, real_model, src_lang, tgt_lang, custom_prompt="", session=None, abort_check=None,
                          status_cb=None, purpose="subtitle", max_attempts=6, single_fallback=True, global_offset=None):
    sess = session or HTTP
    n = len(texts)
    if n == 0:
        return []
    clean = [clean_subtitle_tags(t).replace("\n", " ").strip() for t in texts]
    results = [None] * n
    todo = [i for i in range(n) if _has_translatable_letters(clean[i])]
    for i in range(n):
        if i not in todo:
            results[i] = clean[i]

    for group in _split_by_token_budget([clean[i] for i in todo]):
        if abort_check and abort_check():
            break
        idxs = [todo[g] for g in group]
        if len(idxs) == 1 and single_fallback:
            continue
        payload = "\n".join(f"[{k}] {clean[i]}" for k, i in enumerate(idxs, 1))
        messages = _batch_messages(real_model, payload, len(idxs), src_lang, tgt_lang, custom_prompt, purpose)
        got = {}
        attempt = 0
        while attempt < max_attempts:
            if abort_check and abort_check():
                break
            attempt += 1
            try:
                resp = ollama_chat(real_model, messages, session=sess,
                                   options={"temperature": min(0.35, 0.1 + (attempt - 1) * 0.05), "repeat_penalty": 1.1},
                                   timeout=300)
                for k, v in _parse_numbered_response(resp, len(idxs), global_offset).items():
                    if not _is_line_untranslated(clean[idxs[k - 1]], v, src_lang, tgt_lang):
                        got.setdefault(k, v)
                if len(got) >= max(1, int(len(idxs) * 0.7)):
                    break
            except OllamaModelMissing:
                raise
            except Exception:
                if abort_check and abort_check():
                    break
                wait_until_ollama_ready(abort_check=abort_check, status_cb=status_cb, max_wait_sec=60)
                time.sleep(1.0)
        for k, i in enumerate(idxs, 1):
            if got.get(k):
                results[i] = got[k]

    for i in range(n):
        if results[i] is not None:
            continue
        if abort_check and abort_check():
            results[i] = clean[i]
            continue
        if single_fallback:
            results[i] = translate_single_text(clean[i], real_model, src_lang, tgt_lang, custom_prompt=custom_prompt,
                                               session=sess, abort_check=abort_check, status_cb=status_cb, purpose=purpose)
        else:
            results[i] = clean[i]
    return [r if (r is not None and str(r).strip()) else clean[i] for i, r in enumerate(results)]

def _rebalance_subtitle_lines(text, meta, max_line=42):
    t = str(text or "").strip()
    if not meta or "\n" in t:
        return t
    if meta.get("dialogue"):
        parts = [p.strip() for p in re.split(r"\s+(?=[-–—]\s*\S)", t) if p.strip()]
        if len(parts) == meta.get("lines", 2):
            return "\n".join(parts)
    if meta.get("lines", 1) < 2 or len(t) <= max_line:
        return t
    mid = len(t) // 2
    best = None
    for i, ch in enumerate(t):
        if ch == " " and (best is None or abs(i - mid) < abs(best - mid)):
            best = i
    if best is None:
        return t
    return t[:best].rstrip() + "\n" + t[best + 1:].lstrip()

def _apply_subtitle_style(text, meta):
    out = str(text or "")
    if meta and meta.get("italic"):
        out = f"<i>{out}</i>"
    if meta and meta.get("pos"):
        out = meta["pos"] + out
    return out

def translate_srt_chunk_locked(chunk_items, real_model, src_lang, tgt_lang, custom_prompt="", session=None, abort_check=None, status_cb=None):
    texts = [it[2] for it in chunk_items]
    offset = None
    try:
        offset = int(chunk_items[0][0]) - 1 if chunk_items else None
    except Exception:
        offset = None
    outs = translate_lines_batch(texts, real_model, src_lang, tgt_lang, custom_prompt, session=session,
                                 abort_check=abort_check, status_cb=status_cb, purpose="subtitle", global_offset=offset)
    rebuilt_blocks = []
    for item, tr_txt in zip(chunk_items, outs):
        seq_id, ts_line, orig_txt = item[0], item[1], item[2]
        meta = item[3] if len(item) > 3 and isinstance(item[3], dict) else {}
        final_txt = tr_txt.strip() if tr_txt and tr_txt.strip() else orig_txt
        final_txt = _apply_subtitle_style(_rebalance_subtitle_lines(final_txt, meta), meta)
        rebuilt_blocks.append(f"{seq_id}\n{ts_line}\n{final_txt}")
    return "\n\n".join(rebuilt_blocks)


class AILocalTranslator:
    def __init__(self, root):
        self.r = root
        self.r.title(f"{APP_NAME} v{APP_VERSION}")
        self.running_main = False
        self.r.geometry("960x960")
        self.r.minsize(820, 760)
        set_dark(self.r)
        set_icon(self.r)
        self.sf_list = []
        self.of = ""
        self.abort_main = False
        self.var_shutdown_main = tk.BooleanVar(value=False)
        self.var_shutdown_main.trace_add("write", self._on_main_shutdown_toggle)
        saved_ui = load_settings().get("ui_lang")
        self.lang_var = tk.StringVar(value=saved_ui if saved_ui in UIT else "English")
        self.lang_var.trace_add("write", self.cl)
        self.hdr_icon_img = None
        self.r.protocol("WM_DELETE_WINDOW", self.on_app_close)
        self.bui()
        threading.Thread(target=self.rm, daemon=True).start()

    def _on_main_shutdown_toggle(self, *args):
        if not self.var_shutdown_main.get():
            cancel_pc_shutdown()

    def on_app_close(self):
        self.abort_main = True
        self.var_shutdown_main.set(False)
        cancel_pc_shutdown()
        TASKBAR.clear(self.r)
        cleanup_on_exit()
        self.r.destroy()
        os._exit(0)

    def wl(self, txt):
        if not self.r.winfo_exists():
            return
        self.log.insert(tk.END, txt + "\n")
        self.log.see(tk.END)
        self.r.update_idletasks()

    def bui(self):
        self.r.grid_columnconfigure(0, weight=1)
        self.r.grid_rowconfigure(7, weight=2, minsize=95)
        self.r.grid_rowconfigure(12, weight=5, minsize=180)

        hdr_frame = tk.Frame(self.r, bg=BG)
        hdr_frame.grid(row=0, column=0, pady=6)
        self.hdr_icon_img = load_header_icon_photo((28, 28))
        if self.hdr_icon_img:
            self.hdr_lbl = tk.Label(
                hdr_frame, text=f" {APP_NAME.upper()} v{APP_VERSION}", image=self.hdr_icon_img, compound="left",
                font=("Segoe UI", 18, "bold"), bg=BG, fg="#00aaff"
            )
        else:
            self.hdr_lbl = tk.Label(
                hdr_frame, text=f" {APP_NAME.upper()} v{APP_VERSION}",
                font=("Segoe UI", 18, "bold"), bg=BG, fg="#00aaff"
            )
        self.hdr_lbl.pack(side="left")
        self.btn_lic = tk.Button(hdr_frame, text="📜", bg=BG, fg="#aaaaaa", bd=0, font=("Segoe UI", 11), cursor="hand2", command=self.show_licenses)
        self.btn_lic.pack(side="left", padx=(10, 0))


        self.l1 = ttk.LabelFrame(self.r)
        self.l1.grid(row=3, column=0, sticky="ew", padx=15, pady=3)
        self.fl = ttk.Label(self.l1, text="No file selected...")
        self.fl.pack(side="left", padx=10, pady=5)
        ttk.Button(self.l1, text="🗑️", width=3, command=self.c_f).pack(side="right", padx=(2, 10), pady=4)
        self.b1 = ttk.Button(self.l1, command=self.s_f)
        self.b1.pack(side="right", padx=4, pady=4)

        self.l2 = ttk.LabelFrame(self.r)
        self.l2.grid(row=4, column=0, sticky="ew", padx=15, pady=3)
        self.ol = ttk.Label(self.l2, text="No folder selected...")
        self.ol.pack(side="left", padx=10, pady=5)
        self.b2 = ttk.Button(self.l2, command=self.s_o)
        self.b2.pack(side="right", padx=10, pady=4)

        self.l3 = ttk.LabelFrame(self.r)
        self.l3.grid(row=5, column=0, sticky="ew", padx=15, pady=3)
        self.ll1 = tk.Label(self.l3, bg=BG, fg=TXT)
        self.ll1.pack(side="left", padx=10, pady=5)
        self.sl = ttk.Combobox(self.l3, values=list(L.keys()), state="readonly", width=18)
        self.sl.set("Auto")
        self.sl.pack(side="left", padx=5)
        self.ll2 = tk.Label(self.l3, bg=BG, fg=TXT)
        self.ll2.pack(side="left", padx=(20, 10))
        self.tl = ttk.Combobox(self.l3, values=list(L.keys()), state="readonly", width=18)
        self.tl.set("Turkish")
        self.tl.pack(side="left", padx=5)

        self.l4 = ttk.LabelFrame(self.r)
        self.l4.grid(row=6, column=0, sticky="ew", padx=15, pady=3)
        self.lm = tk.Label(self.l4, bg=BG, fg=TXT)
        self.lm.pack(side="left", padx=10, pady=5)
        self.cz_main = ttk.Combobox(self.l4, values=[5, 10, 20, 50, 100], state="readonly", width=6)
        self.cz_main.set(20)
        self.cz_main.pack(side="right", padx=10)
        self.l_chk = tk.Label(self.l4, text="Chunk:", bg=BG, fg=TXT)
        self.l_chk.pack(side="right", padx=4)
        self.mb = ttk.Combobox(self.l4, state="readonly")
        self.mb.pack(side="left", padx=5, fill="x", expand=True)

        self.l5 = ttk.LabelFrame(self.r)
        self.l5.grid(row=7, column=0, sticky="nsew", padx=15, pady=3)
        self.cp = tk.Text(self.l5, height=3, font=("Segoe UI", 10), bg=FRM, fg=TXT)
        self.cp.pack(fill="both", expand=True, padx=10, pady=5)

        self.l6 = ttk.LabelFrame(self.r)
        self.l6.grid(row=8, column=0, sticky="ew", padx=15, pady=3)
        ttk.Button(self.l6, text="Sil / Delete", command=self.dlm).pack(side="right", padx=(4, 10), pady=5)
        ttk.Button(self.l6, text="İndir / Download", command=self.dm).pack(side="right", padx=4, pady=5)
        self.mn = ttk.Combobox(self.l6, state="readonly")
        self.mn.pack(side="left", padx=(10, 5), pady=5, fill="x", expand=True)

        self.l7 = ttk.LabelFrame(self.r)
        self.l7.grid(row=9, column=0, sticky="ew", padx=15, pady=3)
        self.uic = ttk.Combobox(self.l7, textvariable=self.lang_var, values=list(UIT.keys()), state="readonly", width=22)
        self.uic.pack(side="left", padx=10, pady=5)

        st = ttk.Frame(self.r)
        st.grid(row=10, column=0, sticky="ew", padx=15, pady=3)
        self.pg = ttk.Progressbar(st, length=100, mode="determinate")
        self.pg.pack(fill="x", pady=2)
        info_row = ttk.Frame(st)
        info_row.pack(fill="x")
        self.pl = ttk.Label(info_row, text="Progress: 0%", font=("Segoe UI", 10, "bold"))
        self.pl.pack(side="left")
        self.part_lbl = ttk.Label(info_row, text="File: 0/0 | Chunk: 0/0", font=("Segoe UI", 10, "bold"))
        self.part_lbl.pack(side="right")
        self.st_var = tk.StringVar(value="Ready.")
        ttk.Label(st, textvariable=self.st_var, foreground="#00aaff", font=("Segoe UI", 10, "bold")).pack(pady=2)

        act_frame = tk.Frame(self.r, bg=BG)
        act_frame.grid(row=11, column=0, sticky="ew", padx=15, pady=4)
        self.bs = tk.Button(act_frame, bg="#333333", fg="white", font=("Segoe UI", 12, "bold"), command=self.s_t)
        self.bs.pack(side="left", fill="x", expand=True, ipadx=20, ipady=7)
        self.chk_shutdown_main = tk.Checkbutton(
            act_frame, text="🔌 Shutdown PC When Done", variable=self.var_shutdown_main,
            bg=BG, fg="#ffb74d", selectcolor=FRM, activebackground=BG, activeforeground="#ffb74d",
            font=("Segoe UI", 10, "bold")
        )
        self.chk_shutdown_main.pack(side="right", padx=10)

        self.log_fr = ttk.LabelFrame(self.r)
        self.log_fr.grid(row=12, column=0, sticky="nsew", padx=15, pady=(3, 10))
        self.log_scroll = ttk.Scrollbar(self.log_fr, orient="vertical")
        self.log = tk.Text(self.log_fr, height=6, bg="#111111", fg="#00ff00", font=("Consolas", 10), yscrollcommand=self.log_scroll.set)
        self.log_scroll.config(command=self.log.yview)
        self.log_scroll.pack(side="right", fill="y", pady=5)
        self.log.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)

        self.wl(f"{APP_NAME} v{APP_VERSION} ready.")
        self.cl()

    def cl(self, *a):
        l = self.lang_var.get()
        if l in UIT:
            save_settings(ui_lang=l)
        t = UIT.get(l, UIT["English"])
        srt_list = get_loc_list(MODELS_SRT, l, include_custom=True, allow_vision=False)
        mng_list = get_loc_list(MODELS_MANAGE, l, include_custom=True, allow_vision=True)
        installed = get_cached_models()

        self.l1.config(text=t[0]); self.l2.config(text=t[1])
        self.l3.config(text=t[2]); self.l4.config(text=t[3])
        self.l5.config(text=t[4]); self.l6.config(text=t[5])
        self.l7.config(text=t[6]); self.bs.config(text=(xui(l, "stop") if self.running_main else t[7]))
        self.btn_lic.config(text=xui(l, "licenses"))
        self.lm.config(text=t[8]); self.ll1.config(text=t[9])
        self.ll2.config(text=t[10]); self.b1.config(text=t[11])
        self.b2.config(text=t[12]); self.log_fr.config(text=t[13])
        self.l_chk.config(text=t[14])
        self.chk_shutdown_main.config(text=t[15])

        self.mb.config(values=srt_list)
        self.mn.config(values=mng_list)
        if self.mb.get() not in srt_list:
            self.mb.set(pick_best_installed_option(srt_list, installed))
        if self.mn.get() not in mng_list:
            self.mn.set(pick_best_installed_option(mng_list, installed))
        if hasattr(self, "_refresh_sub_ui"):
            self._refresh_sub_ui()


    def rm(self):
        installed = get_installed_ollama_models(force_refresh=True)
        if installed:
            self.r.after(0, self.wl, f"✅ Ollama active ({ACTIVE_HOST}). Installed models: {', '.join(installed)}")
        else:
            try:
                if HTTP.get(T_URL, timeout=1.5).status_code == 200:
                    self.r.after(0, self.wl, "⚠️ Ollama is running but no models are installed yet. Download a model from section 6.")
                else:
                    self.r.after(0, self.wl, "⚠️ No active Ollama found! Please start the Ollama application.")
            except:
                self.r.after(0, self.wl, "⚠️ No active Ollama found! Please start the Ollama application.")
        self.r.after(0, self.cl)

    def dm(self):
        s = self.mn.get().strip()
        if not s or s.startswith("|") or s.startswith("⚠️"):
            return
        m_name = s.split(" ")[0]
        lic = model_license_warning(m_name)
        if lic and not messagebox.askyesno(xui(self.lang_var.get(), "lic_title"), xui(self.lang_var.get(), "lic_warn", m=m_name, lic=lic)):
            return
        self.wl(f"📥 Downloading model ({ACTIVE_HOST}): {m_name}")
        threading.Thread(target=self._dl, args=(m_name,), daemon=True).start()

    def show_licenses(self):
        p = find_notices_file()
        if not p or not open_path_with_os(p):
            messagebox.showinfo(xui(self.lang_var.get(), "licenses"), xui(self.lang_var.get(), "notices_missing"))

    def _dl(self, m):
        try:
            final_status = ""
            with HTTP.post(P_URL, json={"name": m, "model": m, "stream": True}, stream=True, timeout=7200) as r:
                if r.status_code != 200:
                    try:
                        raise Exception(r.json().get("error") or f"HTTP {r.status_code}")
                    except ValueError:
                        raise Exception(f"HTTP {r.status_code}")
                for line in r.iter_lines():
                    if line:
                        data = json.loads(line.decode("utf-8"))
                        if data.get("error"):
                            raise Exception(data["error"])
                        final_status = data.get("status", final_status)
                        tot = data.get("total", 0)
                        comp = data.get("completed", 0)
                        if tot > 0:
                            pct = int((comp / tot) * 100)
                            self.r.after(0, self.st_var.set, f"📥 Downloading {m}: {pct}%")
                            self.r.after(0, lambda v=pct: TASKBAR.set_progress(self.r, v, 100))
            if final_status and final_status != "success":
                raise Exception(f"unexpected status: {final_status}")
            self.r.after(0, lambda: TASKBAR.clear(self.r))
            self.r.after(0, self.st_var.set, f"✅ {m} Downloaded!")
            self.r.after(0, self.wl, f"✅ Download completed: {m}")
            self.rm()
        except Exception as e:
            self.r.after(0, lambda: TASKBAR.clear(self.r))
            self.r.after(0, self.wl, f"❌ Download error: {e}")

    def dlm(self):
        s = self.mn.get().strip()
        if not s or s.startswith("|") or s.startswith("⚠️"):
            return
        m_name = s.split(" ")[0]
        self.wl(f"🗑️ Deleting: {m_name}")
        threading.Thread(target=self._del, args=(m_name,), daemon=True).start()

    def _del(self, m):
        try:
            installed = get_installed_ollama_models(force_refresh=True)
            target_m = resolve_installed_model_name(m, installed)
            r = HTTP.delete(D_URL, json={"name": target_m, "model": target_m}, timeout=15)
            if r.status_code not in (200, 204) and target_m != m:
                r = HTTP.delete(D_URL, json={"name": m, "model": m}, timeout=15)
            if r.status_code in (200, 204):
                self.r.after(0, self.wl, f"🗑️ Model deleted: {target_m}")
                self.r.after(0, self.st_var.set, f"🗑️ {target_m} Deleted!")
            else:
                self.r.after(0, self.wl, f"⚠️ Model could not be deleted ({r.status_code}): {target_m}")
            self.r.after(0, lambda: self.mb.set(""))
            self.r.after(0, lambda: self.mn.set(""))
            self.rm()
        except Exception as e:
            self.r.after(0, self.wl, f"❌ Delete error: {e}")

    def c_f(self):
        self.sf_list.clear()
        self.fl.config(text="No file selected...")
        self.wl("🗑️ SRT queue cleared.")

    def s_f(self):
        files = filedialog.askopenfilenames(title="Select SRT Subtitle Files", filetypes=[("SRT Subtitle", "*.srt")])
        if files:
            for f in files:
                if f not in self.sf_list:
                    self.sf_list.append(f)
            self.fl.config(text=os.path.basename(self.sf_list[0]) if len(self.sf_list) == 1 else f"{len(self.sf_list)} SRT files in queue")
            self.wl(f"Total SRT files in queue: {len(self.sf_list)}")

    def s_o(self):
        d = filedialog.askdirectory()
        if d:
            self.of = d
            self.ol.config(text=d)
            self.wl(f"Output folder: {d}")

    def s_t(self):
        if self.running_main:
            self.abort_main = True
            self.bs.config(text=xui(self.lang_var.get(), "stopping"), state="disabled")
            return
        if not self.sf_list or not self.of:
            messagebox.showerror("Error", "Please select at least one SRT file and an output folder.")
            return
        mb_txt = self.mb.get().strip()
        if not mb_txt or mb_txt.startswith("|") or mb_txt.startswith("⚠️"):
            messagebox.showerror("Error", xui(self.lang_var.get(), "no_model"))
            return
        self.abort_main = False
        self.running_main = True
        self.bs.config(text=xui(self.lang_var.get(), "stop"), bg="#b71c1c", state="normal")
        threading.Thread(target=self.tr_batch, daemon=True).start()

    def _reset_main_button(self):
        if not self.r.winfo_exists():
            return
        t = UIT.get(self.lang_var.get(), UIT["English"])
        self.bs.config(text=t[7], bg="#333333", state="normal")

    def tr_batch(self):
        batch_sess = create_http_session()
        try:
            wait_until_ollama_ready(
                abort_check=lambda: self.abort_main,
                status_cb=lambda msg: self.r.after(0, self.st_var.set, msg)
            )
            if self.abort_main:
                return
            installed = get_installed_ollama_models(force_refresh=True)
            if not installed:
                raise Exception("No running Ollama server / no installed models found. Please start Ollama.")
            m = resolve_installed_model_name(self.mb.get().strip().split(" ")[0], installed)
            if m not in installed:
                raise OllamaModelMissing(xui(self.lang_var.get(), "model_missing", m=m))
            self.r.after(0, self.st_var.set, f"⏳ Model loading: {m}")
            ollama_preload(m, batch_sess)
            sl = L[self.sl.get()][0]
            tl = L[self.tl.get()][0]
            tc = L[self.tl.get()][1]
            cp = self.cp.get("1.0", tk.END).strip()
            chunk_len = int(self.cz_main.get())

            queue_snapshot = list(self.sf_list)
            total_files = len(queue_snapshot)
            for f_idx, srt_path in enumerate(queue_snapshot):
                if self.abort_main:
                    break
                f_name = os.path.basename(srt_path)
                self.r.after(0, self.wl, f"▶ [{f_idx + 1}/{total_files}] Processing ({ACTIVE_HOST}): {f_name}")
                raw_content = read_srt_file_smart(srt_path)

                parsed_items = parse_srt_blocks(raw_content)
                if not parsed_items:
                    self.r.after(0, self.wl, f"⚠️ Skipped (No valid SRT blocks): {f_name}")
                    continue

                chunks = [parsed_items[i:i + chunk_len] for i in range(0, len(parsed_items), chunk_len)]
                tot_chunks = max(1, len(chunks))
                tp = []

                for c_idx, ch_items in enumerate(chunks):
                    if self.abort_main:
                        break
                    file_fraction = (c_idx + 1) / float(tot_chunks)
                    overall_pct = int(((f_idx + file_fraction) / float(total_files)) * 100)
                    self.r.after(0, self.st_var.set, f"Translating ({f_idx + 1}/{total_files}): {f_name} ({int(file_fraction * 100)}%)")
                    self.r.after(0, self.pl.config, {"text": f"Progress: {overall_pct}%"})
                    self.r.after(0, self.part_lbl.config, {"text": f"File: {f_idx + 1}/{total_files} | Chunk: {c_idx + 1}/{tot_chunks}"})
                    self.r.after(0, lambda v=overall_pct: self.pg.configure(value=v))
                    self.r.after(0, lambda v=overall_pct: TASKBAR.set_progress(self.r, v, 100))
                    tp.append(translate_srt_chunk_locked(
                        ch_items, m, sl, tl, cp,
                        session=batch_sess,
                        abort_check=lambda: self.abort_main,
                        status_cb=lambda msg: self.r.after(0, self.st_var.set, msg)
                    ))

                if self.abort_main:
                    break
                safe_stem = sanitize_filename(os.path.splitext(f_name)[0], max_len=80)
                out_file = os.path.join(self.of, f"{safe_stem}_{tc}.srt")
                with open(out_file, "w", encoding="utf-8") as f:
                    f.write("\n\n".join(tp) + "\n")
                self.r.after(0, self.wl, f"✅ [{f_idx + 1}/{total_files}] Saved -> {out_file}")

            unload_all_ollama_models(ACTIVE_HOST)
            if not self.abort_main:
                self.r.after(0, lambda: self.pg.configure(value=100))
                self.r.after(0, self.pl.config, {"text": "Progress: 100%"})
                self.r.after(0, self.st_var.set, f"✅ Queue Completed! ({total_files}/{total_files} Files)")
                self.r.after(0, self.wl, "🎉 ALL SRT QUEUE COMPLETED SUCCESSFULLY!")
                if self.var_shutdown_main.get():
                    trigger_pc_shutdown_with_cancel(self.r, self.var_shutdown_main, self.lang_var.get())
        except Exception as e:
            if not self.abort_main:
                self.r.after(0, self.st_var.set, "❌ Error!")
                self.r.after(0, self.wl, f"ERROR: {e}")
        finally:
            batch_sess.close()
            self.running_main = False
            if self.r.winfo_exists():
                self.r.after(0, lambda: TASKBAR.clear(self.r))
                self.r.after(0, self._reset_main_button)
                if self.abort_main:
                    self.r.after(0, self.st_var.set, "🛑 Stopped.")


if __name__ == '__main__':
    rt = tk.Tk()
    ap = AILocalTranslator(rt)
    rt.mainloop()
