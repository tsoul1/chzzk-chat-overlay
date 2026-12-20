# -*- coding: utf-8 -*-
"""
치지직 + 유튜브 채팅 오버레이 3 (혼합형)
- 치지직 채팅과 유튜브 라이브 채팅을 한 줄기로 합쳐서, 배경 없이 글자만 게임 위에 보여줍니다.
  줄 앞에 [치지직] / [YT] 표시가 붙어요. 둘 중 하나만 써도 됩니다.
- 진짜 채팅 페이지 두 개를 화면 밖 창(WebView2)에 열어 두고 새 채팅을 읽어 옵니다.
- 치지직 입력 단축키(기본 Ctrl+Enter) / 유튜브 입력 단축키(기본 Ctrl+Shift+Enter)를 누르면
  입력창이 나타나고, Enter로 그 플랫폼 채팅에 보냅니다. Esc는 취소. 보낸 뒤엔 게임으로 돌아갑니다.
- 채팅을 치려면 설정창의 [네이버 로그인] / [유튜브(구글) 로그인]으로 한 번씩 로그인하세요.
"""
import collections
import ctypes
import json
import os
import queue
import re
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request
from ctypes import wintypes
from uuid import uuid4


def uuid_hex():
    return uuid4().hex[:12]


import webview

APP_NAME = "치지직+유튜브 채팅 오버레이 3"
APP_ID = "ChzzkChatOverlay3"
V2_ID = "ChzzkChatOverlay2"
OVERLAY_TITLE = "ChzzkChatOverlay3-View"
DEFAULTS = {
    "chzzk_input": "",       # 사용자가 넣은 치지직 주소/ID
    "youtube_input": "",     # 사용자가 넣은 유튜브 주소/영상 ID/@핸들
    "toggle_hotkey": "Alt+Q",
    "chat_cz_hotkey": "Ctrl+Enter",
    "chat_yt_hotkey": "Ctrl+Shift+Enter",
    "opacity": 100,
    "max_lines": 15,
    "font_scale": 100,
    "show_badge": True,
    "auto_hide": False,      # 채팅이 한동안 없으면 글자를 서서히 숨김
    "auto_hide_sec": 15,
    "edge_ua_login": False,  # 구글 로그인이 막힐 때 Edge 표준 식별자로 로그인
    "presets": [],           # [{name, cz, yt, czn, ytn}] 즐겨찾기
    "recent": [],            # 최근 본 방송 (최대 10개)
    "preset_hotkeys": True,  # 수식키+1~9 로 프리셋 1~9 전환
    "preset_hk_mod": "Ctrl+Alt",
    "rect": None,
    "visible": True,
}
HK_KEYS = {1: "toggle_hotkey", 2: "chat_cz_hotkey", 3: "chat_yt_hotkey"}
ID_TOGGLE, ID_CZ, ID_YT = 1, 2, 3
PLAT_NAME = {"cz": "치지직", "yt": "유튜브"}
PRESET_HID = 10          # 단축키 ID 11..19 = 프리셋 1..9
PRESET_MODS = ("Ctrl+Alt", "Ctrl+Shift", "Alt+Shift", "Ctrl+Alt+Shift")
MAX_PRESETS, MAX_RECENT = 30, 10

# ---------------------------------------------------------------- 단축키 이름 <-> 가상키
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
MOD_NAMES = [("Ctrl", MOD_CONTROL), ("Shift", MOD_SHIFT), ("Alt", MOD_ALT), ("Win", MOD_WIN)]
VK_NAMES = {}
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    VK_NAMES[ord(_c)] = _c
for _d in range(10):
    VK_NAMES[0x30 + _d] = str(_d)
    VK_NAMES[0x60 + _d] = f"Num{_d}"
for _f in range(1, 25):
    VK_NAMES[0x6F + _f] = f"F{_f}"
VK_NAMES.update({
    0x08: "Backspace", 0x09: "Tab", 0x0D: "Enter", 0x13: "Pause", 0x20: "Space",
    0x21: "PageUp", 0x22: "PageDown", 0x23: "End", 0x24: "Home",
    0x25: "Left", 0x26: "Up", 0x27: "Right", 0x28: "Down",
    0x2D: "Insert", 0x2E: "Delete", 0x91: "ScrollLock",
    0x6A: "NumMul", 0x6B: "NumPlus", 0x6D: "NumMinus", 0x6E: "NumDot", 0x6F: "NumDiv",
    0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/",
    0xC0: "`", 0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'",
})
NAME_VK = {v.upper(): k for k, v in VK_NAMES.items()}


def parse_hotkey(text):
    if not text:
        return None
    parts = [p.strip() for p in text.split("+")]
    if any(not p for p in parts):
        return None
    mods = 0
    for p in parts[:-1]:
        m = dict((n.upper(), v) for n, v in MOD_NAMES).get(p.upper())
        if m is None:
            return None
        mods |= m
    vk = NAME_VK.get(parts[-1].upper())
    if vk is None:
        return None
    return mods, vk


# ---------------------------------------------------------------- Win32
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
HWND = wintypes.HWND
LONG_PTR = ctypes.c_ssize_t


def _sig(fn, res, *args):
    fn.restype = res
    fn.argtypes = args
    return fn


_sig(user32.RegisterHotKey, wintypes.BOOL, HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
_sig(user32.UnregisterHotKey, wintypes.BOOL, HWND, ctypes.c_int)
_sig(user32.GetMessageW, wintypes.BOOL, ctypes.POINTER(wintypes.MSG), HWND, wintypes.UINT, wintypes.UINT)
_sig(user32.PeekMessageW, wintypes.BOOL, ctypes.POINTER(wintypes.MSG), HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT)
_sig(user32.PostThreadMessageW, wintypes.BOOL, wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_sig(user32.GetForegroundWindow, HWND)
_sig(user32.SetForegroundWindow, wintypes.BOOL, HWND)
_sig(user32.BringWindowToTop, wintypes.BOOL, HWND)
_sig(user32.ShowWindow, wintypes.BOOL, HWND, ctypes.c_int)
_sig(user32.IsWindow, wintypes.BOOL, HWND)
_sig(user32.IsWindowVisible, wintypes.BOOL, HWND)
_sig(user32.SetWindowPos, wintypes.BOOL, HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)
_sig(user32.GetWindowThreadProcessId, wintypes.DWORD, HWND, ctypes.POINTER(wintypes.DWORD))
_sig(user32.AttachThreadInput, wintypes.BOOL, wintypes.DWORD, wintypes.DWORD, wintypes.BOOL)
_sig(user32.MessageBeep, wintypes.BOOL, wintypes.UINT)
_sig(user32.GetCursorPos, wintypes.BOOL, ctypes.POINTER(wintypes.POINT))
_sig(user32.GetAsyncKeyState, ctypes.c_short, ctypes.c_int)
_sig(user32.GetSystemMetrics, ctypes.c_int, ctypes.c_int)
_sig(user32.IsIconic, wintypes.BOOL, HWND)
_get_long = _sig(user32.GetWindowLongPtrW, LONG_PTR, HWND, ctypes.c_int)
_set_long = _sig(user32.SetWindowLongPtrW, LONG_PTR, HWND, ctypes.c_int, LONG_PTR)
_sig(kernel32.GetCurrentThreadId, wintypes.DWORD)
_sig(kernel32.CreateMutexW, wintypes.HANDLE, ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)

WM_HOTKEY, WM_APP_REREGISTER = 0x0312, 0x8001
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT, WS_EX_LAYERED, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = \
    0x20, 0x80000, 0x80, 0x40000, 0x08000000
SW_HIDE, SW_SHOWNOACTIVATE, SW_SHOWNA = 0, 4, 8
HWND_TOPMOST = -1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x1, 0x2, 0x10
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77


def force_foreground(h):
    if not h or not user32.IsWindow(h):
        return
    fg = user32.GetForegroundWindow()
    if fg == h:
        return
    cur = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = bool(fg_tid and fg_tid != cur and user32.AttachThreadInput(cur, fg_tid, True))
    try:
        user32.BringWindowToTop(h)
        user32.SetForegroundWindow(h)
    finally:
        if attached:
            user32.AttachThreadInput(cur, fg_tid, False)


class HotkeyThread(threading.Thread):
    """RegisterHotKey는 메시지 루프가 있는 스레드에서 해야 해서 따로 돌림."""

    def __init__(self, events):
        super().__init__(daemon=True)
        self.events = events
        self.tid = None
        self.ready = threading.Event()
        self._done = threading.Event()
        self._request = {}
        self._errors = {}
        self._registered = set()

    def run(self):
        self.tid = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self.ready.set()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                self.events.put(int(msg.wParam))
            elif msg.message == WM_APP_REREGISTER:
                self._apply()
        for i in self._registered:
            user32.UnregisterHotKey(None, i)

    def _apply(self):
        for i in list(self._registered):
            user32.UnregisterHotKey(None, i)
        self._registered.clear()
        errors = {}
        for hid, (mods, vk) in self._request.items():
            if user32.RegisterHotKey(None, hid, mods | MOD_NOREPEAT, vk):
                self._registered.add(hid)
            else:
                errors[hid] = ctypes.get_last_error()
        self._errors = errors
        self._done.set()

    def set_hotkeys(self, mapping):
        self.ready.wait(2)
        self._request = dict(mapping)
        self._done.clear()
        user32.PostThreadMessageW(self.tid, WM_APP_REREGISTER, 0, 0)
        self._done.wait(2)
        return dict(self._errors)


# ---------------------------------------------------------------- 설정/로그
def data_dir(app_id=APP_ID):
    d = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), app_id)
    os.makedirs(d, exist_ok=True)
    return d


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(os.path.join(data_dir(), "config.json"), encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    for k in HK_KEYS.values():
        if not parse_hotkey(cfg.get(k)):
            cfg[k] = DEFAULTS[k]
    cfg["opacity"] = max(20, min(100, int(cfg.get("opacity", 100))))
    cfg["max_lines"] = max(1, min(100, int(cfg.get("max_lines", 15))))
    cfg["font_scale"] = max(60, min(200, int(cfg.get("font_scale", 100))))
    try:
        cfg["auto_hide_sec"] = max(5, min(600, int(cfg.get("auto_hide_sec", 15))))
    except (TypeError, ValueError):
        cfg["auto_hide_sec"] = 15
    cfg["auto_hide"] = bool(cfg.get("auto_hide", False))
    cfg["preset_hotkeys"] = bool(cfg.get("preset_hotkeys", True))
    if cfg.get("preset_hk_mod") not in PRESET_MODS:
        cfg["preset_hk_mod"] = DEFAULTS["preset_hk_mod"]
    for k, n in (("presets", MAX_PRESETS), ("recent", MAX_RECENT)):
        lst = cfg.get(k) if isinstance(cfg.get(k), list) else []
        cfg[k] = [{f: str(x.get(f) or "")[:300] for f in ("name", "cz", "yt", "czn", "ytn")}
                  for x in lst if isinstance(x, dict) and (x.get("cz") or x.get("yt"))][:n]
    for x in cfg["presets"]:
        x["name"] = x["name"][:40] or "프리셋"
    return cfg


_cfg_lock = threading.Lock()


def save_config(cfg):
    try:
        with _cfg_lock:
            text = json.dumps(cfg, ensure_ascii=False, indent=2)
            with open(os.path.join(data_dir(), "config.json"), "w", encoding="utf-8") as f:
                f.write(text)
    except (OSError, RuntimeError, TypeError, ValueError) as e:
        log(f"설정 저장 오류: {e!r}")


def log(msg):
    try:
        p = os.path.join(data_dir(), "debug.log")
        if os.path.exists(p) and os.path.getsize(p) > 512 * 1024:
            os.replace(p, p + ".old")
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def copy_v2_login(storage):
    """v3를 처음 켤 때 v2의 로그인 정보(WebView2 프로필)를 복사해 와서 네이버 로그인을 다시 안 해도 되게 함.
    v2 폴더는 읽기만 함."""
    if os.path.exists(storage):
        return
    src = os.path.join(os.environ.get("APPDATA") or "", V2_ID, "webview")
    if not os.path.isdir(src):
        return
    skip = {"Cache", "Code Cache", "GPUCache", "CacheStorage", "ScriptCache", "GrShaderCache",
            "ShaderCache", "DawnCache", "DawnGraphiteCache", "DawnWebGPUCache", "Crashpad", "lockfile"}
    try:
        shutil.copytree(src, storage, ignore=lambda d, names: [n for n in names if n in skip],
                        ignore_dangling_symlinks=True, dirs_exist_ok=False)
        log("v2 로그인 정보 복사함")
    except shutil.Error as e:   # 일부 파일(사용 중) 실패는 무시
        log(f"v2 로그인 정보 일부 복사 실패: {str(e)[:200]}")
    except OSError as e:
        log(f"v2 로그인 정보 복사 실패: {e!r}")


# ---------------------------------------------------------------- 주소 해석
def normalize_chzzk(text):
    """치지직 채널 주소/ID -> 채팅 팝업 주소. 빈 값이면 ''. 알아볼 수 없으면 None."""
    text = (text or "").strip()
    if not text:
        return ""
    m = re.search(r"\b([0-9a-f]{32})\b", text, re.I)
    if m:
        return f"https://chzzk.naver.com/live/{m.group(1).lower()}/chat"
    return None


YT_ID = r"[A-Za-z0-9_-]{11}"


def parse_youtube(text):
    """-> ('none'|'video'|'channel'|'bad', 값). 값은 영상 ID 또는 채널 경로(@핸들, channel/UC...)."""
    t = (text or "").strip()
    if not t:
        return "none", None
    for pat in (r"[?&]v=(" + YT_ID + r")", r"youtu\.be/(" + YT_ID + r")",
                r"youtube\.com/(?:live|shorts|embed)/(" + YT_ID + r")"):
        m = re.search(pat, t)
        if m:
            return "video", m.group(1)
    m = re.search(r"youtube\.com/(@[^/?#\s]+|channel/UC[A-Za-z0-9_-]{22}|c/[^/?#\s]+|user/[^/?#\s]+)", t)
    if m:
        return "channel", urllib.parse.unquote(m.group(1))
    if t.startswith("@") and len(t) > 1 and not re.search(r"[/?#\s]", t):
        return "channel", t
    if re.fullmatch(r"UC[A-Za-z0-9_-]{22}", t):
        return "channel", "channel/" + t
    if re.fullmatch(YT_ID, t):
        return "video", t
    return "bad", None


def yt_chat_url(video_id):
    return f"https://www.youtube.com/live_chat?v={video_id}&is_popout=1"


def resolve_youtube_live(path):
    """채널 경로 -> 지금 방송 중인 영상 ID (없으면 None)."""
    url = "https://www.youtube.com/" + urllib.parse.quote(path, safe="/@") + "/live"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/130.0.0.0 Safari/537.36",
        "Accept-Language": "ko-KR,ko;q=0.9", "Cookie": "CONSENT=YES+1"})
    with urllib.request.urlopen(req, timeout=10) as r:
        html = r.read().decode("utf-8", "replace")
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=(' + YT_ID + ')"', html)
    if m and ('"isLiveNow":true' in html or '"isLive":true' in html):
        return m.group(1)
    return None


# ---------------------------------------------------------------- 채널 이름 찾기 (프리셋/최근 목록 표시용)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/130.0.0.0 Safari/537.36")
_names = {}   # "cz:<id>" -> 이름, "ytc:<경로>" -> 이름, "ytv:<영상>" -> (채널 경로, 이름)


def http_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def chzzk_id(text):
    m = re.search(r"\b([0-9a-f]{32})\b", text or "", re.I)
    return m.group(1).lower() if m else None


def chzzk_name(cid):
    if not cid:
        return ""
    k = "cz:" + cid
    if k not in _names:
        try:
            _names[k] = (http_json(f"https://api.chzzk.naver.com/service/v1/channels/{cid}").get("content") or {}) \
                .get("channelName") or ""
        except Exception as e:  # noqa
            log(f"치지직 채널 이름 오류: {e!r}")
            return ""
    return _names[k]


def yt_info(text):
    """유튜브 입력 -> (보관용 입력, 표시 이름).
    영상이면 채널(@핸들)로 바꿔 둠: 나중에 다시 누를 때 그 채널의 '지금' 방송에 연결되게."""
    text = (text or "").strip()
    kind, val = parse_youtube(text)
    if kind == "none":
        return "", ""
    if kind == "channel":
        return val, _names.get("ytc:" + val) or val
    if kind != "video":
        return text, ""
    k = "ytv:" + val
    if k not in _names:
        try:
            j = http_json("https://www.youtube.com/oembed?format=json&url="
                          + urllib.parse.quote(f"https://www.youtube.com/watch?v={val}", safe=""))
            m = re.search(r"youtube\.com/(@[^/?#]+|channel/UC[A-Za-z0-9_-]{22})", j.get("author_url") or "")
            _names[k] = (urllib.parse.unquote(m.group(1)) if m else "", j.get("author_name") or "")
        except Exception as e:  # noqa
            log(f"유튜브 영상 정보 오류: {e!r}")
            return text, val
    path, name = _names[k]
    if path:
        if name:
            _names["ytc:" + path] = name
        return path, name or path
    return text, name or val


def combo_key(cz, yt):
    kind, val = parse_youtube(yt)
    return (chzzk_id(cz) or "", (val or "").lower() if kind in ("video", "channel") else "")


# ---------------------------------------------------------------- 원본 채팅 페이지에 넣는 스크립트 (읽기 + 보내기)
SOURCE_JS = r"""
(function(P, N){
  if (window.__src) { window.__src.N = N; return 'again'; }
  const S = window.__src = {P: P, N: N, seen: new WeakSet(), ids: new Set(), started: false, q: [], logged: null, ok: null, recent: new Map()};
  const api = () => (window.pywebview && window.pywebview.api) || null;
  function parts(el) {
    const out = [];
    (function walk(n) {
      for (const c of n.childNodes) {
        if (c.nodeType === 3) { if (c.nodeValue) out.push(c.nodeValue); }
        else if (c.nodeType === 1) {
          if (c.tagName === 'IMG') {
            const s = c.currentSrc || c.src || '';
            if (/^https:\/\//.test(s)) out.push({i: s, a: c.alt || ''}); else if (c.alt) out.push(c.alt);
          } else if (!/^(STYLE|SCRIPT|BUTTON)$/.test(c.tagName)) walk(c);
        }
      }
    })(el);
    return out;
  }
  const txt = ps => ps.map(x => typeof x === 'string' ? x : '').join('').trim();
  if (P === 'cz') {
    S.items = () => [...document.querySelectorAll('[class*="_chatting_message_"]')].reverse();   // column-reverse: DOM 맨 앞이 최신
    S.key = el => null;
    S.extract = el => {
      const nk = el.querySelector('[class*="_nickname_"] [class*="_text_"]') || el.querySelector('[class*="_nickname_"]');
      const ce = el.querySelector('[class*="_nickname_"][style*="color"]');
      const te = [...el.children].find(c => /_text_/.test(c.className));
      if (!nk || !te) return null;
      const p = parts(te);
      if (!p.length) return null;
      return {n: nk.textContent.trim(), c: ce ? ce.style.color : '', p: p};
    };
    // 로그인하면 입력창이 PRE(contenteditable)로 바뀜. 로그인 전엔 textarea(_not_login_)
    S.input = () => document.querySelector('pre[class*="_input_"], [class*="_input_"][contenteditable]:not([contenteditable="false"])')
                 || document.querySelector('textarea[class*="_input_"]');
    S.isLogged = () => { const e = S.input(); return !!(e && !/not_login/.test(e.className) && !e.disabled && (e.isContentEditable || e.tagName === 'TEXTAREA')); };
    S.sendBtn = () => document.querySelector('button[class*="_send_button_"]');
  } else {
    S.items = () => [...document.querySelectorAll('yt-live-chat-item-list-renderer #items > *')];
    S.key = el => el.id || null;
    S.extract = el => {
      const tag = el.tagName;
      if (!/TEXT-MESSAGE|PAID-MESSAGE|PAID-STICKER|MEMBERSHIP-ITEM/.test(tag)) return {skip: true};
      const ne = el.querySelector('#author-name');
      const me = el.querySelector('#message');
      const amt = el.querySelector('#purchase-amount, #purchase-amount-chip');
      const p = me ? parts(me) : [];
      const a = amt ? amt.textContent.trim() : '';
      if (/MEMBERSHIP/.test(tag) && !p.length) { const h = el.querySelector('#header-subtext'); if (h) p.push(h.textContent.trim()); }
      if (!ne || (!p.length && !a)) return null;
      const t = el.getAttribute('author-type') || '';
      return {n: ne.textContent.trim(), c: t === 'owner' ? '#ffd600' : t === 'moderator' ? '#5e84f1' : t === 'member' ? '#2ba640' : '', p: p, a: a};
    };
    S.input = () => document.querySelector('yt-live-chat-text-input-field-renderer #input[contenteditable]')
                 || document.querySelector('yt-live-chat-message-input-renderer #input[contenteditable]');
    S.isLogged = () => !!S.input();
    S.sendBtn = () => document.querySelector('yt-live-chat-message-input-renderer #send-button button')
                   || document.querySelector('#send-button button');
    // '인기 채팅' -> '실시간 채팅'(전체)으로 바꾸기
    S.liveMode = () => {
      const sub = document.querySelector('#live-chat-view-selector-sub-menu');
      if (!sub) return false;
      const items = sub.querySelectorAll('tp-yt-paper-listbox a');
      if (items.length >= 2) {
        if (items[1].getAttribute('aria-selected') === 'true') return true;
        (items[1].querySelector('tp-yt-paper-item') || items[1]).click(); return 'clicked'; }
      const b = sub.querySelector('#label, tp-yt-paper-button, yt-dropdown-menu, button'); if (b) b.click();
      return 'opened';
    };
  }
  S.scan = function() {
    let list;
    try { list = S.items(); } catch (e) { return; }
    const fresh = [];
    for (const el of list) {
      const k = S.key(el);
      if (k ? S.ids.has(k) : S.seen.has(el)) continue;
      const m = S.extract(el);
      if (!m) continue;                 // 아직 내용이 안 채워짐 -> 다음에 다시
      if (k) S.ids.add(k); else S.seen.add(el);
      if (m.skip) continue;
      if (P === 'yt') {
        const sig = m.n + '\u0001' + JSON.stringify(m.p) + '\u0001' + (m.a || ''), now = Date.now();
        if (S.recent.has(sig) && now - S.recent.get(sig) < 10000) continue;
        S.recent.set(sig, now);
        if (S.recent.size > 300) for (const [kk, t] of S.recent) { if (now - t > 10000) S.recent.delete(kk); }
      }
      fresh.push(m);
    }
    if (S.ids.size > 3000) S.ids = new Set([...S.ids].slice(-1500));
    let init = false;
    if (!S.started) { S.started = true; init = true; S.q.push(...fresh.slice(-S.N)); }   // 처음 열었을 때 쌓여 있던 채팅은 마지막 N줄만
    else S.q.push(...fresh);
    if (S.q.length && api()) { const b = S.q.splice(0); try { api().push(b, init); } catch (e) {} }
  };
  S.status = function() {
    const logged = S.isLogged(), ok = S.items().length > 0 || !!S.input() || !!document.querySelector('textarea, yt-live-chat-item-list-renderer');
    if (logged !== S.logged || ok !== S.ok) { S.logged = logged; S.ok = ok; try { api().status({logged: logged, ok: ok}); } catch (e) {} }
  };
  // ---- 보내기 (프로그램이 차례로 부름)
  S.getVal = () => { const e = S.input(); return e ? (e.tagName === 'TEXTAREA' ? e.value : e.innerText) : null; };
  S.focusInput = function() {
    const e = S.input();
    if (!e) return 'noinput';
    if (!S.isLogged()) return 'nologin';
    e.focus();
    if (e.tagName === 'TEXTAREA') { e.select(); }
    else { const r = document.createRange(); r.selectNodeContents(e); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
    if ((S.getVal() || '').length) document.execCommand('delete');
    return document.activeElement === e ? 'ok' : 'ok-nofocus';
  };
  S.jsInsert = function(t) {
    const e = S.input(); if (!e) return false;
    e.focus();
    if (e.tagName === 'TEXTAREA') {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(e, t);
      e.dispatchEvent(new Event('input', {bubbles: true}));
    } else document.execCommand('insertText', false, t);
    return true;
  };
  S.posted = function(t) {   // 최근 채팅 줄 중에 방금 보낸 글이 있는지
    const items = S.items().slice(-15);
    return items.some(el => { const m = S.extract(el); return m && !m.skip && txt(m.p).replace(/\s+/g, ' ') === t.trim().replace(/\s+/g, ' '); });
  };
  S.diag = function() {
    const b = S.sendBtn();
    const dl = [...document.querySelectorAll('[role=dialog],[role=alertdialog],[class*="_modal_"],[class*="_dialog_"],[class*="_agree"],[class*="popup_layer"],[class*="_tooltip_"]')]
      .filter(e => e.offsetParent !== null).map(e => e.innerText.replace(/\s+/g, ' ').slice(0, 120));
    return 'btn=' + (b ? ('disabled=' + b.disabled) : 'none') + ' val=' + JSON.stringify((S.getVal() || '').slice(0, 40)) + ' dialogs=' + JSON.stringify(dl);
  };
  S.clickSend = function() { const b = S.sendBtn(); if (b && !b.disabled) { b.click(); return true; } return false; };
  S.clear = function() { const e = S.input(); if (!e) return; e.focus();
    if (e.tagName === 'TEXTAREA') { Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(e, ''); e.dispatchEvent(new Event('input', {bubbles: true})); }
    else { document.execCommand('selectAll'); document.execCommand('delete'); } };
  let timer = null;
  new MutationObserver(() => { if (!timer) timer = setTimeout(() => { timer = null; S.scan(); }, 250); })
    .observe(document.documentElement, {childList: true, subtree: true});
  setInterval(() => { S.scan(); S.status(); }, 1000);
  // 유튜브: 실시간 채팅으로 바꾼 뒤 읽기 시작 (바꾸는 동안 쌓여 있던 채팅이 한꺼번에 들어오지 않게)
  if (P === 'yt') {
    S.started = 'wait';
    let tries = 0;
    const iv = setInterval(() => {
      tries++; let r = false; try { r = S.liveMode(); } catch (e) {}
      if (r === true || tries > 12) {
        clearInterval(iv);
        // 지금 있는 채팅을 '본 것'으로 표시만 하고, 마지막 N줄만 보냄
        S.started = false; S.scan();
        try { api().log('yt start live=' + r + ' tries=' + tries); } catch (e) {}
      }
    }, 700);
    const origScan = S.scan; S.scan = function() { if (S.started === 'wait') return; origScan(); };
  } else setTimeout(() => S.scan(), 300);
  return 'ok';
})(__P__, __N__);
"""

# ---------------------------------------------------------------- '지금 방송 중' 목록 (도우미 창에서 로그인 쿠키로 불러옴)
HELPER_URL = {"cz": "https://chzzk.naver.com/robots.txt", "yt": "https://www.youtube.com/robots.txt"}

LIVE_JS = {}
# 치지직: 팔로우한 채널 중 방송 중인 것 (네이버 로그인 쿠키 사용)
LIVE_JS["cz"] = r"""
const out = {login: null, items: []};
const get = async u => { const r = await fetch(u, {credentials: 'include'}); let j = null; try { j = await r.json(); } catch (e) {} return {s: r.status, j: j}; };
const noauth = r => r.s === 401 || r.s === 403 || (r.j && (r.j.code === 401 || r.j.code === 403));
let r = await get('https://api.chzzk.naver.com/service/v1/channels/followings/live');
if (noauth(r)) { out.login = false; return out; }
let list = r.j && r.j.content && (r.j.content.followingList || r.j.content.data);
if (!Array.isArray(list)) {
  r = await get('https://api.chzzk.naver.com/service/v1/channels/followings?page=0&size=505&sortType=FOLLOW');
  if (noauth(r)) { out.login = false; return out; }
  list = (((r.j || {}).content || {}).followingList || []).filter(x => x.streamer && x.streamer.openLive);
  out.note = 'followings';
}
out.login = true;
out.raw = JSON.stringify(list.length ? list[0] : r.j).slice(0, 700);
for (const x of list) {
  const ch = x.channel || {}, li = x.liveInfo || {};
  if (x.streamer && x.streamer.openLive === false) continue;
  const cid = x.channelId || ch.channelId;
  if (!cid) continue;
  out.items.push({cid: cid, name: ch.channelName || '', title: li.liveTitle || '',
                  viewers: li.concurrentUserCount, cat: li.liveCategoryValue || ''});
}
out.items.sort((a, b) => (b.viewers || 0) - (a.viewers || 0));
return out;
"""
# 유튜브: 구독 피드에서 '실시간' 표시가 있는 영상 (예정/최초 공개/회원 전용 제외) + 사이드바(가이드)의 방송 중 채널
LIVE_JS["yt"] = r"""
const out = {login: null, items: [], note: ''};
const h = await (await fetch('/feed/subscriptions?hl=ko&gl=KR', {credentials: 'include'})).text();
const li = h.match(/"LOGGED_IN":(true|false)/);
out.login = li ? li[1] === 'true' : /(?:^|;\s*)SAPISID=/.test(document.cookie);
if (!out.login) return out;
const txt = t => !t ? '' : (typeof t === 'string' ? t : (t.simpleText || t.content || (t.runs ? t.runs.map(x => x.text).join('') : '')));
const seen = new Set();
let data = null;
const m = h.match(/var ytInitialData\s*=\s*(\{[\s\S]*?\});\s*<\/script>/) || h.match(/window\["ytInitialData"\]\s*=\s*(\{[\s\S]*?\});/);
if (m) { try { data = JSON.parse(m[1]); } catch (e) { out.note += 'parse '; } } else out.note += 'nodata ';
function check(o) {
  let vid = null, title = '', name = '', view = '';
  if (typeof o.videoId === 'string' && o.title && (o.thumbnailOverlays || o.badges || o.viewCountText || o.ownerText || o.shortBylineText)) {
    vid = o.videoId; title = txt(o.title);
    name = txt(o.ownerText || o.shortBylineText || o.longBylineText);
    view = txt(o.viewCountText) || txt(o.shortViewCountText);
  } else if (typeof o.contentId === 'string' && /VIDEO/.test(o.contentType || '') && o.metadata) {
    vid = o.contentId;
    const md = o.metadata.lockupMetadataViewModel || {};
    title = txt(md.title);
    const rows = ((md.metadata || {}).contentMetadataViewModel || {}).metadataRows || [];
    const parts = rows.map(r => (r.metadataParts || []).map(p => txt(p.text)).filter(Boolean));
    const flat = [].concat(...parts);
    name = flat[0] || ''; view = flat.slice(1).filter(t => /시청|watching/i.test(t)).join(' ');
  } else return false;
  const s = JSON.stringify(o);
  if (!/"style":"LIVE"|BADGE_STYLE_TYPE_LIVE_NOW|THUMBNAIL_OVERLAY_BADGE_STYLE_LIVE|"iconType":"LIVE"/.test(s)) return true;
  if (/upcomingEventData|"style":"UPCOMING"|PREMIERE|MEMBERS_ONLY|BADGE_STYLE_TYPE_MEMBERS/.test(s)) return true;
  if (seen.has(vid)) return true;
  seen.add(vid);
  const b = s.match(/"browseId":"(UC[\w-]{22})"(?:,"canonicalBaseUrl":"\/(@[^"]+)")?/) || [];
  out.items.push({vid: vid, title: title, name: name, viewers: view, cid: b[1] || '', handle: b[2] ? decodeURIComponent(b[2]) : ''});
  return true;
}
(function walk(o, d) {
  if (!o || typeof o !== 'object' || d > 60) return;
  if (Array.isArray(o)) { for (const x of o) walk(x, d + 1); return; }
  if (check(o)) return;
  for (const k in o) walk(o[k], d + 1);
})(data, 0);
out.feed = out.items.length;
try {
  const key = (h.match(/"INNERTUBE_API_KEY":"([^"]+)"/) || [])[1];
  const ver = (h.match(/"INNERTUBE_CLIENT_VERSION":"([^"]+)"/) || [])[1];
  const sap = (document.cookie.match(/(?:^|;\s*)(?:SAPISID|__Secure-3PAPISID)=([^;]+)/) || [])[1];
  if (key && ver && sap) {
    const ts = Math.floor(Date.now() / 1000), origin = 'https://www.youtube.com';
    const dg = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(ts + ' ' + sap + ' ' + origin));
    const hex = [...new Uint8Array(dg)].map(b => b.toString(16).padStart(2, '0')).join('');
    const g = await (await fetch('/youtubei/v1/guide?prettyPrint=false&key=' + key, {method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json', 'Authorization': 'SAPISIDHASH ' + ts + '_' + hex, 'X-Origin': origin, 'X-Goog-AuthUser': '0'},
      body: JSON.stringify({context: {client: {clientName: 'WEB', clientVersion: ver, hl: 'ko', gl: 'KR'}}})})).json();
    const have = new Set(out.items.map(i => i.cid).filter(Boolean));
    const names = new Set(out.items.map(i => i.name).filter(Boolean));
    let n = 0;
    (function walk(o, d) {
      if (!o || typeof o !== 'object' || d > 60) return;
      if (Array.isArray(o)) { for (const x of o) walk(x, d + 1); return; }
      const e = o.guideEntryRenderer;
      if (e) {
        const be = ((e.navigationEndpoint || {}).browseEndpoint) || {};
        const nm = txt(e.formattedTitle);
        if (e.badges && e.badges.liveBroadcasting && /^UC/.test(be.browseId || '')) {
          n++;
          if (!have.has(be.browseId) && !names.has(nm)) {
            have.add(be.browseId);
            out.items.push({vid: '', title: '', name: nm, viewers: '', cid: be.browseId,
                            handle: decodeURIComponent((be.canonicalBaseUrl || '').replace(/^\//, ''))});
          }
        }
      }
      for (const k in o) walk(o[k], d + 1);
    })(g, 0);
    out.guide = n;
  } else out.note += 'noguidekey ';
} catch (e) { out.note += 'guide:' + e; }
return out;
"""

# ---------------------------------------------------------------- 오버레이 화면 (자체 페이지)
OVERLAY_HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:transparent;overflow:hidden;font-family:'Malgun Gothic','맑은 고딕',sans-serif}
#list{transition:opacity .5s ease;position:absolute;left:0;right:0;top:0;bottom:0;display:flex;flex-direction:column;justify-content:flex-end;overflow:hidden;padding:4px 6px;box-sizing:border-box}
.ln{color:#fff;font-weight:bold;font-size:calc(14px * var(--fs));line-height:1.35;margin:1px 0;word-break:break-word;opacity:var(--op);
 text-shadow:-1px -1px 0 #000,1px -1px 0 #000,-1px 1px 0 #000,1px 1px 0 #000,0 0 4px #000}
.b{display:inline-block;font-size:.68em;line-height:1.5;padding:0 .4em;margin-right:.35em;border-radius:.35em;vertical-align:.12em;text-shadow:none;letter-spacing:.02em}
.b.cz{background:#00c896;color:#04150f}.b.yt{background:#ff2b2b;color:#fff}.b.sys{background:#555;color:#fff}
html.nobadge .b.cz,html.nobadge .b.yt{display:none}
.nk{margin-right:.4em}.amt{color:#ffd54a;margin-right:.4em}
.ln img{height:1.45em;vertical-align:middle;margin:0 1px}
.ln.sys{color:#ddd;font-weight:normal;font-size:calc(12px * var(--fs))}
#inbox{display:none;position:absolute;left:4px;right:4px;bottom:4px;background:rgba(0,0,0,.82);border-radius:8px;padding:6px 8px 4px;border:2px solid #00c896}
#inbox.yt{border-color:#ff2b2b}
#tgt{font:bold 12px 'Malgun Gothic',sans-serif;color:#00e0a8;margin-bottom:3px}#inbox.yt #tgt{color:#ff6b6b}
#inp{width:100%;box-sizing:border-box;background:#111;color:#fff;border:1px solid #444;border-radius:5px;padding:6px 7px;font:14px 'Malgun Gothic',sans-serif;outline:none}
#hint{font:11px 'Malgun Gothic',sans-serif;color:#aaa;margin-top:2px}
html.idle:not(.chat):not(.edit) #list{opacity:0}
#toast{position:absolute;left:6px;bottom:6px;max-width:calc(100% - 12px);box-sizing:border-box;padding:4px 10px;border-radius:6px;background:rgba(0,0,0,.8);
 border-left:4px solid #00c896;color:#fff;font:bold calc(14px * var(--fs)) 'Malgun Gothic',sans-serif;opacity:0;transition:opacity .3s;pointer-events:none;z-index:5;
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#toast.on{opacity:1}
html.chat #toast{bottom:88px}
html.chat #inbox{display:block}
html.chat #list{bottom:84px}
html.edit body{background:rgba(0,0,0,.45);outline:2px dashed #3fd;outline-offset:-2px}
#bar,#grip{display:none}
html.edit #bar{display:flex;position:fixed;z-index:9;left:0;right:0;top:0;height:28px;align-items:center;justify-content:center;background:rgba(0,170,140,.92);color:#fff;font:12px 'Malgun Gothic',sans-serif;cursor:move}
html.edit #grip{display:block;position:fixed;z-index:9;right:0;bottom:0;width:22px;height:22px;background:linear-gradient(135deg,transparent 50%,#3fd 50%);cursor:nwse-resize}
</style></head><body>
<div id="list"></div>
<div id="inbox"><div id="tgt"></div><input id="inp" maxlength="200" autocomplete="off" spellcheck="false"><div id="hint">Enter: 보내기 · Esc: 취소</div></div>
<div id="toast"></div>
<div id="bar" class="pywebview-drag-region">끌어서 이동 · 오른쪽 아래 모서리로 크기 조절</div>
<div id="grip"></div>
<script>
const H=document.documentElement, list=document.getElementById('list'), inp=document.getElementById('inp'), inbox=document.getElementById('inbox');
const ov=window.ov={mode:'view', target:'cz', max:15};
const api=()=>window.pywebview&&window.pywebview.api;
function hue(s){let h=0;for(const ch of s)h=(h*31+ch.charCodeAt(0))>>>0;return 'hsl('+(h%360)+',75%,72%)';}
function line(m){
  const d=document.createElement('div'); d.className='ln'+(m.s==='sys'?' sys':'');
  const b=document.createElement('span'); b.className='b '+m.s; b.textContent=m.s==='cz'?'치지직':m.s==='yt'?'YT':'알림'; d.appendChild(b);
  if(m.n){const n=document.createElement('span'); n.className='nk'; n.textContent=m.n; n.style.color=m.c||hue(m.n); d.appendChild(n);}
  if(m.a){const a=document.createElement('span'); a.className='amt'; a.textContent=m.a; d.appendChild(a);}
  for(const p of (m.p||[])){
    if(typeof p==='string') d.appendChild(document.createTextNode(p));
    else if(p&&p.i&&/^https:\/\//.test(p.i)){const im=document.createElement('img'); im.src=p.i; im.alt=p.a||''; im.referrerPolicy='no-referrer'; d.appendChild(im);}
  }
  return d;
}
ov.add=function(arr,fresh){ for(const m of arr) list.appendChild(line(m)); ov.trim(); if(fresh&&arr.length) ov.ahArm(); };
// 자동 숨김: 새 채팅이 ah.sec초 동안 없으면 글자를 서서히 숨김 (입력/조정 중엔 안 숨김)
ov.ah={on:false,sec:15,t:null};
ov.ahArm=function(){ clearTimeout(ov.ah.t); ov.ah.t=null; H.classList.remove('idle');
  if(ov.ah.on && ov.mode==='view') ov.ah.t=setTimeout(()=>{ ov.ah.t=null; if(ov.ah.on && ov.mode==='view') H.classList.add('idle'); }, ov.ah.sec*1000); };
ov.toast=function(t){ const e=document.getElementById('toast'); e.textContent=t; e.classList.add('on');
  clearTimeout(ov._tt); ov._tt=setTimeout(()=>e.classList.remove('on'),2800); };
ov.trim=function(){ while(list.children.length>ov.max) list.removeChild(list.firstChild); };
ov.sys=function(text,ms){ const d=line({s:'sys',p:[text]}); list.appendChild(d); ov.trim(); if(ms) setTimeout(()=>d.remove(),ms); };
ov.cfg=function(c){ const on=!!c.auto_hide, sec=Math.max(5,Math.min(600,+c.auto_hide_sec||15));
  if(on!==ov.ah.on||sec!==ov.ah.sec){ ov.ah.on=on; ov.ah.sec=sec; ov.ahArm(); }
  ov.max=c.max_lines||15; H.style.setProperty('--op',c.opacity/100); H.style.setProperty('--fs',c.font_scale/100); H.classList.toggle('nobadge',!c.show_badge); ov.trim(); };
ov.setMode=function(m,t){
  ov.mode=m; if(t) ov.target=t;
  H.classList.toggle('chat',m==='chat'); H.classList.toggle('edit',m==='edit');
  if(m==='chat'){ inbox.classList.toggle('yt',ov.target==='yt'); document.getElementById('tgt').textContent=(ov.target==='yt'?'유튜브':'치지직')+' 채팅에 보내기';
    inp.value=''; setTimeout(()=>inp.focus(),20); setTimeout(()=>inp.focus(),200); }
  else { inp.blur(); }
  if(m==='edit' && !list.children.length){ ov.sys('(위치 조정용 예시 줄)'); }
  ov.ahArm();   // 입력/조정 중엔 타이머 멈춤, 보기 모드로 돌아오면 다시 시작
};
document.getElementById('grip').addEventListener('mousedown',e=>{ if(e.button!==0)return; e.preventDefault(); api().native_resize(); });
inp.addEventListener('keydown',e=>{
  if(ov.mode!=='chat') return;
  if(e.key==='Escape'){ e.preventDefault(); inp.value=''; api().chat_done(); }
  else if(e.key==='Enter' && !e.shiftKey && !e.isComposing && e.keyCode!==229){
    e.preventDefault(); const t=inp.value.trim(); inp.value='';
    if(t) api().send(ov.target,t); api().chat_done();
  }
});
H.style.setProperty('--op',1); H.style.setProperty('--fs',1);
window.addEventListener('pywebviewready',()=>{ try{api().ready();}catch(e){} });
</script></body></html>"""

BLANK_HTML = "<!DOCTYPE html><html><body style='font:13px sans-serif'>비어 있음</body></html>"


# ---------------------------------------------------------------- 앱
class OverlayApi:
    def __init__(self, app):
        self._app = app

    def ready(self):
        self._app.overlay_ready()

    def chat_done(self):
        self._app.exit_chat()

    def send(self, target, text):
        self._app.send_async(target, text)

    def native_resize(self):
        self._app.native_resize()

    def log(self, msg):
        log("[overlay] " + str(msg)[:300])


class SourceApi:
    def __init__(self, app, plat):
        self._app = app
        self._p = plat

    def push(self, msgs, init=False):
        self._app.on_msgs(self._p, msgs, bool(init))

    def status(self, st):
        self._app.on_src_status(self._p, st)

    def log(self, msg):
        log(f"[{self._p}] " + str(msg)[:300])


class SettingsApi:
    def __init__(self, app):
        self._app = app

    def get_state(self):
        a = self._app
        return {"cfg": a.cfg, "errors": {str(k): v for k, v in a.hk_errors.items() if k in HK_KEYS},
                "perr": sorted(k - PRESET_HID for k in a.hk_errors if k > PRESET_HID),
                "mods": list(PRESET_MODS), "rect": a.get_rect(), "st": a.src_state}

    # ---- 프리셋 / 최근 본 방송 / 지금 방송 중
    def save_preset(self, name):
        return self._app.save_preset(name)

    def preset_op(self, op, i, arg=None):
        return self._app.preset_op(op, i, arg)

    def recent_op(self, op, i):
        return self._app.recent_op(op, i)

    def get_live(self):
        return self._app.live_snapshot()

    def refresh_live(self):
        self._app.live_force.set()
        return True

    def live_touch(self):
        if time.monotonic() - self._app.live_t > 120:
            self._app.live_force.set()

    def live_connect(self, plat, item):
        return self._app.live_connect(plat, item)

    def get_status(self):
        return self._app.src_state

    def get_rect(self):
        return self._app.get_rect()

    def set_rect(self, x, y, w, h):
        try:
            self._app.set_rect(x, y, w, h)
        except (TypeError, ValueError):
            pass
        return self._app.get_rect()

    def set_source(self, plat, text):
        return self._app.set_source(plat, text)

    def capture(self, on):
        self._app.suspend_hotkeys(bool(on))

    def set_hotkey(self, key, text):
        a = self._app
        hk = parse_hotkey(text)
        if key not in HK_KEYS.values() or not hk:
            return {"ok": False, "msg": "쓸 수 없는 키예요."}
        for k in HK_KEYS.values():
            if k != key and hk == parse_hotkey(a.cfg[k]):
                return {"ok": False, "msg": "다른 단축키와 같아요."}
        if hk in a.preset_hotkey_map(ignore_main=True).values():
            return {"ok": False, "msg": f"프리셋 단축키({a.cfg['preset_hk_mod']}+숫자)와 같아요."}
        old = a.cfg[key]
        a.cfg[key] = text
        errs = a.register_hotkeys()
        if any(HK_KEYS.get(h) == key for h in errs):
            a.cfg[key] = old
            a.register_hotkeys()
            return {"ok": False, "msg": f"'{text}'는 다른 프로그램(또는 v2)이 쓰고 있어요."}
        save_config(a.cfg)
        return {"ok": True}

    def reset_hotkeys(self):
        for k in HK_KEYS.values():
            self._app.cfg[k] = DEFAULTS[k]
        save_config(self._app.cfg)
        self._app.register_hotkeys()
        return self.get_state()

    def set_value(self, key, value):
        if key in ("opacity", "max_lines", "font_scale"):
            self._app.cfg[key] = int(value)
        elif key == "auto_hide_sec":
            try:
                self._app.cfg[key] = max(5, min(600, int(float(value))))
            except (TypeError, ValueError):
                return self._app.cfg[key]
        elif key in ("show_badge", "edge_ua_login", "auto_hide"):
            self._app.cfg[key] = bool(value)
        elif key in ("preset_hotkeys", "preset_hk_mod"):
            if key == "preset_hotkeys":
                self._app.cfg[key] = bool(value)
            elif value in PRESET_MODS:
                self._app.cfg[key] = value
            save_config(self._app.cfg)
            self._app.register_hotkeys()
            return self._app.cfg[key]
        else:
            return
        save_config(self._app.cfg)
        self._app.push_cfg()
        return self._app.cfg[key]

    def set_edit(self, on):
        self._app.set_mode("edit" if on else "view")
        return on

    def toggle(self):
        self._app.toggle_visible()

    def chat(self, plat):
        self._app.enter_chat(plat)

    def login(self, plat):
        self._app.open_login(plat)

    def show_source(self, plat):
        return self._app.show_source(plat)

    def reload(self):
        self._app.reload_sources()

    def quit(self):
        self._app.quit()


class App:
    def __init__(self):
        self.cfg = load_config()
        self.events = queue.Queue()
        self.hk = HotkeyThread(self.events)
        self.hk.start()
        self.hk_errors = {}
        self.hwnd = None
        self.mode = "view"
        self.target = "cz"
        self.prev_hwnd = None
        self.visible = bool(self.cfg.get("visible", True))
        self.keyed = False
        self.lock = threading.RLock()
        self.js_lock = threading.Lock()
        self.history = collections.deque(maxlen=120)
        self.ov_ready = False
        self.login_wins = {}
        self.src_url = {"cz": "", "yt": ""}
        self.src_state = {"cz": {"url": "", "logged": None, "ok": None, "msg": ""},
                          "yt": {"url": "", "logged": None, "ok": None, "msg": ""}}
        self.src_shown = {"cz": False, "yt": False}
        self.src_hwnd = {}
        self.sending = threading.Lock()
        self.src_lock = threading.RLock()
        self.list_lock = threading.Lock()
        self.live = {"cz": {}, "yt": {}}
        self.live_t = -1e9
        self.live_busy = False
        self.live_force = threading.Event()
        self.live_lock = threading.Lock()

        # 치지직 주소
        cz = normalize_chzzk(self.cfg.get("chzzk_input"))
        self.src_url["cz"] = cz or ""
        # 유튜브: 영상 ID면 바로, 채널이면 방송 중인 영상을 찾은 뒤 엶
        kind, val = parse_youtube(self.cfg.get("youtube_input"))
        if kind == "video":
            self.src_url["yt"] = yt_chat_url(val)
        self.yt_kind, self.yt_val = kind, val

        self.overlay = webview.create_window(
            OVERLAY_TITLE, html=OVERLAY_HTML, js_api=OverlayApi(self), width=420, height=600,
            transparent=True, frameless=True, on_top=True, focus=False, easy_drag=False, shadow=False)
        # 원본 채팅 페이지 두 개: 화면 밖에 둠 (숨김 창으로 두면 치지직이 채팅을 안 그려서)
        self.off_x = user32.GetSystemMetrics(SM_XVIRTUALSCREEN) - 3000
        self.off_y = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        self.src = {}
        for p in ("cz", "yt"):
            url = self.src_url[p]
            self.src[p] = webview.create_window(
                f"{APP_ID}-원본-{PLAT_NAME[p]}", url=url or None, html=None if url else BLANK_HTML,
                js_api=SourceApi(self, p), width=440, height=760, x=self.off_x, y=self.off_y, focus=False)
            self.src_state[p]["url"] = url
        # '지금 방송 중' 목록을 불러올 도우미 창 두 개 (가벼운 페이지, 화면 밖)
        self.hp = {}
        for p in ("cz", "yt"):
            self.hp[p] = webview.create_window(
                f"{APP_ID}-도우미-{PLAT_NAME[p]}", url=HELPER_URL[p], width=320, height=240,
                x=self.off_x, y=self.off_y + 800, focus=False)
        self.settings = webview.create_window(
            APP_NAME + " - 설정", html=SETTINGS_HTML, js_api=SettingsApi(self),
            width=540, height=900, resizable=True)
        self.overlay.events.loaded += self._on_loaded
        for p in ("cz", "yt"):
            self.src[p].events.loaded += (lambda p=p: self._src_loaded(p))
            self.hp[p].events.loaded += (lambda p=p: self._stash(self.hp[p], "hp" + p))
        self.settings.events.closed += self.quit

    # ---------------- 공통
    def _ui(self, fn, win=None):
        """WinForms UI 스레드에서 실행."""
        from System import Action
        form = (win or self.overlay).native
        if form is None:
            return None
        result = {}

        def run():
            try:
                result["v"] = fn(form)
            except Exception as e:  # noqa
                log(f"ui 오류: {e!r}")
        form.Invoke(Action(run))
        return result.get("v")

    def _ov_js(self, code):
        if not self.ov_ready:
            return
        try:
            with self.js_lock:
                self.overlay.evaluate_js(code)
        except Exception as e:  # noqa
            log(f"오버레이 스크립트 오류: {e!r}")

    def start(self):
        self.prev_hwnd = user32.GetForegroundWindow()
        self.register_hotkeys()
        threading.Thread(target=self._loop, daemon=True).start()
        threading.Thread(target=self._src_loop, daemon=True).start()
        threading.Thread(target=self._yt_resolver, daemon=True).start()
        threading.Thread(target=self._live_loop, daemon=True).start()
        if not self.cfg.get("recent"):
            self.record_recent_async()
        if os.environ.get("CCO3_DEBUG"):
            threading.Thread(target=self._debug_loop, daemon=True).start()
        log("시작")

    def _debug_loop(self):
        """개발용: data 폴더의 cmd.txt 명령 실행 + 오버레이 내용 기록."""
        cmdf = os.path.join(data_dir(), "cmd.txt")
        while True:
            time.sleep(1)
            try:
                if os.path.exists(cmdf):
                    with open(cmdf, encoding="utf-8") as f:
                        cmd = f.read().strip()
                    os.remove(cmdf)
                    log(f"[debug] cmd {cmd}")
                    if cmd.startswith("insert "):      # 입력창에 넣어 보기만 하고 지움 (보내지 않음)
                        _, p, text = cmd.split(" ", 2)
                        w = self.src[p]
                        r = w.evaluate_js("window.__src ? window.__src.focusInput() : 'noscript'")
                        self._cdp(p, "Input.insertText", {"text": text})
                        time.sleep(0.5)
                        v = w.evaluate_js("window.__src.getVal()")
                        btn = w.evaluate_js("(()=>{const b=window.__src.sendBtn(); return b ? (b.outerHTML.slice(0,160)+' disabled='+b.disabled) : null})()")
                        w.evaluate_js("window.__src.clear()")
                        v2 = w.evaluate_js("window.__src.getVal()")
                        log(f"[debug] insert focus={r} val={v!r} btn={btn} after_clear={v2!r}")
                    elif cmd.startswith("chat "):
                        self.enter_chat(cmd.split()[1])
                    elif cmd == "done":
                        self.exit_chat()
                    elif cmd.startswith("set "):       # 설정값 바꾸기 (설정창과 같은 경로)
                        _, k, v = cmd.split(" ", 2)
                        log(f"[debug] set {k} -> {SettingsApi(self).set_value(k, json.loads(v))}")
                    elif cmd == "toggle":
                        self.toggle_visible()
                    elif cmd.startswith("preset "):     # preset save 이름 / preset apply 0
                        _, op, arg = cmd.split(" ", 2)
                        r = self.save_preset(arg) if op == "save" else self.preset_op(op, int(arg))
                        log(f"[debug] preset {op} -> {r}")
                    elif cmd == "live":
                        self.refresh_live_now()
                        log(f"[debug] live -> {json.dumps(self.live_snapshot(), ensure_ascii=False)[:3000]}")
                    elif cmd.startswith("liveconnect "):
                        _, p, i = cmd.split()
                        log(f"[debug] liveconnect -> {self.live_connect(p, self.live[p]['items'][int(i)])}")
                    elif cmd.startswith("mode "):
                        self.set_mode(cmd.split()[1])
                    elif cmd.startswith("js "):
                        _, p, code = cmd.split(" ", 2)
                        w = self.overlay if p == "ov" else self.src[p]
                        log(f"[debug] js -> {str(w.evaluate_js(code))[:1500]}")
                    elif cmd == "dump":
                        t = self.overlay.evaluate_js("document.getElementById('list').innerText")
                        log(f"[debug] overlay:\n{t}")
            except Exception as e:  # noqa
                log(f"[debug] 오류 {e!r}")

    # ---------------- 오버레이 창
    def _on_loaded(self):
        try:
            if not self.keyed:
                from System.Drawing import Color

                def key(f):
                    f.BackColor = Color.FromArgb(1, 1, 1)
                    f.TransparencyKey = Color.FromArgb(1, 1, 1)
                self._ui(key)
                self.keyed = True
            self.hwnd = int(self._ui(lambda f: f.Handle.ToInt64()) or 0) or None
            log(f"오버레이 hwnd={self.hwnd}")
            if not getattr(self, "_placed", False):
                self._placed = True
                threading.Thread(target=self._place, daemon=True).start()
            self._apply_style()
            if not self.visible:
                user32.ShowWindow(self.hwnd, SW_HIDE)
            if self.mode == "view" and self.prev_hwnd:
                force_foreground(self.prev_hwnd)
        except Exception as e:  # noqa
            log(f"로드 처리 오류: {e!r}")

    def overlay_ready(self):
        if self.ov_ready:
            return
        self.ov_ready = True
        self.push_cfg()
        if self.history:
            self._ov_js("ov.add(" + json.dumps(list(self.history)[-self.cfg["max_lines"]:], ensure_ascii=False) + ")")
        else:
            msgs = []
            if not self.src_url["cz"] and self.yt_kind == "none":
                msgs.append("설정창에서 치지직 / 유튜브 주소를 넣어 주세요.")
            for m in msgs:
                self._ov_js(f"ov.sys({json.dumps(m)})")
        self._ov_js(f"ov.setMode({json.dumps(self.mode)}, {json.dumps(self.target)})")

    def _place(self):
        rect = self.cfg.get("rect")
        if not (rect and len(rect) == 4):
            rect = [100, 100, 420, 600]
        x, y, w, h = [int(v) for v in rect]
        for delay in (0.3, 1.0, 2.0, 4.0):
            time.sleep(delay)
            if self.mode == "edit":
                return
            b = self._ui(lambda f: (f.Bounds.X, f.Bounds.Y, f.Bounds.Width, f.Bounds.Height))
            if b and tuple(b) != (x, y, w, h):
                self._ui(lambda f: f.SetBounds(x, y, w, h))

    def push_cfg(self):
        c = {k: self.cfg[k] for k in ("opacity", "max_lines", "font_scale", "show_badge", "auto_hide", "auto_hide_sec")}
        self._ov_js("ov.cfg(" + json.dumps(c) + ")")

    def _apply_style(self):
        h = self.hwnd
        if not h:
            return
        ex = _get_long(h, GWL_EXSTYLE) | WS_EX_LAYERED | WS_EX_TOOLWINDOW
        ex &= ~WS_EX_APPWINDOW
        if self.mode == "view":
            ex |= WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
        else:
            ex &= ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
        _set_long(h, GWL_EXSTYLE, ex)
        user32.SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    # ---------------- 원본 채팅 페이지
    def _src_loaded(self, p):
        try:
            h = int(self._ui(lambda f: f.Handle.ToInt64(), self.src[p]) or 0)
            if h and self.src_hwnd.get(p) != h:
                self.src_hwnd[p] = h
                # 작업 표시줄/Alt+Tab에 안 보이게
                ex = (_get_long(h, GWL_EXSTYLE) | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW
                _set_long(h, GWL_EXSTYLE, ex)
                if not self.src_shown[p]:
                    user32.ShowWindow(h, SW_HIDE)
                    user32.ShowWindow(h, SW_SHOWNOACTIVATE)
                    self._ui(lambda f: f.SetBounds(self.off_x, self.off_y, 440, 760), self.src[p])
                if self.prev_hwnd and self.mode == "view":
                    force_foreground(self.prev_hwnd)
            self._inject(p)
        except Exception as e:  # noqa
            log(f"원본 로드 처리 오류({p}): {e!r}")

    def _stash(self, win, key):
        """도우미 창: 작업 표시줄/Alt+Tab에 안 보이게 하고 화면 밖에 둠."""
        try:
            h = int(self._ui(lambda f: f.Handle.ToInt64(), win) or 0)
            if h and self.src_hwnd.get(key) != h:
                self.src_hwnd[key] = h
                ex = (_get_long(h, GWL_EXSTYLE) | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW
                _set_long(h, GWL_EXSTYLE, ex)
                user32.ShowWindow(h, SW_HIDE)
                user32.ShowWindow(h, SW_SHOWNOACTIVATE)
                self._ui(lambda f: f.SetBounds(self.off_x, self.off_y + 800, 320, 240), win)
                if self.prev_hwnd and self.mode == "view":
                    force_foreground(self.prev_hwnd)
        except Exception as e:  # noqa
            log(f"도우미 창 처리 오류({key}): {e!r}")

    def _inject(self, p):
        if not self.src_url[p]:
            return
        code = SOURCE_JS.replace("__P__", json.dumps(p)).replace("__N__", str(int(self.cfg["max_lines"])))
        try:
            r = self.src[p].evaluate_js(code)
            if r == "ok":
                log(f"{p}: 읽기 스크립트 넣음")
        except Exception as e:  # noqa
            log(f"{p}: 스크립트 주입 오류 {e!r}")

    def _src_loop(self):
        """페이지가 새로 고쳐지거나 이동해도 읽기 스크립트가 늘 들어 있게."""
        while True:
            time.sleep(2.5)
            for p in ("cz", "yt"):
                if not self.src_url[p] or self.src[p].native is None:
                    continue
                try:
                    has = self.src[p].evaluate_js("!!window.__src && location.href.indexOf('http') === 0")
                    if not has:
                        href = self.src[p].evaluate_js("location.href")
                        if href and str(href).startswith("http"):
                            self._inject(p)
                except Exception as e:  # noqa
                    log(f"{p}: 확인 오류 {e!r}")

    def _navigate(self, p, url):
        self.src_url[p] = url or ""
        st = self.src_state[p]
        st.update(url=url or "", logged=None, ok=None)
        win = self.src[p]

        def nav(f):
            if url:
                f.webview.CoreWebView2.Navigate(url)
            else:
                f.webview.CoreWebView2.NavigateToString(BLANK_HTML)
            return True
        if win.native is not None and self._ui(nav, win):
            return
        if url:
            win.load_url(url)
        else:
            win.load_html(BLANK_HTML)

    def on_msgs(self, p, msgs, init=False):
        # 페이지를 다시 불러올 때 다시 들어오는 '처음 N줄'은 이미 보여 준 것이면 뺌
        seen = {(h["s"], h["n"], json.dumps(h["p"], ensure_ascii=False)) for h in self.history} if init else set()
        out = []
        for m in msgs or []:
            if not isinstance(m, dict):
                continue
            item = {"s": p, "n": str(m.get("n", ""))[:60], "c": str(m.get("c", ""))[:40],
                    "a": str(m.get("a", ""))[:30], "p": m.get("p") or []}
            if init and (p, item["n"], json.dumps(item["p"], ensure_ascii=False)) in seen:
                continue
            out.append(item)
        if not out:
            return
        self.history.extend(out)
        # 처음 불러온 채팅(init)은 '새 채팅'으로 치지 않음 → 자동 숨김 타이머를 다시 켜지 않음
        self._ov_js("ov.add(" + json.dumps(out, ensure_ascii=False) + (")" if init else ", true)"))

    def on_src_status(self, p, st):
        if isinstance(st, dict):
            self.src_state[p]["logged"] = st.get("logged")
            self.src_state[p]["ok"] = st.get("ok")
            log(f"{p}: 상태 {st}")

    def set_source(self, p, text, record=True):
        with self.src_lock:
            r = self._set_source(p, text)
        if record and r.get("ok"):
            self.record_recent_async()
        return r

    def _set_source(self, p, text):
        text = (text or "").strip()
        if p == "cz":
            url = normalize_chzzk(text)
            if url is None:
                return {"ok": False, "msg": "치지직 방송 주소나 채널 ID(32자리)를 알아볼 수 없어요."}
            self.cfg["chzzk_input"] = text
            save_config(self.cfg)
            self._navigate("cz", url)
            self._ov_js(f"ov.sys({json.dumps('치지직: ' + ('채팅 연결 중…' if url else '꺼짐'))}, 4000)")
            return {"ok": True, "url": url, "msg": "적용됨" if url else "치지직 끔"}
        kind, val = parse_youtube(text)
        if kind == "bad":
            return {"ok": False, "msg": "유튜브 주소/영상 ID/@핸들을 알아볼 수 없어요."}
        self.cfg["youtube_input"] = text
        save_config(self.cfg)
        self.yt_kind, self.yt_val = kind, val
        if kind == "none":
            self._navigate("yt", "")
            self.src_state["yt"]["msg"] = ""
            return {"ok": True, "url": "", "msg": "유튜브 끔"}
        if kind == "video":
            url = yt_chat_url(val)
            self._navigate("yt", url)
            self.src_state["yt"]["msg"] = ""
            self._ov_js(f"ov.sys({json.dumps('유튜브: 채팅 연결 중…')}, 4000)")
            return {"ok": True, "url": url, "msg": "적용됨"}
        # 채널: 방송 중인 영상 찾기
        vid = None
        try:
            vid = resolve_youtube_live(val)
        except Exception as e:  # noqa
            log(f"유튜브 방송 찾기 오류: {e!r}")
        self.yt_last_check = time.monotonic()
        if vid:
            url = yt_chat_url(vid)
            self._navigate("yt", url)
            self.src_state["yt"]["msg"] = f"{val} 방송 찾음"
            self._ov_js(f"ov.sys({json.dumps('유튜브: ' + val + ' 방송 채팅 연결 중…')}, 4000)")
            return {"ok": True, "url": url, "msg": f"{val} 지금 방송 찾음"}
        self._navigate("yt", "")
        self.src_state["yt"]["msg"] = f"{val}: 지금 방송 중이 아니에요 (1분마다 다시 확인)"
        return {"ok": True, "url": "", "msg": self.src_state["yt"]["msg"]}

    def _yt_resolver(self):
        """유튜브 채널로 지정한 경우: 방송 시작/바뀜을 1분마다 확인."""
        self.yt_last_check = 0
        while True:
            try:
                if self.yt_kind == "channel" and time.monotonic() - self.yt_last_check > 60:
                    self.yt_last_check = time.monotonic()
                    vid = resolve_youtube_live(self.yt_val)
                    cur = self.src_url["yt"]
                    if vid and yt_chat_url(vid) != cur:
                        log(f"유튜브 방송 찾음: {vid}")
                        self._navigate("yt", yt_chat_url(vid))
                        self.src_state["yt"]["msg"] = f"{self.yt_val} 방송 찾음"
                        self._ov_js(f"ov.sys({json.dumps('유튜브: ' + self.yt_val + ' 방송 채팅 연결 중…')}, 4000)")
                    elif not vid and not cur:
                        self.src_state["yt"]["msg"] = f"{self.yt_val}: 지금 방송 중이 아니에요 (1분마다 다시 확인)"
            except Exception as e:  # noqa
                log(f"유튜브 방송 확인 오류: {e!r}")
            time.sleep(3)

    def reload_sources(self):
        for p in ("cz", "yt"):
            if self.src_url[p]:
                self._navigate(p, self.src_url[p])
        if self.yt_kind == "channel":
            self.yt_last_check = 0

    def show_source(self, p):
        """원본 채팅창을 화면에 꺼내 보기 / 다시 숨기기 (동의 창 누르기, 상태 확인용)."""
        h = self.src_hwnd.get(p)
        if not h:
            return False
        self.src_shown[p] = not self.src_shown[p]
        if self.src_shown[p]:
            ex = _get_long(h, GWL_EXSTYLE) & ~WS_EX_NOACTIVATE
            _set_long(h, GWL_EXSTYLE, ex)
            self._ui(lambda f: f.SetBounds(200, 120, 460, 760), self.src[p])
            force_foreground(h)
        else:
            ex = _get_long(h, GWL_EXSTYLE) | WS_EX_NOACTIVATE
            _set_long(h, GWL_EXSTYLE, ex)
            self._ui(lambda f: f.SetBounds(self.off_x, self.off_y, 440, 760), self.src[p])
        return self.src_shown[p]

    # ---------------- 보내기
    def _cdp(self, p, method, params):
        def run(f):
            f.webview.CoreWebView2.CallDevToolsProtocolMethodAsync(method, json.dumps(params))
            return True
        return self._ui(run, self.src[p])

    def send_async(self, p, text):
        threading.Thread(target=self._send, args=(p, str(text)[:200]), daemon=True).start()

    def _send(self, p, text):
        name = PLAT_NAME.get(p, p)
        with self.sending:
            try:
                r = self._send_inner(p, text)
            except Exception as e:  # noqa
                log(f"보내기 오류({p}): {e!r}")
                r = "error"
        log(f"보내기 {p}: {r}")
        msgs = {
            "ok": None,
            "nosource": f"{name} 주소가 설정되지 않았어요.",
            "noscript": f"{name} 채팅이 아직 안 열렸어요. 잠시 뒤 다시 해 보세요.",
            "noinput": f"{name} 채팅 입력창이 없어요. (설정창 [원본 보기]로 확인)",
            "nologin": f"{name}에 로그인돼 있지 않아요. 설정창에서 로그인하세요.",
            "insertfail": f"{name}: 글자를 입력창에 넣지 못했어요.",
            "stuck": f"{name}: 전송이 안 됐어요 (도배 제한/채팅 규칙 동의 필요 등). 설정창 [원본 보기]로 확인하세요.",
        }
        m = msgs.get(r, f"{name}: 보내기 오류")
        if m:
            self._ov_js(f"ov.sys({json.dumps('⚠ ' + m)}, 8000)")

    def _send_inner(self, p, text):
        if not self.src_url.get(p):
            return "nosource"
        w = self.src[p]
        r = w.evaluate_js("window.__src ? window.__src.focusInput() : 'noscript'")
        if r not in ("ok", "ok-nofocus"):
            return r or "noscript"
        # 진짜 키보드 입력처럼(신뢰된 이벤트) 글자 넣기
        self._cdp(p, "Input.insertText", {"text": text})
        val = ""
        for _ in range(6):
            time.sleep(0.1)
            val = w.evaluate_js("window.__src.getVal()") or ""
            if text in val:
                break
        if text not in val:
            w.evaluate_js(f"window.__src.jsInsert({json.dumps(text)})")
            time.sleep(0.15)
            val = w.evaluate_js("window.__src.getVal()") or ""
            if text not in val:
                w.evaluate_js("window.__src.clear()")
                return "insertfail"
        time.sleep(0.1)
        w.evaluate_js("window.__src.clickSend()")
        tj = json.dumps(text)
        for _ in range(12):
            time.sleep(0.2)
            if not (w.evaluate_js("window.__src.getVal()") or "").strip():
                return "ok"
            if w.evaluate_js(f"window.__src.posted({tj})"):   # 보내졌는데 입력창만 안 비워진 경우: 두 번 보내지 않게
                w.evaluate_js("window.__src.clear()")
                return "ok"
        log(f"보내기 {p}: 버튼 후 상태 {w.evaluate_js('window.__src.diag()')}")
        # 버튼이 안 먹으면 Enter 키
        w.evaluate_js("window.__src.input() && window.__src.input().focus()")
        for t in ("rawKeyDown", "char", "keyUp"):
            prm = {"type": t, "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13}
            if t == "char":
                prm["text"] = "\r"
            self._cdp(p, "Input.dispatchKeyEvent", prm)
        for _ in range(12):
            time.sleep(0.2)
            if not (w.evaluate_js("window.__src.getVal()") or "").strip():
                return "ok"
            if w.evaluate_js(f"window.__src.posted({tj})"):
                w.evaluate_js("window.__src.clear()")
                return "ok"
        log(f"보내기 {p}: Enter 후 상태 {w.evaluate_js('window.__src.diag()')}")
        w.evaluate_js("window.__src.clear()")
        return "stuck"

    # ---------------- 단축키
    def preset_hotkey_map(self, ignore_main=False):
        """프리셋 1~9 단축키. 기본 단축키(보이기/입력)와 겹치는 건 뺌."""
        if not self.cfg.get("preset_hotkeys"):
            return {}
        main = set() if ignore_main else {parse_hotkey(self.cfg[k]) for k in HK_KEYS.values()}
        out = {}
        for d in range(1, 10):
            hk = parse_hotkey(f"{self.cfg['preset_hk_mod']}+{d}")
            if hk and hk not in main:
                out[PRESET_HID + d] = hk
        return out

    def register_hotkeys(self):
        mapping = {hid: parse_hotkey(self.cfg[k]) for hid, k in HK_KEYS.items()}
        mapping.update(self.preset_hotkey_map())
        self.hk_errors = dict(self.hk.set_hotkeys(mapping))
        if self.hk_errors:
            log("단축키 등록 실패: " + str([self.cfg[HK_KEYS[h]] if h in HK_KEYS else f"프리셋{h - PRESET_HID}"
                                       for h in self.hk_errors]))
        return self.hk_errors

    def suspend_hotkeys(self, on):
        if on:
            self.hk.set_hotkeys({})
        else:
            self.register_hotkeys()

    def _loop(self):
        last = {}
        while True:
            try:
                hid = self.events.get(timeout=0.5)
                now = time.monotonic()
                if now - last.get(hid, 0) < 0.25:
                    continue
                last[hid] = now
                if hid == ID_TOGGLE:
                    self.toggle_visible()
                elif hid in (ID_CZ, ID_YT):
                    p = "cz" if hid == ID_CZ else "yt"
                    if self.mode == "chat" and self.target == p:
                        self.exit_chat()
                    else:
                        self.enter_chat(p)
                elif PRESET_HID < hid <= PRESET_HID + 9:
                    threading.Thread(target=self.preset_op, args=("apply", hid - PRESET_HID - 1),
                                     kwargs={"from_hotkey": True}, daemon=True).start()
            except queue.Empty:
                pass
            except Exception as e:  # noqa
                log(f"단축키 처리 오류: {e!r}")
            h = self.hwnd
            if h and not self.ov_ready and not getattr(self, "_ov_probe", False):
                self._ov_probe = True   # pywebviewready를 놓친 경우 대비
                threading.Thread(target=self._probe_overlay, daemon=True).start()
            if h and self.visible and user32.IsWindowVisible(h):
                user32.SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def _probe_overlay(self):
        try:
            time.sleep(3)
            if not self.ov_ready and self.overlay.evaluate_js("typeof window.ov === 'object' && !!window.pywebview") is True:
                log("오버레이 준비 (확인으로)")
                self.overlay_ready()
        except Exception as e:  # noqa
            log(f"오버레이 확인 오류: {e!r}")
        finally:
            self._ov_probe = False

    # ---------------- 동작
    def toggle_visible(self):
        with self.lock:
            if not self.hwnd:
                return
            if self.mode == "chat":
                self.exit_chat()
            self.visible = not self.visible
            user32.ShowWindow(self.hwnd, SW_SHOWNA if self.visible else SW_HIDE)
            if self.visible:
                self._apply_style()
                self._ov_js("ov.ahArm()")   # 다시 보이면 바로 보여 주고 자동 숨김 타이머 재시작
            self.cfg["visible"] = self.visible
            save_config(self.cfg)

    def enter_chat(self, p):
        with self.lock:
            if not self.hwnd:
                return
            if not self.src_url.get(p):
                user32.MessageBeep(0x30)
                self._ov_js(f"ov.sys({json.dumps('⚠ ' + PLAT_NAME[p] + ' 주소가 설정되지 않았어요.')}, 4000)")
                if not self.visible:
                    self.toggle_visible()
                return
            fg = user32.GetForegroundWindow()
            if fg and fg != self.hwnd:
                self.prev_hwnd = fg
            if not self.visible:
                self.visible = True
                user32.ShowWindow(self.hwnd, SW_SHOWNA)
            if self.mode == "edit":
                self.set_mode("view")
            self.mode = "chat"
            self.target = p
            self._apply_style()
            self._ov_js(f"ov.setMode('chat', {json.dumps(p)})")
            force_foreground(self.hwnd)

            def focus(f):
                f.Activate()
                wv = getattr(f, "webview", None)
                if wv is not None:
                    wv.Focus()
            self._ui(focus)
            self._ov_js(f"ov.setMode('chat', {json.dumps(p)})")
            log(f"채팅 입력 시작 {p} (이전 창={self.prev_hwnd}, 활성창={user32.GetForegroundWindow()})")

    def exit_chat(self):
        with self.lock:
            if self.mode != "chat":
                return
            self.mode = "view"
            self._ov_js("ov.setMode('view')")
            self._apply_style()
            if self.prev_hwnd and user32.IsWindow(self.prev_hwnd):
                force_foreground(self.prev_hwnd)

    def set_mode(self, mode):
        with self.lock:
            if mode == "edit":
                fg = user32.GetForegroundWindow()
                if fg and fg != self.hwnd:
                    self.prev_hwnd = fg
                if not self.visible:
                    self.toggle_visible()
            prev = self.mode
            self.mode = mode
            if (mode == "edit") != (prev == "edit"):
                self._set_keyed(mode != "edit")
            self._apply_style()
            self._ov_js(f"ov.setMode({json.dumps(mode)})")
            if mode == "view":
                self.save_rect()

    def _set_keyed(self, on):
        from System.Drawing import Color

        def f_(f):
            if on:
                f.Opacity = 1.0
                f.TransparencyKey = Color.FromArgb(1, 1, 1)
            else:
                f.TransparencyKey = Color.Empty
                f.Opacity = 0.85
            return f.Handle.ToInt64()
        h = self._ui(f_)
        if h:
            self.hwnd = int(h)

    def native_resize(self):
        if not self.hwnd or getattr(self, "_resizing", False):
            return
        self._resizing = True
        threading.Thread(target=self._resize_loop, daemon=True).start()

    def _resize_loop(self):
        try:
            x, y, w0, h0 = self.get_rect()
            pt0 = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt0))
            last = None
            while user32.GetAsyncKeyState(0x01) & 0x8000:
                pt = wintypes.POINT()
                user32.GetCursorPos(ctypes.byref(pt))
                w = max(160, w0 + pt.x - pt0.x)
                h = max(120, h0 + pt.y - pt0.y)
                if (w, h) != last:
                    last = (w, h)
                    self._ui(lambda f: f.SetBounds(x, y, w, h))
                time.sleep(0.015)
            self.save_rect()
        except Exception as e:  # noqa
            log(f"크기 조절 오류: {e!r}")
        finally:
            self._resizing = False

    def get_rect(self):
        b = self._ui(lambda f: (f.Bounds.X, f.Bounds.Y, f.Bounds.Width, f.Bounds.Height))
        return list(b) if b else self.cfg.get("rect")

    def set_rect(self, x, y, w, h):
        w, h = max(160, int(w)), max(120, int(h))
        x, y = int(x), int(y)
        self._ui(lambda f: f.SetBounds(x, y, w, h))
        self.save_rect()

    def save_rect(self):
        if not self.hwnd:
            return
        r = self.get_rect()
        if r:
            self.cfg["rect"] = [int(v) for v in r]
            save_config(self.cfg)

    # ---------------- 프리셋 / 최근 본 방송
    def toast(self, text):
        """오버레이에 잠깐 뜨는 안내 (자동 숨김 중에도 보임). 숨겨져 있으면 보이게 함."""
        if self.hwnd and not self.visible:
            self.toggle_visible()
        self._ov_js(f"ov.toast({json.dumps(text)})")

    def connect(self, cz=None, yt=None):
        """치지직/유튜브를 한꺼번에 바꿈. None이면 그쪽은 그대로. 같은 값이면 다시 불러오지 않음."""
        res = {}
        with self.src_lock:
            for p, v in (("cz", cz), ("yt", yt)):
                if v is None:
                    continue
                v = v.strip()
                cur = self.cfg["chzzk_input" if p == "cz" else "youtube_input"].strip()
                if p == "cz":
                    same = (chzzk_id(v) or "") == (chzzk_id(cur) or "")
                else:
                    same = combo_key("", v)[1] == combo_key("", cur)[1]
                if same:
                    if (v and self.src_url[p]) or (not v and not self.src_url[p]) or (p == "yt" and self.yt_kind == "channel"):
                        res[p] = {"ok": True, "msg": "그대로"}
                        continue
                res[p] = self.set_source(p, v, record=False)
        self.record_recent_async()
        return res

    def _label(self, x):
        parts = [x.get("czn") or ("치지직" if x.get("cz") else ""), x.get("ytn") or x.get("yt") or ""]
        return " + ".join(t for t in parts if t) or "-"

    def record_recent_async(self):
        cz, yt = self.cfg.get("chzzk_input", "").strip(), self.cfg.get("youtube_input", "").strip()
        threading.Thread(target=self._record_recent, args=(cz, yt), daemon=True).start()

    def _record_recent(self, cz, yt):
        if not cz and not yt:
            return
        try:
            cid = chzzk_id(cz)
            ytp, ytn = yt_info(yt)
            e = {"name": "", "cz": f"https://chzzk.naver.com/live/{cid}" if cid else "", "yt": ytp,
                 "czn": chzzk_name(cid), "ytn": ytn}
            k = combo_key(e["cz"], e["yt"])
            with self.list_lock:
                lst = [x for x in self.cfg.get("recent", []) if combo_key(x["cz"], x["yt"]) != k]
                self.cfg["recent"] = ([e] + lst)[:MAX_RECENT]
                save_config(self.cfg)
        except Exception as ex:  # noqa
            log(f"최근 목록 오류: {ex!r}")

    def save_preset(self, name, cz=None, yt=None):
        cz = (self.cfg.get("chzzk_input", "") if cz is None else cz).strip()
        yt = (self.cfg.get("youtube_input", "") if yt is None else yt).strip()
        if not cz and not yt:
            return {"ok": False, "msg": "치지직/유튜브 주소가 둘 다 비어 있어요."}
        cid = chzzk_id(cz)
        ytp, ytn = yt_info(yt)
        e = {"cz": f"https://chzzk.naver.com/live/{cid}" if cid else "", "yt": ytp, "czn": chzzk_name(cid), "ytn": ytn}
        e["name"] = (name or "").strip()[:40] or self._label(e)[:40]
        with self.list_lock:
            ps = self.cfg.get("presets", [])
            if len(ps) >= MAX_PRESETS:
                return {"ok": False, "msg": f"프리셋은 {MAX_PRESETS}개까지예요."}
            self.cfg["presets"] = ps + [e]
            save_config(self.cfg)
            n = len(self.cfg["presets"])
        hk = f" ({self.cfg['preset_hk_mod']}+{n})" if n <= 9 and self.cfg.get("preset_hotkeys") else ""
        return {"ok": True, "msg": f"'{e['name']}' 저장됨{hk}"}

    def preset_op(self, op, i, arg=None, from_hotkey=False):
        try:
            i = int(i)
        except (TypeError, ValueError):
            return {"ok": False, "msg": "잘못된 번호"}
        with self.list_lock:
            ps = list(self.cfg.get("presets", []))
            if not 0 <= i < len(ps):
                if from_hotkey:
                    self.toast(f"프리셋 {i + 1}번이 비어 있어요")
                return {"ok": False, "msg": "없는 프리셋"}
            pr = ps[i]
            if op in ("rename", "delete", "up", "down"):
                if op == "rename":
                    pr = dict(pr, name=(str(arg or "").strip()[:40] or pr["name"]))
                    ps[i] = pr
                elif op == "delete":
                    ps.pop(i)
                else:
                    j = i - 1 if op == "up" else i + 1
                    if 0 <= j < len(ps):
                        ps[i], ps[j] = ps[j], ps[i]
                self.cfg["presets"] = ps
                save_config(self.cfg)
                return {"ok": True}
        if op != "apply":
            return {"ok": False, "msg": "알 수 없는 동작"}
        log(f"프리셋 적용 {i + 1}: {pr['name']}")
        self.toast(f"▶ 프리셋 {i + 1}: {pr['name']}")
        self.connect(pr.get("cz", ""), pr.get("yt", ""))
        return {"ok": True, "msg": f"'{pr['name']}' 적용"}

    def recent_op(self, op, i):
        with self.list_lock:
            rs = list(self.cfg.get("recent", []))
        try:
            x = rs[int(i)]
        except (TypeError, ValueError, IndexError):
            return {"ok": False, "msg": "없는 항목"}
        if op == "save":
            return self.save_preset("", x["cz"], x["yt"])
        self.toast(f"▶ {self._label(x)}")
        self.connect(x.get("cz", ""), x.get("yt", ""))
        return {"ok": True, "msg": f"'{self._label(x)}' 연결"}

    # ---------------- 지금 방송 중 (치지직 팔로우 / 유튜브 구독)
    def _exec_js(self, win, code, timeout=10):
        """pywebview를 거치지 않고 WebView2에서 바로 실행 (robots.txt 같은 글자 페이지에서도 되게)."""
        from System import Action, String
        from System.Threading.Tasks import Task
        done, res = threading.Event(), {}

        def cb(task):
            try:
                if task.IsFaulted:
                    ex = task.Exception
                    res["e"] = str(ex.InnerException.Message if ex and ex.InnerException else ex)
                else:
                    res["v"] = json.loads(task.Result)
            except Exception as e:  # noqa
                res["e"] = repr(e)
            done.set()
        self._ui(lambda f: f.webview.ExecuteScriptAsync(code).ContinueWith(Action[Task[String]](cb)), win)
        if not done.wait(timeout):
            raise TimeoutError("script timeout")
        if "e" in res:
            raise RuntimeError(res["e"])
        return res.get("v")

    def _eval_async(self, win, body, timeout=25):
        """async 함수 본문을 실행하고 결과(JSON)를 기다림."""
        tok = "__lv" + uuid_hex()
        self._exec_js(win, 
            f"window.{tok}=undefined;(async()=>{{{body}\n}})()"
            f".then(v=>{{window.{tok}=JSON.stringify(v===undefined?null:v)}})"
            f".catch(e=>{{window.{tok}=JSON.stringify({{err:String((e&&e.message)||e)}})}});1")
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            time.sleep(0.4)
            v = self._exec_js(win, f"window.{tok}===undefined?null:window.{tok}")
            if v is not None:
                self._exec_js(win, f"delete window.{tok};1")
                if isinstance(v, str):
                    try:
                        v = json.loads(v)
                    except ValueError:
                        pass
                return v if isinstance(v, dict) else {"err": "결과 없음"}
        return {"err": "시간 초과"}

    def _settings_iconic(self):
        h = self.src_hwnd.get("settings")
        if not h:
            h = int(self._ui(lambda f: f.Handle.ToInt64(), self.settings) or 0)
            if not h:
                return False
            self.src_hwnd["settings"] = h
        return bool(user32.IsIconic(h))

    def _live_loop(self):
        """2분마다(설정창이 열려 있을 때) + [새로고침]을 누르면 목록을 새로 불러옴."""
        time.sleep(4)
        while True:
            try:
                force = self.live_force.wait(1.0)
                if force or (time.monotonic() - self.live_t > 120 and not self._settings_iconic()):
                    self.live_force.clear()
                    self.refresh_live_now()
            except Exception as e:  # noqa
                log(f"방송 목록 오류: {e!r}")
                time.sleep(5)

    def refresh_live_now(self):
        if not self.live_lock.acquire(blocking=False):
            return
        self.live_busy = True
        try:
            for p in ("cz", "yt"):
                w = self.hp[p]
                if w.native is None:
                    continue
                r = {}
                for attempt in range(2):
                    try:
                        href = str(self._exec_js(w, "location.href") or "")
                        if not href.startswith(HELPER_URL[p].rsplit("/", 1)[0]):
                            raise RuntimeError("helper page " + href[:80])
                        r = self._eval_async(w, LIVE_JS[p])
                        break
                    except Exception as e:  # noqa
                        log(f"방송 목록 {p} 실행 오류({attempt}): {e!r}"[:300])
                        r = {"err": str(e)[:200]}
                        self._ui(lambda f: f.webview.CoreWebView2.Navigate(HELPER_URL[p]), w)
                        time.sleep(4)
                if r.get("raw") and not getattr(self, "_raw_logged_" + p, False):
                    setattr(self, "_raw_logged_" + p, True)
                    log(f"{p} live 예시: {r['raw']}")
                r.pop("raw", None)
                items = [x for x in (r.get("items") or []) if isinstance(x, dict)][:100]
                for x in items:   # 이름 기억 (프리셋/최근 목록 표시용)
                    if p == "cz" and x.get("cid") and x.get("name"):
                        _names["cz:" + str(x["cid"])] = str(x["name"])
                    if p == "yt" and x.get("name"):
                        path = self._yt_path(x)
                        if path:
                            _names["ytc:" + path] = str(x["name"])
                        if x.get("vid"):
                            _names["ytv:" + str(x["vid"])] = (path, str(x["name"]))
                r["items"] = items
                r["t"] = time.time()
                self.live[p] = r
                log(f"방송 목록 {p}: login={r.get('login')} {len(items)}개 "
                    f"{'feed=' + str(r.get('feed')) + ' guide=' + str(r.get('guide')) if p == 'yt' else ''} "
                    f"{r.get('note') or ''} {r.get('err') or ''}")
        finally:
            self.live_t = time.monotonic()
            self.live_busy = False
            self.live_lock.release()

    @staticmethod
    def _yt_path(x):
        h = str(x.get("handle") or "")
        if h.startswith("@") or re.fullmatch(r"channel/UC[A-Za-z0-9_-]{22}", h):
            return h
        cid = str(x.get("cid") or "")
        return "channel/" + cid if re.fullmatch(r"UC[A-Za-z0-9_-]{22}", cid) else ""

    def live_snapshot(self):
        cur_yt = re.search(r"[?&]v=(" + YT_ID + ")", self.src_url["yt"] or "")
        ts = [v.get("t") for v in self.live.values() if v.get("t")]
        return {"cz": self.live["cz"], "yt": self.live["yt"], "busy": self.live_busy, "t": max(ts) if ts else 0,
                "cur": {"cz": chzzk_id(self.src_url["cz"]) or "", "yt": cur_yt.group(1) if cur_yt else "",
                        "ytc": self.yt_val if self.yt_kind == "channel" else ""}}

    def live_connect(self, p, x):
        if not isinstance(x, dict):
            return {"ok": False, "msg": "잘못된 항목"}
        name = str(x.get("name") or "")[:60]
        if p == "cz":
            cid = chzzk_id(str(x.get("cid") or ""))
            if not cid:
                return {"ok": False, "msg": "채널 ID가 없어요"}
            if name:
                _names["cz:" + cid] = name
            self.toast(f"▶ 치지직: {name or cid}")
            r = self.connect(cz=f"https://chzzk.naver.com/live/{cid}")
        else:
            vid = str(x.get("vid") or "")
            path = self._yt_path(x)
            if re.fullmatch(YT_ID, vid):
                _names["ytv:" + vid] = (path, name)
                text = f"https://www.youtube.com/watch?v={vid}"
            elif path:
                text = path     # 영상 ID를 모르면 채널로 (지금 방송을 찾아서 연결)
            else:
                return {"ok": False, "msg": "영상/채널 정보가 없어요"}
            if path and name:
                _names["ytc:" + path] = name
            self.toast(f"▶ 유튜브: {name or text}")
            r = self.connect(yt=text)
        rr = r.get(p) or {"ok": False, "msg": "?"}
        return {"ok": rr.get("ok"), "msg": f"{name}: {rr.get('msg', '')}"}

    # ---------------- 로그인
    def open_login(self, p):
        if p == "cz":
            url = self.src_url["cz"] or "https://chzzk.naver.com/"
            login = "https://nid.naver.com/nidlogin.login?url=" + urllib.parse.quote(url, safe="")
            title = "네이버 로그인 (로그인 후 이 창을 닫으세요)"
        else:
            login = ("https://accounts.google.com/ServiceLogin?service=youtube&hl=ko&continue="
                     + urllib.parse.quote("https://www.youtube.com/", safe=""))
            title = "유튜브(구글) 로그인 (로그인 후 이 창을 닫으세요)"
        old = self.login_wins.get(p)
        if old is not None:
            try:
                old.show()
                return
            except Exception:  # noqa
                self.login_wins.pop(p, None)
        win = webview.create_window(title, login, width=520, height=780)
        self.login_wins[p] = win
        state = {"ua_done": False}

        def loaded():
            # 구글이 막을 때를 위한 선택: Edge 표준 식별자로 바꿔서 다시 열기
            if p == "yt" and self.cfg.get("edge_ua_login") and not state["ua_done"]:
                state["ua_done"] = True

                def ua(f):
                    s = f.webview.CoreWebView2.Settings
                    cur = s.UserAgent
                    if "Edg/" not in cur:
                        m = re.search(r"Chrome/([\d.]+)", cur)
                        s.UserAgent = cur + f" Edg/{m.group(1) if m else '130.0.0.0'}"
                        f.webview.CoreWebView2.Navigate(login)
                    return s.UserAgent
                log(f"구글 로그인 UA: {self._ui(ua, win)}")

        def closed():
            self.login_wins.pop(p, None)
            self.live_force.set()   # 로그인했으면 방송 목록도 다시
            targets = ("cz",) if p == "cz" else ("yt",)
            for t in targets:
                if self.src_url[t]:
                    self._navigate(t, self.src_url[t])
        win.events.loaded += loaded
        win.events.closed += closed

    def quit(self):
        try:
            save_config(self.cfg)
        finally:
            for w in list(webview.windows):
                try:
                    w.destroy()
                except Exception:  # noqa
                    pass


SETTINGS_HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{font:13px 'Malgun Gothic',sans-serif;margin:0;padding:12px 16px;background:#f6f7f9;color:#222}
h1{font-size:17px;margin:4px 0 10px}
fieldset{border:1px solid #d5d8de;border-radius:8px;margin:0 0 10px;padding:8px 12px;background:#fff;min-width:0}
legend{font-weight:bold;padding:0 4px}
.row{display:flex;align-items:center;gap:8px;margin:6px 0}
.row label{width:120px;flex:none}
input[type=text]{flex:1;padding:5px 6px;border:1px solid #bbb;border-radius:4px;min-width:0}
input[type=range]{flex:1}
button{padding:5px 10px;border:1px solid #aaa;border-radius:4px;background:#fff;cursor:pointer;white-space:nowrap}
button:hover{background:#eef}
.key{min-width:120px;text-align:center;border:1px solid #bbb;border-radius:4px;padding:4px 6px;background:#fafafa}
.key.cap{background:#fff4c2;border-color:#e0b000}
.hint{color:#666;font-size:12px;line-height:1.5}
.err{color:#c00;font-size:12px}.ok{color:#080;font-size:12px}
.val{width:44px;text-align:right}
.tag{display:inline-block;font-size:11px;font-weight:bold;padding:0 6px;border-radius:4px;margin-right:4px}
.tcz{background:#00c896;color:#04150f}.tyt{background:#ff2b2b;color:#fff}
.st{font-size:12px}
.sub{display:flex;align-items:center;gap:8px;margin:8px 0 4px;font-size:13px}
.lvh{font-size:12px;font-weight:bold;margin:6px 0 2px}
.lst{max-height:190px;overflow:auto;border:1px solid #e3e5e9;border-radius:6px;background:#fcfcfd}
.it{display:flex;gap:6px;align-items:center;padding:4px 6px;border-bottom:1px solid #f0f1f3;cursor:pointer;font-size:12px}
.it:last-child{border-bottom:none}.it:hover{background:#eef5ff}.it.cur{background:#e3fbf2}
.it .no{width:14px;color:#888;font-weight:bold;text-align:center;flex:none}
.it .nm{font-weight:bold;white-space:nowrap;max-width:150px;overflow:hidden;text-overflow:ellipsis;flex:none}
.it .ti{color:#555;flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.it .vw{color:#d33;white-space:nowrap;flex:none}
.it input[type=text]{flex:none;width:140px;padding:2px 4px}
.sb{padding:1px 6px;font-size:12px}
.empty{color:#888;padding:6px 8px;font-size:12px}
hr{border:none;border-top:1px solid #e3e5e9;margin:10px 0 4px}
select{padding:3px}
</style></head><body>
<h1>치지직 + 유튜브 채팅 오버레이 3</h1>
<fieldset><legend><span class="tag tcz">치지직</span>채팅</legend>
 <div class="row"><input type="text" id="cz" placeholder="방송 주소 또는 채널 ID (비워 두면 끔)"><button onclick="setSrc('cz')">적용</button></div>
 <div id="czmsg" class="hint"></div>
 <div class="hint">로그인할 때 '로그인 상태 유지'를 켜 두면 다음에 켤 때도 유지돼요.</div>
 <div class="row"><button onclick="api().login('cz')">네이버 로그인</button><button onclick="showSrc('cz')" id="sbcz">원본 보기</button></div>
 <div class="st">상태: <b id="stcz">-</b></div>
</fieldset>
<fieldset><legend><span class="tag tyt">YT</span>유튜브 라이브 채팅</legend>
 <div class="row"><input type="text" id="yt" placeholder="라이브 주소, 영상 ID 또는 @채널핸들 (비워 두면 끔)"><button onclick="setSrc('yt')">적용</button></div>
 <div id="ytmsg" class="hint"></div>
 <div class="row"><button onclick="api().login('yt')">유튜브(구글) 로그인</button><button onclick="showSrc('yt')" id="sbyt">원본 보기</button></div>
 <div class="row"><label style="width:auto"><input type="checkbox" id="edge_ua_login"> 구글 로그인이 막히면 체크 후 다시 로그인 (Edge 식별자 사용)</label></div>
 <div class="st">상태: <b id="styt">-</b></div>
 <div class="hint">@채널핸들을 넣으면 지금 방송 중인 영상을 자동으로 찾아요(1분마다 확인).</div>
</fieldset>
<fieldset><legend>빠른 전환</legend>
 <div class="sub"><b>지금 방송 중</b><button class="sb" id="lvbtn" onclick="refreshLive()">새로고침</button><span class="hint" id="lvtime"></span></div>
 <div class="lvh"><span class="tag tcz">치지직</span>팔로우한 채널</div><div id="lv_cz" class="lst"></div>
 <div class="lvh"><span class="tag tyt">YT</span>구독한 채널</div><div id="lv_yt" class="lst"></div>
 <div id="lvmsg" class="hint">누르면 바로 그 채팅으로 연결돼요 (다른 쪽 채팅은 그대로). 2분마다 새로 불러와요.</div>
 <hr>
 <div class="sub"><b>프리셋 (즐겨찾기)</b></div>
 <div class="row"><input type="text" id="pname" maxlength="40" placeholder="이름 (비우면 채널 이름으로)"><button onclick="savePreset()">지금 설정을 프리셋으로 저장</button></div>
 <div id="plist" class="lst"></div>
 <div class="row"><label style="width:auto"><input type="checkbox" id="preset_hotkeys"> 단축키로 프리셋 1~9 전환:</label>
  <select id="preset_hk_mod"></select><span>+ 1~9</span></div>
 <div id="pmsg" class="hint"></div>
 <hr>
 <div class="sub"><b>최근 본 방송</b></div>
 <div id="rlist" class="lst"></div>
</fieldset>
<fieldset><legend>단축키</legend>
 <div class="row"><label>보이기 / 숨기기</label><span class="key" id="k_toggle_hotkey"></span><button onclick="cap('toggle_hotkey')">변경</button></div>
 <div class="row"><label>치지직 채팅 입력</label><span class="key" id="k_chat_cz_hotkey"></span><button onclick="cap('chat_cz_hotkey')">변경</button></div>
 <div class="row"><label>유튜브 채팅 입력</label><span class="key" id="k_chat_yt_hotkey"></span><button onclick="cap('chat_yt_hotkey')">변경</button></div>
 <div class="row"><button onclick="resetKeys()">기본값으로</button><span id="kmsg" class="hint"></span></div>
 <div class="hint">입력 단축키 → 입력창이 나타나고 바로 입력. Enter로 보내거나 Esc를 누르면 게임으로 돌아가요.</div>
</fieldset>
<fieldset><legend>보기</legend>
 <div class="row"><label>글자 불투명도</label><input type="range" min="20" max="100" id="opacity"><span class="val" id="v_opacity"></span></div>
 <div class="row"><label>보여줄 채팅 줄 수</label><input type="range" min="1" max="50" id="max_lines"><span class="val" id="v_max_lines"></span></div>
 <div class="row"><label>글자 크기</label><input type="range" min="60" max="200" step="5" id="font_scale"><span class="val" id="v_font_scale"></span></div>
 <div class="row"><label style="width:auto"><input type="checkbox" id="show_badge"> 줄 앞에 [치지직]/[YT] 표시</label></div>
 <div class="row"><label style="width:auto"><input type="checkbox" id="auto_hide"> 채팅 없으면 자동 숨김</label>
  <input type="number" id="auto_hide_sec" min="5" max="600" style="width:62px">초 동안 새 채팅이 없으면</div>
 <div class="hint">새 채팅이 오면 다시 나타나요. 입력창·위치 조정 중엔 숨기지 않고, 단축키로 직접 숨긴 건 그대로 유지돼요.</div>
</fieldset>
<fieldset><legend>위치 / 크기</legend>
 <div class="row"><button id="editbtn" onclick="toggleEdit()">위치·크기 조정 시작</button><button onclick="api().toggle()">보이기/숨기기</button><button onclick="api().reload()">채팅 새로고침</button></div>
 <div class="hint">조정 중에는 초록 막대를 끌어 옮기고 오른쪽 아래 모서리로 크기를 바꾼 뒤 [조정 끝]을 누르세요.</div>
 <div class="row"><label>숫자로 지정 (px)</label>X<input type="number" id="rx" style="width:62px">Y<input type="number" id="ry" style="width:62px"></div>
 <div class="row"><label></label>너비<input type="number" id="rw" style="width:62px">높이<input type="number" id="rh" style="width:62px">
  <button onclick="applyRect()">적용</button><button onclick="loadRect()">현재 값</button></div>
</fieldset>
<div class="hint">게임은 '창 전체화면(테두리 없는 창)' 모드여야 위에 보여요. 이 창은 최소화해 두세요. 닫으면 프로그램이 꺼져요.</div>
<script>
function api(){ return window.pywebview.api; }
const HK=['toggle_hotkey','chat_cz_hotkey','chat_yt_hotkey'];
let state=null, capKey=null, editing=false;
const CODE={Enter:'Enter',Space:'Space',Tab:'Tab',Backspace:'Backspace',Insert:'Insert',Delete:'Delete',Home:'Home',End:'End',PageUp:'PageUp',PageDown:'PageDown',
 ArrowLeft:'Left',ArrowRight:'Right',ArrowUp:'Up',ArrowDown:'Down',Pause:'Pause',ScrollLock:'ScrollLock',Backquote:'`',Minus:'-',Equal:'=',BracketLeft:'[',BracketRight:']',
 Backslash:'\\',Semicolon:';',Quote:"'",Comma:',',Period:'.',Slash:'/',NumpadMultiply:'NumMul',NumpadAdd:'NumPlus',NumpadSubtract:'NumMinus',NumpadDecimal:'NumDot',NumpadDivide:'NumDiv',NumpadEnter:'Enter'};
function keyName(e){ const c=e.code; if(/^Key[A-Z]$/.test(c)) return c.slice(3); if(/^Digit\d$/.test(c)) return c.slice(5);
 if(/^Numpad\d$/.test(c)) return 'Num'+c.slice(6); if(/^F\d{1,2}$/.test(c)) return c; return CODE[c]||null; }
function render(){ const c=state.cfg;
 document.getElementById('cz').value=c.chzzk_input||''; document.getElementById('yt').value=c.youtube_input||'';
 for(const k of HK){ const el=document.getElementById('k_'+k); el.textContent=c[k]; el.classList.remove('cap'); }
 for(const k of ['opacity','max_lines','font_scale']){ document.getElementById(k).value=c[k]; showVal(k); }
 for(const k of ['show_badge','edge_ua_login','auto_hide']) document.getElementById(k).checked=!!c[k];
 document.getElementById('auto_hide_sec').value=c.auto_hide_sec;
 const errs=Object.keys(state.errors||{}); document.getElementById('kmsg').innerHTML = errs.length ? '<span class="err">다른 프로그램(또는 v2)이 쓰고 있어요: '+errs.map(i=>c[HK[i-1]]).join(', ')+'</span>' : '';
 const sel=document.getElementById('preset_hk_mod'); if(!sel.options.length) for(const m of state.mods){ const o=document.createElement('option'); o.value=m; o.textContent=m; sel.appendChild(o); }
 sel.value=c.preset_hk_mod; document.getElementById('preset_hotkeys').checked=!!c.preset_hotkeys;
 const pe=state.perr||[]; if(pe.length) setP('이 프리셋 단축키는 다른 프로그램이 쓰고 있어요: '+pe.map(d=>c.preset_hk_mod+'+'+d).join(', '), false);
 renderPresets(); renderRecent(); if(live) renderLive(live);
}
// ---- 빠른 전환
function el(t,c,x){ const e=document.createElement(t); if(c) e.className=c; if(x!=null) e.textContent=x; return e; }
function sbtn(label,fn){ const b=el('button','sb',label); b.onclick=e=>{ e.stopPropagation(); fn(b); }; return b; }
function setP(t,ok){ const m=document.getElementById('pmsg'); m.className=ok?'ok':'err'; m.textContent=t||''; }
function setL(t,ok){ const m=document.getElementById('lvmsg'); m.className=ok?'ok':'err'; m.textContent=t||''; }
function desc(x){ return [x.cz?'치지직 '+(x.czn||''):'', x.yt?'YT '+(x.ytn||x.yt):''].filter(Boolean).join(' / '); }
function renderPresets(){ const c=state.cfg, box=document.getElementById('plist'); box.innerHTML='';
 if(!(c.presets||[]).length){ box.appendChild(el('div','empty','저장된 프리셋이 없어요. 위에서 주소를 적용한 뒤 저장하세요.')); return; }
 c.presets.forEach((pr,i)=>{ const r=el('div','it'); r.title=desc(pr);
  r.appendChild(el('span','no', i<9?String(i+1):'·')); const nm=el('span','nm',pr.name); r.appendChild(nm); r.appendChild(el('span','ti',desc(pr)));
  r.appendChild(sbtn('적용',()=>pop('apply',i)));
  r.appendChild(sbtn('이름',()=>{ const inp=el('input'); inp.type='text'; inp.maxLength=40; inp.value=pr.name; inp.onclick=e=>e.stopPropagation();
    let done=false; const fin=save=>{ if(done) return; done=true; if(save) pop('rename',i,inp.value); else load(); };
    inp.onkeydown=e=>{ e.stopPropagation(); if(e.key==='Enter') fin(true); else if(e.key==='Escape') fin(false); }; inp.onblur=()=>fin(true);
    nm.replaceWith(inp); inp.focus(); inp.select(); }));
  r.appendChild(sbtn('▲',()=>pop('up',i))); r.appendChild(sbtn('▼',()=>pop('down',i)));
  r.appendChild(sbtn('삭제',b=>{ if(b.dataset.arm){ pop('delete',i); return; } b.dataset.arm='1'; b.textContent='정말?'; setTimeout(()=>{ b.dataset.arm=''; b.textContent='삭제'; },3000); }));
  r.onclick=()=>pop('apply',i); box.appendChild(r); }); }
function renderRecent(){ const c=state.cfg, box=document.getElementById('rlist'); box.innerHTML='';
 if(!(c.recent||[]).length){ box.appendChild(el('div','empty','아직 없어요')); return; }
 c.recent.forEach((x,i)=>{ const r=el('div','it'); r.title=desc(x); r.appendChild(el('span','ti',desc(x)));
  r.appendChild(sbtn('연결',()=>rop('apply',i))); r.appendChild(sbtn('★ 프리셋으로',()=>rop('save',i)));
  r.onclick=()=>rop('apply',i); box.appendChild(r); }); }
async function savePreset(){ const n=document.getElementById('pname'); setP('저장 중…',true); const r=await api().save_preset(n.value); setP(r.msg,r.ok); if(r.ok) n.value=''; state=await api().get_state(); render(); }
async function pop(op,i,arg){ if(op==='apply') setP('연결 중…',true); const r=await api().preset_op(op,i,arg===undefined?null:arg); if(r&&r.msg) setP(r.msg,r.ok); state=await api().get_state(); render(); }
async function rop(op,i){ setP(op==='save'?'저장 중…':'연결 중…',true); const r=await api().recent_op(op,i); if(r&&r.msg) setP(r.msg,r.ok); state=await api().get_state(); render(); }
let live=null, liveT=-1, liveBusy=null;
function fmtV(v){ if(v==null||v==='') return ''; return typeof v==='number' ? v.toLocaleString()+'명' : String(v); }
function renderLive(L){ live=L;
 for(const p of ['cz','yt']){ const box=document.getElementById('lv_'+p); box.innerHTML=''; const d=L[p]||{}, items=d.items||[];
  if(d.login===false){ box.appendChild(el('div','empty', p==='cz' ? '네이버 로그인이 필요해요 → 위 [네이버 로그인]' : '유튜브 로그인이 필요해요 → 위 [유튜브(구글) 로그인]')); continue; }
  if(!d.t){ box.appendChild(el('div','empty','불러오는 중…')); continue; }
  if(d.err && !items.length){ box.appendChild(el('div','empty','불러오지 못했어요: '+d.err)); continue; }
  if(!items.length){ box.appendChild(el('div','empty','지금 방송 중인 채널이 없어요')); continue; }
  items.forEach((it,i)=>{ const r=el('div','it'); const cur=L.cur||{};
   if(p==='cz' ? cur.cz===it.cid : (it.vid ? cur.yt===it.vid : (cur.ytc && cur.ytc===it.handle))) r.classList.add('cur');
   r.appendChild(el('span','nm',it.name||it.handle||it.cid)); r.appendChild(el('span','ti',it.title||(it.vid?'':'(방송 중 · 채널로 연결)')));
   r.appendChild(el('span','vw',fmtV(it.viewers))); r.title=(it.name||'')+(it.title?' — '+it.title:'')+(it.cat?' ['+it.cat+']':'');
   r.onclick=()=>liveGo(p,i); box.appendChild(r); }); }
 document.getElementById('lvtime').textContent = L.busy ? '불러오는 중…' : (L.t ? '마지막: '+new Date(L.t*1000).toLocaleTimeString() : '');
}
async function liveGo(p,i){ const it=live[p].items[i]; setL((it.name||'')+' 연결 중…',true); const r=await api().live_connect(p,it); setL(r.msg,r.ok); state=await api().get_state(); render(); renderLive(await api().get_live()); }
async function refreshLive(){ await api().refresh_live(); document.getElementById('lvtime').textContent='불러오는 중…'; }
async function pollLive(){ try{ const L=await api().get_live(); if(L.t!==liveT||L.busy!==liveBusy){ liveT=L.t; liveBusy=L.busy; renderLive(L); } }catch(e){} }
function showVal(k){ const v=document.getElementById(k).value; document.getElementById('v_'+k).textContent = k==='max_lines' ? v+'줄' : v+'%'; }
async function load(){ state=await api().get_state(); render(); fillRect(state.rect); renderSt(state.st); }
async function setSrc(p){ const m=document.getElementById(p+'msg'); m.className='hint'; m.textContent='확인 중…';
 const r=await api().set_source(p, document.getElementById(p).value);
 m.className=r.ok?'ok':'err'; m.textContent=r.ok ? (r.msg + (r.url ? ' — '+r.url : '')) : r.msg; }
async function showSrc(p){ const on=await api().show_source(p); document.getElementById('sb'+p).textContent = on ? '원본 다시 숨기기' : '원본 보기'; }
function cap(k){ if(capKey) return; capKey=k; api().capture(true); const el=document.getElementById('k_'+k); el.textContent='키를 누르세요… (Esc 취소)'; el.classList.add('cap'); }
document.addEventListener('keydown', async e=>{ if(!capKey) return; e.preventDefault();
 if(e.key==='Escape'){ capKey=null; await api().capture(false); return load(); }
 const n=keyName(e); if(!n) return; const mods=[]; if(e.ctrlKey)mods.push('Ctrl'); if(e.shiftKey)mods.push('Shift'); if(e.altKey)mods.push('Alt'); if(e.metaKey)mods.push('Win');
 const k=capKey; capKey=null; await api().capture(false);
 const r=await api().set_hotkey(k,[...mods,n].join('+'));
 const m = r.ok ? '<span class="ok">변경됨</span>' : '<span class="err">'+r.msg+'</span>'; await load(); document.getElementById('kmsg').innerHTML=m; });
function fillRect(r){ if(!r) return; ['rx','ry','rw','rh'].forEach((id,i)=>document.getElementById(id).value=r[i]); }
async function loadRect(){ fillRect(await api().get_rect()); }
async function applyRect(){ const v=['rx','ry','rw','rh'].map(id=>parseInt(document.getElementById(id).value,10)); if(v.some(isNaN)) return; fillRect(await api().set_rect(...v)); }
['rx','ry','rw','rh'].forEach(id=>document.getElementById(id).addEventListener('keydown',e=>{ if(e.key==='Enter') applyRect(); }));
async function resetKeys(){ state=await api().reset_hotkeys(); render(); }
for(const k of ['opacity','max_lines','font_scale']) document.getElementById(k).addEventListener('input', e=>{ showVal(k); api().set_value(k, e.target.value); });
for(const k of ['show_badge','edge_ua_login','auto_hide']) document.getElementById(k).addEventListener('change', e=>api().set_value(k, e.target.checked));
document.getElementById('auto_hide_sec').addEventListener('change', async e=>{ const v=await api().set_value('auto_hide_sec', e.target.value); if(v!=null) e.target.value=v; });
async function toggleEdit(){ editing=!editing; await api().set_edit(editing); document.getElementById('editbtn').textContent = editing ? '조정 끝' : '위치·크기 조정 시작'; loadRect(); }
function stText(s){ if(!s.url) return [s.msg||'꺼짐','#666'];
 if(s.ok===null||s.ok===undefined) return ['연결 중…','#666'];
 if(!s.ok) return ['채팅을 못 읽고 있어요 (원본 보기로 확인)','#c00'];
 return s.logged ? ['읽는 중 · 로그인됨 (채팅 가능)','#080'] : ['읽는 중 · 로그인 안 됨 (보내려면 로그인)','#b60']; }
function renderSt(st){ for(const p of ['cz','yt']){ const [t,c]=stText(st[p]); const el=document.getElementById('st'+p); el.textContent=t+(st[p].url&&st[p].msg?' — '+st[p].msg:''); el.style.color=c; } }
async function poll(){ try{ renderSt(await api().get_status()); }catch(e){} }
document.getElementById('preset_hotkeys').addEventListener('change', async e=>{ await api().set_value('preset_hotkeys', e.target.checked); setP('',true); state=await api().get_state(); render(); });
document.getElementById('preset_hk_mod').addEventListener('change', async e=>{ await api().set_value('preset_hk_mod', e.target.value); setP('',true); state=await api().get_state(); render(); });
window.addEventListener('focus', ()=>{ try{ api().live_touch(); }catch(e){} });
window.addEventListener('pywebviewready', () => { load(); setInterval(poll, 2000); setInterval(pollLive, 2000); });
</script></body></html>"""


BROWSER_ARGS = ("--disable-background-timer-throttling --disable-renderer-backgrounding "
                "--disable-backgrounding-occluded-windows --disable-features=CalculateNativeWinOcclusion")


def main():
    kernel32.CreateMutexW(None, False, "Local\\" + APP_ID)
    if ctypes.get_last_error() == 183:
        ctypes.windll.user32.MessageBoxW(None, "이미 실행 중이에요.", APP_NAME, 0x40)
        return
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", BROWSER_ARGS)
    storage = os.path.join(data_dir(), "webview")
    copy_v2_login(storage)
    if os.environ.get("CCO3_DEBUG"):
        import faulthandler
        main._tb = open(os.path.join(data_dir(), "traceback.txt"), "w")
        faulthandler.dump_traceback_later(30, repeat=False, file=main._tb)
    app = App()
    webview.start(app.start, gui="edgechromium", private_mode=False, storage_path=storage)


if __name__ == "__main__":
    main()
