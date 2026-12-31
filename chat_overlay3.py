# -*- coding: utf-8 -*-
"""
치지직 + 유튜브 채팅 오버레이 3 (혼합형)
- 치지직 채팅과 유튜브 라이브 채팅을 한 줄기로 합쳐서, 배경 없이 글자만 게임 위에 보여줍니다.
  줄 앞에 [치지직] / [유튜브] 표시가 붙어요. 둘 중 하나만 써도 됩니다.
- 진짜 채팅 페이지 두 개를 화면 밖 창(WebView2)에 열어 두고 새 채팅을 읽어 옵니다.
- 치지직 입력 단축키(기본 Ctrl+Enter) / 유튜브 입력 단축키(기본 Ctrl+Shift+Enter)를 누르면
  입력창이 나타나고, Enter로 그 플랫폼 채팅에 보냅니다. Esc는 취소. 보낸 뒤엔 게임으로 돌아갑니다.
- 채팅을 치려면 설정창의 [네이버 로그인] / [유튜브(구글) 로그인]으로 한 번씩 로그인하세요.
"""
import collections
import ctypes
import http.server
import ipaddress
import json
import os
import queue
import re
import shutil
import socket
import socketserver
import struct
import subprocess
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
APP_VERSION = "3.10.0"
REPO = "tsoul1/chzzk-chat-overlay"
RELEASES_URL = f"https://github.com/{REPO}/releases"
APP_ID = "ChzzkChatOverlay3"
V2_ID = "ChzzkChatOverlay2"
OVERLAY_TITLE = "ChzzkChatOverlay3-View"
DEFAULTS = {
    "chzzk_input": "",       # 사용자가 넣은 치지직 주소/ID
    "youtube_input": "",     # 사용자가 넣은 유튜브 주소/영상 ID/@핸들
    "toggle_hotkey": "Alt+Q",
    "chat_cz_hotkey": "Ctrl+Enter",
    "chat_yt_hotkey": "Ctrl+Shift+Enter",
    "view_hotkey": "Ctrl+Alt+M",   # 보기 모드 바꾸기 (혼합 → 위아래 → 좌우 → 치지직만 → 유튜브만)
    "bug_hotkey": "Ctrl+Alt+B",    # '방금 이상했어' 기록 저장
    "link_hotkey": "Ctrl+Alt+L",   # 링크 보관함만 열기 / 닫기
    "link_max": 5,           # 채팅에 올라온 링크를 몇 개까지 보관할지 (넘치면 오래된 것부터 지움)
    "view_mode": "mix",
    "fair_share": True,      # 혼합 보기에서 한쪽 채팅이 몰려도 다른 쪽 줄을 최소 30%는 남김
    "opacity": 100,
    "trans_method": "auto",  # 투명 방식: auto / alpha(픽셀마다 알파) / compat(알파 + 창 섞어 그리기) / key(색 키, 예전 방식)
    "trans_good": "",        # 자동에서 지난번에 잘 된 방식
    "back_bad": False,       # 상자 배경 창이 불투명하게 나온 PC (캡처에서 숨기는 동안엔 다시 확인할 수 없어서 기억해 둠)
    "hide_capture": False,   # 게임 위 오버레이를 방송·녹화·화면 공유 등 화면 캡처에서 빼기 (내 모니터에는 보임)
    "max_lines": 15,
    "font_scale": 100,
    "show_badge": True,
    "auto_hide": False,      # 채팅이 한동안 없으면 글자를 서서히 숨김
    "auto_hide_sec": 15,
    "chat_style": "basic",   # 채팅 모양: basic(줄) / a(반투명 상자) / b(꼬리 말풍선) / c(캡슐 테두리)
    "bg_opacity": 100,       # 상자·말풍선 배경 불투명도 (0이면 배경 없음)
    "fade_old": False,       # 오래된 줄 서서히 사라지기
    "nick_color": "user",    # 닉네임 색: user(사람마다 다른 색 + 플랫폼 배지) / platform(예전처럼 플랫폼 색)
    "fade_sec": 20,
    # 방송 송출(OBS 브라우저 소스): 내 컴퓨터(127.0.0.1)에서만 열리는 채팅 페이지
    "obs_enabled": False,
    "obs_port": 18765,
    "obs_lines": 15,
    "obs_style": "follow",   # follow(오버레이 따라) / basic / a / b / c
    "obs_view": "follow",    # follow / mix / cz / yt
    "obs_fade": False,       # 송출 화면에서 오래된 줄 사라지기 (오버레이와 따로)
    "obs_fade_sec": 20,
    "obs_sharp": True,       # 송출 화면 선명한 글자 (번짐 없는 테두리)
    "obs_opacity": 100,      # 송출 화면 불투명도 (오버레이 불투명도와 따로)
    "obs_align": "left",     # 가로 정렬: left / center / right
    "obs_valign": "bottom",  # 쌓는 방향: bottom(아래부터) / top(위부터)
    # 후원 / 슈퍼챗 강조
    "don_hl": True,          # 후원·슈퍼챗·멤버십 줄을 색 띠로 강조하고 잠깐 고정
    "don_min": 0,            # 이 금액(원) 이상만 강조 (외화는 대략 원으로 바꿔서 비교)
    "don_hold": 30,          # 강조된 줄은 이 시간(초) 동안 줄 수에 밀려 지워지지 않음 (최대 3줄)
    # 필터
    "kw_self": True,         # 내 닉네임이 들어간 채팅 강조 (로그인한 계정 닉네임, 저장 안 함)
    "kw_words": [],          # 강조 단어
    "bl_words": [],          # 이 단어가 들어간 채팅 숨김
    "bl_users": [],          # 숨길 사람 [{p, u, n}] (u = 플랫폼 고유값, 없으면 닉네임으로)
    "bl_cmd": False,         # !로 시작하는 명령어 채팅 숨김
    "bl_bots": ["Nightbot", "StreamElements", "Streamlabs", "Moobot", "Fossabot"],   # 봇 닉네임 (숨김)
    "edge_ua_login": False,  # 구글 로그인이 막힐 때 Edge 표준 식별자로 로그인
    "presets": [],           # [{name, cz, yt, czn, ytn}] 즐겨찾기
    "recent": [],            # 최근 본 방송 (최대 10개)
    "preset_hotkeys": True,  # 수식키+1~9 로 프리셋 1~9 전환
    "preset_hk_mod": "Ctrl+Alt",
    "cz_enabled": True,      # [연결 해제]를 누르면 False (주소는 남겨 둠)
    "yt_enabled": True,
    "cz_was_logged": False,  # 로그인돼 있었는지 (풀렸을 때 알려 주려고)
    "yt_was_logged": False,
    "tray_tip_shown": False,
    "upd_noticed": "",       # 이 버전 새 버전 알림 풍선을 이미 띄움
    "rect": None,
    "visible": True,
}
HK_KEYS = {1: "toggle_hotkey", 2: "chat_cz_hotkey", 3: "chat_yt_hotkey", 4: "view_hotkey", 5: "bug_hotkey", 6: "link_hotkey"}
ID_TOGGLE, ID_CZ, ID_YT, ID_VIEW, ID_BUG, ID_LINK = 1, 2, 3, 4, 5, 6
VIEW_MODES = ("mix", "tb", "lr", "cz", "yt")
CHAT_STYLES = ("basic", "a", "b", "c")
NICK_COLORS = ("user", "platform")
OBS_VIEWS = ("follow", "mix", "cz", "yt")
OBS_ALIGNS = ("left", "center", "right")
OBS_VALIGNS = ("bottom", "top")
VIEW_NAME = {"mix": "혼합", "tb": "위아래 분할", "lr": "좌우 분할", "cz": "치지직만", "yt": "유튜브만"}
PLAT_NAME = {"cz": "치지직", "yt": "유튜브"}
PRESET_HID = 10          # 단축키 ID 11..19 = 프리셋 1..9
PRESET_MODS = ("Ctrl+Alt", "Ctrl+Shift", "Alt+Shift", "Ctrl+Alt+Shift")
MAX_PRESETS, MAX_RECENT = 30, 10
LINK_MAX = 30            # 링크 보관 개수 설정의 상한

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
_sig(kernel32.OpenProcess, wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_sig(kernel32.WaitForSingleObject, wintypes.DWORD, wintypes.HANDLE, wintypes.DWORD)
_sig(kernel32.CloseHandle, wintypes.BOOL, wintypes.HANDLE)
_sig(user32.GetClassNameW, ctypes.c_int, HWND, wintypes.LPWSTR, ctypes.c_int)
_sig(kernel32.QueryFullProcessImageNameW, wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))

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
    if app_id == APP_ID and os.environ.get("CCO3_DATA"):     # 테스트용: 다른 데이터 폴더
        d = os.environ["CCO3_DATA"]
        os.makedirs(d, exist_ok=True)
        return d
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
    if cfg.get("chat_style") not in CHAT_STYLES:
        cfg["chat_style"] = "basic"
    try:
        cfg["bg_opacity"] = max(0, min(100, int(cfg.get("bg_opacity", 100))))
    except (TypeError, ValueError):
        cfg["bg_opacity"] = 100
    try:
        cfg["fade_sec"] = max(5, min(120, int(cfg.get("fade_sec", 20))))
    except (TypeError, ValueError):
        cfg["fade_sec"] = 20
    cfg["fade_old"] = bool(cfg.get("fade_old", False))
    if cfg.get("trans_method") not in TRANS_METHODS:
        cfg["trans_method"] = "auto"
    if cfg.get("nick_color") not in NICK_COLORS:
        cfg["nick_color"] = "user"
    for k, lo, hi in (("obs_port", 1024, 65535), ("obs_lines", 1, 100), ("obs_fade_sec", 5, 120), ("obs_opacity", 10, 100),
                      ("link_max", 1, LINK_MAX)):
        try:
            cfg[k] = max(lo, min(hi, int(cfg.get(k, DEFAULTS[k]))))
        except (TypeError, ValueError):
            cfg[k] = DEFAULTS[k]
    cfg["hide_capture"] = bool(cfg.get("hide_capture", False))
    cfg["back_bad"] = bool(cfg.get("back_bad", False))
    cfg["obs_enabled"] = bool(cfg.get("obs_enabled", False))
    cfg["obs_fade"] = bool(cfg.get("obs_fade", False))
    cfg["obs_sharp"] = bool(cfg.get("obs_sharp", True))
    if cfg.get("obs_align") not in OBS_ALIGNS:
        cfg["obs_align"] = "left"
    if cfg.get("obs_valign") not in OBS_VALIGNS:
        cfg["obs_valign"] = "bottom"
    if cfg.get("obs_style") not in ("follow",) + CHAT_STYLES:
        cfg["obs_style"] = "follow"
    if cfg.get("obs_view") not in OBS_VIEWS:
        cfg["obs_view"] = "follow"
    for k in ("cz_enabled", "yt_enabled", "cz_was_logged", "yt_was_logged", "tray_tip_shown"):
        cfg[k] = bool(cfg.get(k, DEFAULTS[k]))
    cfg["preset_hotkeys"] = bool(cfg.get("preset_hotkeys", True))
    cfg["fair_share"] = bool(cfg.get("fair_share", True))
    if cfg.get("view_mode") not in VIEW_MODES:
        cfg["view_mode"] = "mix"
    if cfg.get("preset_hk_mod") not in PRESET_MODS:
        cfg["preset_hk_mod"] = DEFAULTS["preset_hk_mod"]
    for k, n in (("presets", MAX_PRESETS), ("recent", MAX_RECENT)):
        lst = cfg.get(k) if isinstance(cfg.get(k), list) else []
        cfg[k] = [{f: str(x.get(f) or "")[:300] for f in ("name", "cz", "yt", "czn", "ytn")}
                  for x in lst if isinstance(x, dict) and (x.get("cz") or x.get("yt"))][:n]
    for x in cfg["presets"]:
        x["name"] = x["name"][:40] or "프리셋"
    for k, lo, hi in (("don_min", 0, 10000000), ("don_hold", 5, 300)):
        try:
            cfg[k] = max(lo, min(hi, int(cfg.get(k, DEFAULTS[k]))))
        except (TypeError, ValueError):
            cfg[k] = DEFAULTS[k]
    for k in ("don_hl", "kw_self", "bl_cmd"):
        cfg[k] = bool(cfg.get(k, DEFAULTS[k]))
    for k in ("kw_words", "bl_words", "bl_bots"):
        cfg[k] = clean_words(cfg.get(k, DEFAULTS[k]))
    cfg["bl_users"] = clean_users(cfg.get("bl_users"))
    return cfg


# ---------------------------------------------------------------- 채팅 속 링크
_TLD = ("com|net|org|kr|tv|gg|io|me|be|ly|gl|app|dev|co|jp|us|uk|info|xyz|shop|store|site|link|live|cc|to|ai|wiki|page|"
        "blog|news|game|games|edu|gov")
_URL_TAIL = r"(?::\d{1,5})?(?:[/?#][^\s<>\"'`\\\x00-\x1f\x7f\u200b-\u200f\u2028-\u202e\u2060-\u206f]*)?"
# https://… 또는 (앞에 글자가 붙지 않은) youtu.be/… 처럼 주소만 적은 것. 이메일 · @가 낀 주소는 뺌
URL_RE = re.compile(
    r"(?i)(?:(?<![a-z0-9])https?://(?:[a-z0-9-]+\.)+[a-z0-9-]{2,}(?![a-z0-9@-]|\.[a-z0-9]|:[^/\s]*@)" + _URL_TAIL
    + r"|(?<![a-z0-9@._/:=%&?#+-])(?:[a-z0-9-]+\.)*[a-z0-9-]{2,}\.(?:" + _TLD + r")(?![a-z0-9@-]|\.[a-z0-9])" + _URL_TAIL + ")")
_PAIRS = {")": "(", "]": "[", "}": "{"}


def clean_url(u):
    """브라우저로 열어도 되는 http(s) 주소만 돌려줌. 아니면 ''."""
    u = str(u or "").strip()
    if not re.match(r"(?i)https?://", u):
        u = "https://" + u
    if len(u) > 2000 or re.search(r"[\s<>\"'`\\\x00-\x1f\x7f\u200b-\u200f\u2028-\u202e\u2060-\u206f]", u):
        return ""
    try:
        x = urllib.parse.urlsplit(u)
        host = (x.hostname or "").rstrip(".")
        x.port                      # 잘못된 포트면 ValueError
    except ValueError:
        return ""
    if x.scheme.lower() not in ("http", "https") or "@" in x.netloc:
        return ""
    # 유튜브가 바깥 주소를 감싼 것(redirect?q=)은 진짜 주소로
    if host in ("www.youtube.com", "youtube.com") and x.path == "/redirect":
        q = (urllib.parse.parse_qs(x.query).get("q") or [""])[0]
        return "" if re.match(r"(?i)https?://(www\.)?youtube\.com/redirect", q) else clean_url(q)
    if not re.fullmatch(r"(?i)(?:[a-z0-9_-]+\.)+[a-z0-9-]{2,}", host):
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return ""
    if re.fullmatch(r"[\d.]+", host) or host.lower().endswith((".local", ".localhost", ".internal")):
        try:                        # 공유기 같은 내 네트워크 주소는 모으지 않음
            if not ipaddress.ip_address(host).is_global:
                return ""
        except ValueError:
            return ""
    return u


def _trim_url(u):
    """문장 끝에 붙은 마침표 · 괄호 등을 뗌."""
    while u:
        c = u[-1]
        if c in ".,!?;:~…·*\"'”’》」』":
            u = u[:-1]
        elif c in _PAIRS and u.count(c) > u.count(_PAIRS[c]):
            u = u[:-1]
        else:
            break
    return u


def find_links(parts, anchors=None):
    """채팅 한 줄에서 링크를 찾음 → ([주소...], 주소 자리를 🔗로 줄인 parts).
    anchors = 페이지가 링크로 그려 둔 것 [[주소, 보이는 글]]: 유튜브처럼 글이 '…'로 잘려 있어도 진짜 주소를 앎."""
    urls, out, buf = [], [], []
    left = [(str(a[0]), str(a[1])) for a in anchors or [] if isinstance(a, (list, tuple)) and len(a) == 2 and a[1]]

    def flush():
        t = "".join(buf)
        buf.clear()
        if not t:
            return
        res, pos = [], 0
        for a in list(left):
            i = t.find(a[1], pos)
            if i < 0:
                continue
            u = clean_url(a[0])
            left.remove(a)
            if u:
                res.append(scan(t[pos:i]))
                urls.append(u)
                res.append("🔗")
                pos = i + len(a[1])
        res.append(scan(t[pos:]))
        out.append("".join(res))

    def scan(t):
        def one(m):
            raw = _trim_url(m.group(0))
            u = clean_url(raw)
            if not u:
                return m.group(0)
            urls.append(u)
            return "🔗" + m.group(0)[len(raw):]
        return URL_RE.sub(one, t)
    for x in parts or []:
        if isinstance(x, str):
            buf.append(x)
        else:
            flush()
            out.append(x)
    flush()
    return list(dict.fromkeys(urls))[:5], out


def load_links(n):
    try:
        with open(os.path.join(data_dir(), "links.json"), encoding="utf-8") as f:
            lst = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for x in lst if isinstance(lst, list) else []:
        u = clean_url(x.get("u")) if isinstance(x, dict) and x.get("u") else ""
        if u and x.get("s") in ("cz", "yt"):
            try:
                t = int(x.get("t") or 0)
            except (TypeError, ValueError):
                t = 0
            out.append({"u": u, "n": str(x.get("n") or "")[:60], "s": x["s"], "t": t})
    return out[-n:]


def save_links(links):
    p = os.path.join(data_dir(), "links.json")
    try:
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump([{k: x[k] for k in ("u", "n", "s", "t")} for x in links], f, ensure_ascii=False, indent=1)
        os.replace(p + ".tmp", p)
    except OSError as e:
        log(f"링크 저장 오류: {e!r}")


def clean_words(lst, n=200):
    out, seen = [], set()
    for w in lst if isinstance(lst, list) else []:
        w = re.sub(r"\s+", " ", str(w or "")).strip()[:40]
        if w and w.lower() not in seen:
            seen.add(w.lower())
            out.append(w)
    return out[:n]


def clean_users(lst, n=500):
    out, seen = [], set()
    for x in lst if isinstance(lst, list) else []:
        if not isinstance(x, dict) or x.get("p") not in ("cz", "yt"):
            continue
        d = {"p": x["p"], "u": str(x.get("u") or "")[:80], "n": str(x.get("n") or "")[:60].strip()}
        key = (d["p"], d["u"] or "n:" + d["n"].lower())
        if (d["u"] or d["n"]) and key not in seen:
            seen.add(key)
            out.append(d)
    return out[:n]


# 외화 슈퍼챗을 '대략 몇 원'으로 (최소 금액 비교용. 정확할 필요 없음)
FX_KRW = [("NT$", 43), ("HK$", 175), ("CA$", 1000), ("A$", 900), ("NZ$", 830), ("R$", 250), ("MX$", 75), ("US$", 1400),
          ("CHF", 1550), ("SEK", 130), ("NOK", 130), ("DKK", 200), ("PLN", 350), ("CZK", 60), ("HUF", 3.8), ("TRY", 40),
          ("INR", 17), ("IDR", 0.09), ("PHP", 24), ("THB", 40), ("MYR", 300), ("SGD", 1050), ("VND", 0.055), ("RUB", 15),
          ("₩", 1), ("원", 1), ("KRW", 1), ("$", 1400), ("USD", 1400), ("¥", 9.3), ("JPY", 9.3), ("円", 9.3), ("€", 1500),
          ("EUR", 1500), ("£", 1750), ("GBP", 1750), ("₱", 24), ("₹", 17), ("₫", 0.055), ("₽", 15), ("฿", 40), ("₺", 40)]


def amount_krw(text):
    """'₩10,000' / '$5.00' / '¥500' / 'NT$100' -> 대략 원. 모르면 숫자 그대로."""
    t = str(text or "").replace("\u00a0", " ")
    m = re.search(r"\d[\d,.\s]*", t)
    if not m:
        return 0
    num = re.sub(r"[\s,]", "", m.group(0))
    if num.count(".") > 1:
        num = num.replace(".", "")
    try:
        v = float(num)
    except ValueError:
        return 0
    up = t.upper()
    for sym, rate in FX_KRW:
        if sym.upper() in up:
            return int(v * rate)
    return int(v)


# 후원 금액(원) -> 강조 띠 색 (치지직. 유튜브는 유튜브가 준 슈퍼챗 등급 색을 씀)
def tier_color(krw):
    for lim, col in ((100000, "#E62117"), (50000, "#E91E63"), (20000, "#F57C00"), (10000, "#FFB300"),
                     (5000, "#1DE9B6"), (2000, "#00B8D4"), (1, "#1E88E5")):
        if krw >= lim:
            return col
    return "#FFC107"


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


# ---------------------------------------------------------------- 로그인 쿠키 백업 (윈도우 계정으로 암호화: DPAPI)
class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


_crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
_crypt32.CryptProtectData.argtypes = [ctypes.POINTER(_BLOB), wintypes.LPCWSTR, ctypes.POINTER(_BLOB), ctypes.c_void_p,
                                      ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_BLOB)]
_crypt32.CryptUnprotectData.argtypes = [ctypes.POINTER(_BLOB), ctypes.c_void_p, ctypes.POINTER(_BLOB), ctypes.c_void_p,
                                        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_BLOB)]
kernel32.LocalFree.argtypes = [ctypes.c_void_p]


def _dpapi(data, protect):
    buf = ctypes.create_string_buffer(data, len(data))
    src = _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _BLOB()
    fn = _crypt32.CryptProtectData if protect else _crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(src), None, None, None, None, 0x1, ctypes.byref(out))   # 0x1 = UI 없이
    if not ok:
        raise OSError(ctypes.get_last_error(), "DPAPI")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def save_secret(name, obj):
    try:
        with open(os.path.join(data_dir(), name), "wb") as f:
            f.write(_dpapi(json.dumps(obj).encode("utf-8"), True))
    except Exception as e:  # noqa
        log(f"백업 저장 오류({name}): {e!r}")


def load_secret(name):
    p = os.path.join(data_dir(), name)
    if not os.path.exists(p):
        return None
    try:
        with open(p, "rb") as f:
            return json.loads(_dpapi(f.read(), False).decode("utf-8"))
    except Exception as e:  # noqa
        log(f"백업 읽기 오류({name}): {e!r}")
        return None


def drop_secret(name):
    try:
        os.remove(os.path.join(data_dir(), name))
    except OSError:
        pass


# ---------------------------------------------------------------- 새 버전 확인
def ver_tuple(v):
    nums = re.findall(r"\d+", str(v or ""))[:3]
    return tuple(int(n) for n in nums) + (0,) * (3 - len(nums))


def current_version():
    return os.environ.get("CCO3_VERSION") or APP_VERSION    # 테스트용: 옛 버전인 척


EXE_NAME = "ChzzkChatOverlay3.exe"
ASSET_PREFIX = f"https://github.com/{REPO}/releases/download/"
DL_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


def check_latest():
    """(태그, 릴리즈 페이지, {exe 주소, sha256 주소})"""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"User-Agent": "ChzzkChatOverlay3-update-check",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    tag = str(j.get("tag_name") or "")
    url = str(j.get("html_url") or RELEASES_URL)
    if not url.startswith("https://github.com/" + REPO):
        url = RELEASES_URL
    assets = {}
    for a in j.get("assets") or []:
        u = str(a.get("browser_download_url") or "")
        if not u.startswith(ASSET_PREFIX):      # 이 저장소 릴리즈 파일만
            continue
        if a.get("name") == EXE_NAME:
            assets["exe"], assets["size"] = u, int(a.get("size") or 0)
        elif a.get("name") == EXE_NAME + ".sha256":
            assets["sha"] = u
    check_latest.assets = assets
    return tag, url


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl)
        if u.scheme != "https" or u.hostname not in DL_HOSTS:
            raise urllib.error.URLError(f"허용되지 않은 주소로 넘어감: {u.scheme}://{u.hostname}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, dest=None, progress=None, limit=300 * 1024 * 1024):
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or u.hostname not in DL_HOSTS or not url.startswith(ASSET_PREFIX):
        raise ValueError("허용되지 않은 주소")
    op = urllib.request.build_opener(_SafeRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "ChzzkChatOverlay3-updater"})
    with op.open(req, timeout=30) as r:
        fu = urllib.parse.urlparse(r.geturl())
        if fu.scheme != "https" or fu.hostname not in DL_HOSTS:
            raise ValueError("허용되지 않은 주소")
        total = int(r.headers.get("Content-Length") or 0)
        if total > limit:
            raise ValueError("파일이 너무 커요")
        got, chunks = 0, []
        f = open(dest, "wb") if dest else None
        try:
            while True:
                b = r.read(256 * 1024)
                if not b:
                    break
                got += len(b)
                if got > limit:
                    raise ValueError("파일이 너무 커요")
                if f:
                    f.write(b)
                else:
                    chunks.append(b)
                if progress:
                    progress(got, total)
        finally:
            if f:
                f.close()
        return got if dest else b"".join(chunks)


def sha256_file(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def ulog(msg):
    """업데이트 기록: 데이터 폴더(%APPDATA%/ChzzkChatOverlay3)의 update.log"""
    try:
        with open(os.path.join(data_dir(), "update.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + f"[{os.getpid()}] " + msg + "\n")
    except OSError:
        pass
    log("[업데이트] " + msg)


# ---------------------------------------------------------------- 업데이트 도우미 (새 exe가 --apply-update 로 실행됨)
_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, wintypes.LPARAM)
_sig(user32.EnumWindows, wintypes.BOOL, _EnumWindowsProc, wintypes.LPARAM)


def _proc_path(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        b = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        return b.value if kernel32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)) else ""
    finally:
        kernel32.CloseHandle(h)


def tray_windows(pid=None, path=None):
    """이 프로그램 트레이 창들 (pid / exe 경로로 골라냄 — 다른 곳에서 실행 중인 것은 건드리지 않게)"""
    out = []
    buf = ctypes.create_unicode_buffer(64)

    def cb(h, _):
        user32.GetClassNameW(h, buf, 64)
        if buf.value == "CCO3TrayWnd":
            p = wintypes.DWORD()
            user32.GetWindowThreadProcessId(h, ctypes.byref(p))
            if (pid is None or p.value == pid) and (path is None or os.path.normcase(_proc_path(p.value)) == os.path.normcase(path)):
                out.append(h)
        return True
    user32.EnumWindows(_EnumWindowsProc(cb), 0)
    return out


def ask_quit(pid):
    hs = tray_windows(pid)
    for h in hs:
        user32.PostMessageW(h, WM_APP_QUIT, 0, 0)
    return bool(hs)


def wait_pid(pid, sec):
    h = kernel32.OpenProcess(0x00100000, False, pid)     # SYNCHRONIZE
    if not h:
        return True     # 이미 없음
    try:
        return kernel32.WaitForSingleObject(h, int(sec * 1000)) == 0
    finally:
        kernel32.CloseHandle(h)


def _start(exe, env_add):
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1", **env_add)
    for k in ("CCO3_RESTARTED", "CCO3_VERSION"):
        env.pop(k, None)
    return subprocess.Popen([exe], env=env, close_fds=True, cwd=os.path.dirname(exe),
                            creationflags=0x00000008 | 0x00000200)


def _health_ok(token, sec):
    p = os.path.join(data_dir(), "update_health.json")
    end = time.monotonic() + sec
    while time.monotonic() < end:
        try:
            with open(p, encoding="utf-8") as f:
                if json.load(f).get("token") == token:
                    return True
        except (OSError, ValueError):
            pass
        time.sleep(1)
    return False


def apply_update(target, pid, token, new_ver):
    """1) 실행 중인 것을 정상 종료(--quit과 같음) 2) 기존 exe를 .prev.exe로 백업 3) 새 exe로 바꿔서 실행
    4) 45초 안에 정상 신호가 없으면 새 것을 끄고 백업으로 되돌려 다시 실행."""
    me = sys.executable
    prev = target[:-4] + ".prev.exe"
    ulog(f"도우미 시작: {me} -> {target} (pid {pid}, v{new_ver})")
    try:
        if not target.lower().endswith(".exe") or not os.path.isfile(target):
            ulog("대상 exe가 없음 → 중단")
            return 2
        time.sleep(1.0)
        # 그 pid + 같은 exe로 실행 중인 것(스스로 다시 시작해서 pid가 바뀐 경우 포함)을 모두 정상 종료
        end = time.monotonic() + 90
        asked = set()
        for rnd in range(2):            # 두 번째: 막 다시 켜지던 것이 있으면 그것도
            while True:
                hs = tray_windows(pid) + tray_windows(path=target)
                for h in hs:
                    if h not in asked:
                        asked.add(h)
                        user32.PostMessageW(h, WM_APP_QUIT, 0, 0)
                if not hs and wait_pid(pid, 0.5):
                    break
                if time.monotonic() > end:
                    ulog("90초 안에 꺼지지 않음 → 업데이트 중단 (강제 종료 안 함)")
                    return 3
                time.sleep(0.5)
            if rnd == 0:
                time.sleep(4)
        ulog(f"실행 중이던 것 정상 종료됨 (종료 요청 {len(asked)}번)")
        time.sleep(2.5)       # 내장 브라우저 하위 프로세스가 정리될 시간
        for i in range(20):
            try:
                if os.path.exists(prev):
                    os.remove(prev)
                os.replace(target, prev)
                break
            except OSError as e:
                if i == 19:
                    ulog(f"기존 exe 백업 실패 {e!r} → 기존 것 다시 실행")
                    _start(target, {})
                    return 4
                time.sleep(1)
        try:
            shutil.copy2(me, target)
        except OSError as e:
            ulog(f"새 exe 복사 실패 {e!r} → 되돌림")
            os.replace(prev, target)
            _start(target, {})
            return 5
        if sha256_file(me) != sha256_file(target):
            ulog("복사한 파일이 다름 → 되돌림")
            os.replace(prev, target)
            _start(target, {})
            return 6
        ulog(f"바꿈 (백업: {os.path.basename(prev)}) → 새 버전 실행")
        p = _start(target, {"CCO3_UPDATE_TOKEN": token, "CCO3_UPDATED_TO": new_ver})
        if _health_ok(token, 60):
            ulog(f"새 버전 v{new_ver} 정상 실행 확인 → 끝")
            return 0
        ulog("새 버전이 60초 안에 정상 신호를 안 보냄 → 되돌림")
        for w in tray_windows(path=target):       # 바꾼 exe로 실행된 것만 끔
            user32.PostMessageW(w, WM_APP_QUIT, 0, 0)
        try:
            p.wait(25)
        except subprocess.TimeoutExpired:
            ulog("새 버전이 안 꺼져서 강제 종료")
            p.kill()
            p.wait(10)
        time.sleep(2.5)
        for i in range(20):
            try:
                os.replace(prev, target)
                break
            except OSError as e:
                if i == 19:
                    ulog(f"되돌리기 실패 {e!r} — {prev} 를 {os.path.basename(target)} 로 직접 바꿔 주세요")
                    return 7
                time.sleep(1)
        _start(target, {"CCO3_UPDATE_FAILED": new_ver})
        ulog("이전 버전으로 되돌려 다시 실행함")
        return 8
    except Exception as e:  # noqa
        ulog(f"도우미 오류 {e!r}")
        return 9


# ---------------------------------------------------------------- 트레이 아이콘 (Win32 Shell_NotifyIcon)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH), ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", HWND), ("uID", wintypes.UINT), ("uFlags", wintypes.UINT),
                ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON), ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD), ("szInfo", wintypes.WCHAR * 256),
                ("uVersion", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wintypes.HICON)]


shell32 = ctypes.WinDLL("shell32", use_last_error=True)
_sig(shell32.Shell_NotifyIconW, wintypes.BOOL, wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW))
_sig(shell32.ExtractIconExW, wintypes.UINT, wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.HICON),
     ctypes.POINTER(wintypes.HICON), wintypes.UINT)
_sig(user32.DefWindowProcW, LRESULT, HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_sig(user32.RegisterClassW, wintypes.ATOM, ctypes.POINTER(WNDCLASSW))
_sig(user32.CreateWindowExW, HWND, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
     ctypes.c_int, ctypes.c_int, ctypes.c_int, HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p)
_sig(user32.DestroyWindow, wintypes.BOOL, HWND)
_sig(user32.RegisterWindowMessageW, wintypes.UINT, wintypes.LPCWSTR)
_sig(user32.CreatePopupMenu, wintypes.HMENU)
_sig(user32.AppendMenuW, wintypes.BOOL, wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR)
_sig(user32.TrackPopupMenu, wintypes.BOOL, wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     HWND, ctypes.c_void_p)
_sig(user32.DestroyMenu, wintypes.BOOL, wintypes.HMENU)
_sig(user32.PostMessageW, wintypes.BOOL, HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_sig(user32.LoadIconW, wintypes.HICON, wintypes.HINSTANCE, ctypes.c_void_p)
_sig(user32.LoadImageW, wintypes.HANDLE, wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int,
     ctypes.c_int, wintypes.UINT)
_sig(user32.PostQuitMessage, None, ctypes.c_int)
_sig(user32.TranslateMessage, wintypes.BOOL, ctypes.POINTER(wintypes.MSG))
_sig(user32.DispatchMessageW, LRESULT, ctypes.POINTER(wintypes.MSG))
_sig(kernel32.GetModuleHandleW, wintypes.HMODULE, wintypes.LPCWSTR)

WM_TRAY, WM_CLOSE, WM_DESTROY, WM_NULL = 0x8002, 0x0010, 0x0002, 0x0000
WM_APP_QUIT = 0x8003
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
TRAY_OPEN, TRAY_TOGGLE, TRAY_QUIT, TRAY_UPDATE = 1, 2, 3, 4


def app_icon_path():
    """exe면 exe 안의 아이콘, 아니면 옆의 app.ico."""
    if getattr(sys, "frozen", False):
        return sys.executable
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
    return p if os.path.exists(p) else ""


class Tray(threading.Thread):
    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self.hwnd = None
        self.ready = threading.Event()
        self._proc = WNDPROC(self._wndproc)   # 참조 유지 (GC 방지)
        self._nid = None

    def _icon(self):
        path = app_icon_path()
        if path:
            small = wintypes.HICON()
            if path.lower().endswith(".ico"):
                h = user32.LoadImageW(None, path, 1, 16, 16, 0x10)
                if h:
                    return h
            elif shell32.ExtractIconExW(path, 0, None, ctypes.byref(small), 1) and small.value:
                return small
        return user32.LoadIconW(None, ctypes.c_void_p(32512))

    def run(self):
        try:
            hinst = kernel32.GetModuleHandleW(None)
            wc = WNDCLASSW()
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = "CCO3TrayWnd"
            user32.RegisterClassW(ctypes.byref(wc))
            self.hwnd = user32.CreateWindowExW(0, "CCO3TrayWnd", "CCO3Tray", 0, 0, 0, 0, 0, None, None, hinst, None)
            self.msg_recreate = user32.RegisterWindowMessageW("TaskbarCreated")
            self._add()
        except Exception as e:  # noqa
            log(f"트레이 시작 오류: {e!r}")
        finally:
            self.ready.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _add(self):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self._icon()
        nid.szTip = f"채팅 오버레이 v{APP_VERSION}"
        self._nid = nid
        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            log("트레이 아이콘 추가 실패")

    def balloon(self, title, text, kind=""):
        self.balloon_kind = kind
        return self._balloon(title, text)

    def _balloon(self, title, text):
        if not self._nid:
            return
        nid = self._nid
        nid.uFlags = NIF_INFO
        nid.szInfoTitle = title[:63]
        nid.szInfo = text[:255]
        nid.dwInfoFlags = 0x1   # NIIF_INFO
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP

    def remove(self):
        if self._nid:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid))
            self._nid = None
        if self.hwnd:
            user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    def _menu(self):
        m = user32.CreatePopupMenu()
        user32.AppendMenuW(m, 0, TRAY_OPEN, "설정 열기")
        user32.AppendMenuW(m, 0, TRAY_TOGGLE, "오버레이 숨기기" if self.app.visible else "오버레이 보이기")
        u = self.app.update or {}
        if u.get("state") == "new" and u.get("can"):
            user32.AppendMenuW(m, 0, TRAY_UPDATE, f"지금 업데이트 (v{u.get('ver')})")
        user32.AppendMenuW(m, 0x800, 0, None)   # 구분선
        user32.AppendMenuW(m, 0, TRAY_QUIT, "종료")
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(m, 0x0100 | 0x0002 | 0x0080, pt.x, pt.y, 0, self.hwnd, None)  # RETURNCMD|RIGHTBUTTON|NONOTIFY
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(m)
        if cmd:
            self.command(int(cmd))

    def command(self, cmd):
        fn = {TRAY_OPEN: self.app.show_settings, TRAY_TOGGLE: self.app.toggle_visible, TRAY_QUIT: self.app.quit,
              TRAY_UPDATE: self.app.start_update}.get(cmd)
        if fn:
            threading.Thread(target=fn, daemon=True).start()

    def _wndproc(self, hwnd, msg, wp, lp):
        try:
            if msg == WM_TRAY:
                ev = lp & 0xFFFF
                if ev in (0x0202, 0x0203):        # 왼쪽 클릭/더블클릭: 설정 열기
                    self.command(TRAY_OPEN)
                elif ev == 0x0405 and getattr(self, "balloon_kind", "") == "update":   # 알림 풍선 클릭: 설정 열기
                    self.command(TRAY_OPEN)
                elif ev == 0x0405 and getattr(self.app, "last_bug", None):   # 알림 풍선 클릭: 버그 기록 폴더
                    threading.Thread(target=self.app.open_bug, daemon=True).start()
                elif ev == 0x0205:                # 오른쪽 클릭: 메뉴
                    self._menu()
                return 0
            if msg == WM_APP_QUIT:                # ChzzkChatOverlay3.exe --quit : 정상 종료 (로그인 쿠키 저장됨)
                self.command(TRAY_QUIT)
                return 0
            if msg == getattr(self, "msg_recreate", -1) and self._nid is not None:   # 탐색기가 다시 켜짐
                self._add()
                return 0
            if msg == WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception as e:  # noqa
            log(f"트레이 오류: {e!r}")
        return user32.DefWindowProcW(hwnd, msg, wp, lp)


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
  const S = window.__src = {P: P, N: N, seen: new WeakSet(), ids: new Set(), started: false, q: [], logged: null, ok: null};
  const api = () => (window.pywebview && window.pywebview.api) || null;
  // 이모티콘 주소: 늦게 불러오는 이미지(data-src / srcset)도. https 주소만 (data:·blob:은 글자(alt)로)
  S.imgSrc = function(c) {
    const cand = [c.currentSrc, c.getAttribute('src'), c.dataset && (c.dataset.src || c.dataset.original || c.dataset.lazySrc)];
    const ss = c.getAttribute('srcset') || c.getAttribute('data-srcset') || '';
    if (ss) { const l = ss.split(',').map(x => x.trim().split(/\s+/)[0]).filter(Boolean); if (l.length) cand.push(l[l.length - 1]); }
    for (let s of cand) { if (!s) continue; if (s.startsWith('//')) s = 'https:' + s; if (/^https:\/\//.test(s)) return s; }
    return '';
  };
  const hex = n => { n = Number(n); return isFinite(n) && n ? '#' + ((n >>> 0) & 0xffffff).toString(16).padStart(6, '0') : ''; };
  function parts(el) {
    const out = [];
    (function walk(n) {
      for (const c of n.childNodes) {
        if (c.nodeType === 3) { if (c.nodeValue) out.push(c.nodeValue); }
        else if (c.nodeType === 1) {
          if (c.tagName === 'IMG') {
            const s = S.imgSrc(c);
            if (s) out.push({i: s, a: c.alt || c.getAttribute('shared-tooltip-text') || ''}); else if (c.alt) out.push(c.alt);
          } else if (!/^(STYLE|SCRIPT)$/.test(c.tagName) && (c.tagName !== 'BUTTON' || c.querySelector('img'))) walk(c);   // 치지직 이모티콘은 버튼 안 IMG
        }
      }
    })(el);
    return out;
  }
  // 링크로 그려진 글: [진짜 주소, 보이는 글] (유튜브는 보이는 글을 '…'로 자름). 해시태그 · 멘션은 뺌
  const links = el => [...el.querySelectorAll('a[href]')].filter(a => /^https?:/.test(a.href) && /[^\s.]\.[^\s.]|:\/\//.test(a.textContent))
    .slice(0, 5).map(a => [a.href.slice(0, 4000), a.textContent.slice(0, 2000)]);
  const txt = ps => ps.map(x => typeof x === 'string' ? x : '').join('').trim();
  if (P === 'cz') {
    // 일반 채팅 + 후원 줄(닉네임에 _is_donation_ 이 붙은 상자). column-reverse: DOM 맨 앞이 최신
    S.items = () => [...document.querySelectorAll('[class*="_chatting_message_"], [class*="_is_donation_"]')]
      .map(e => /_is_donation_/.test(e.className) ? ((e.closest('[class*="_item_"]') || {}).firstElementChild || null) : e)
      .filter((e, i, a) => e && a.indexOf(e) === i).reverse();
    // 치지직 메시지 원본(React props의 chatMessage): user(아이디 해시) + time(서버 시각, ms) = 바뀌지 않는 고유 번호
    S.cm = el => {
      try {
        const k = Object.keys(el).find(k => k.startsWith('__reactFiber'));
        let f = k && el[k];
        for (let i = 0; i < 6 && f; i++, f = f.return) { const p = f.memoizedProps; if (p && p.chatMessage) return p.chatMessage; }
      } catch (e) {}
      return null;
    };
    S.meta = el => {
      const m = S.cm(el);
      if (!m) return {id: '', t: 0, u: ''};
      const t = +m.time || 0;
      const id = (m.user && t) ? m.user + '_' + t : String(m.key || '').replace(/_[0-9a-f-]{36}$/i, '');
      return {id: id.slice(0, 120), t: t, u: String(m.user || '').slice(0, 80)};
    };
    S.key = el => S.meta(el).id || null;
    // 후원(type 10) 등 일반 채팅이 아닌 줄: 화면 모양 대신 원본 데이터(chatMessage)에서 읽음
    //   extras.payAmount(치즈 = 원), donationType(CHAT/VIDEO/MISSION…), extras.emojis({id: 이미지 주소}), profile.nickname
    S.special = (el, cm) => {
      const ex = (cm.extras && typeof cm.extras === 'object') ? cm.extras : (() => { try { return JSON.parse(cm.originalExtras || cm.extras || '{}'); } catch (e) { return {}; } })();
      const prof = (cm.profile && typeof cm.profile === 'object') ? cm.profile : {};
      const n = String(prof.nickname || ex.nickname || (ex.isAnonymous ? '익명의 후원자' : '') || '').trim();
      const emo = ex.emojis || {}, p = [];
      String(cm.content || cm.msg || '').split(/(\{:[^:{}]+:\})/).forEach(s => {
        const m = /^\{:([^:{}]+):\}$/.exec(s);
        if (m && emo[m[1]] && /^https:\/\//.test(emo[m[1]])) p.push({i: emo[m[1]], a: m[1]}); else if (s) p.push(s);
      });
      const amt = +ex.payAmount || 0;
      let x = '', a = '';
      if (amt > 0 || cm.type === 10) {
        x = 'don';
        const kind = {VIDEO: '영상', MISSION: '미션', MISSION_PARTICIPATION: '미션'}[String(ex.donationType || '').toUpperCase()] || '';
        a = (amt ? amt.toLocaleString('ko-KR') + '치즈' : '후원') + (kind ? ' · ' + kind : '');
      } else if (ex.month || ex.tierName || ex.tierNo) {
        x = 'sub';
        if (!p.length) p.push((ex.month ? ex.month + '개월 ' : '') + '구독');
      } else return null;                 // 모르는 종류는 건너뜀 (시스템 알림 등)
      if (!n || (!p.length && !a)) return null;
      const mt = S.meta(el);
      const col = cm.displayNicknameColor && cm.displayNicknameColor.dark;
      return {n: n, c: /^#[0-9a-f]{6}$/i.test(col || '') ? col : '', p: p, a: a, x: x, id: mt.id, t: mt.t, u: ex.isAnonymous ? '' : mt.u};
    };
    S.extract = el => {
      const cm0 = S.cm(el);
      if (cm0 && cm0.type !== undefined && cm0.type !== 1 && !/_chatting_message_/.test(el.className)) {
        const r = S.special(el, cm0);
        return r || {skip: true};
      }
      const nk = el.querySelector('[class*="_nickname_"] [class*="_text_"]') || el.querySelector('[class*="_nickname_"]');
      const ce = el.querySelector('[class*="_nickname_"][style*="color"]');
      const te = [...el.children].find(c => /_text_/.test(c.className));
      if (!nk || !te) return null;
      const p = parts(te);
      if (!p.length) return null;
      const mt = S.meta(el);
      return {n: nk.textContent.trim(), c: ce ? ce.style.color : '', p: p, l: links(te), id: mt.id, t: mt.t, u: mt.u};
    };
    // 로그인하면 입력창이 PRE(contenteditable)로 바뀜. 로그인 전엔 textarea(_not_login_)
    S.input = () => document.querySelector('pre[class*="_input_"], [class*="_input_"][contenteditable]:not([contenteditable="false"])')
                 || document.querySelector('textarea[class*="_input_"]');
    S.isLogged = () => { const e = S.input(); return !!(e && !/not_login/.test(e.className) && !e.disabled && (e.isContentEditable || e.tagName === 'TEXTAREA')); };
    S.sendBtn = () => document.querySelector('button[class*="_send_button_"]');
  } else {
    S.items = () => [...document.querySelectorAll('yt-live-chat-item-list-renderer #items > *')];
    S.data = el => { try { return el.data || (el.__data && el.__data.data) || null; } catch (e) { return null; } };
    S.key = el => el.id || ((S.data(el) || {}).id) || null;
    S.extract = el => {
      const tag = el.tagName;
      const gift = /SPONSORSHIPS-GIFT-PURCHASE/.test(tag);
      if (!/TEXT-MESSAGE|PAID-MESSAGE|PAID-STICKER|MEMBERSHIP-ITEM/.test(tag) && !gift) return {skip: true};
      const ne = el.querySelector('#author-name');
      const me = el.querySelector('#message');
      const amt = el.querySelector('#purchase-amount, #purchase-amount-chip');
      const p = me ? parts(me) : [];
      const a = amt ? amt.textContent.trim() : '';
      const d = S.data(el) || {};
      // 슈퍼챗 / 슈퍼 스티커 / 멤버십: x = 종류, bc = 유튜브가 정한 등급 색
      let x = '', bc = '';
      if (/PAID-MESSAGE/.test(tag)) { x = 'don'; bc = hex(d.bodyBackgroundColor) || hex(d.headerBackgroundColor); }
      else if (/PAID-STICKER/.test(tag)) {
        x = 'stk'; bc = hex(d.backgroundColor) || hex(d.moneyChipBackgroundColor);
        const si = el.querySelector('#sticker img, #sticker-container img, yt-img-shadow#sticker img');
        const s = si ? S.imgSrc(si) : '';
        if (s) p.push({i: s, a: si.alt || '', z: 'stk'});
      } else if (/MEMBERSHIP/.test(tag) || gift) {
        x = 'mem'; bc = '#0F9D58';
        if (!p.length) { const h = el.querySelector('#header-subtext, #primary-text'); if (h && h.textContent.trim()) p.push(h.textContent.trim()); }
      }
      if (!ne || (!p.length && !a && !x)) return null;
      const t = el.getAttribute('author-type') || '';
      const us = +d.timestampUsec || 0;
      return {n: ne.textContent.trim(), c: t === 'owner' ? '#ffd600' : t === 'moderator' ? '#5e84f1' : t === 'member' ? '#2ba640' : '', p: p, l: me ? links(me) : [], a: a, x: x, bc: bc,
              id: String(d.id || el.id || '').slice(0, 120), t: us ? Math.floor(us / 1000) : 0,
              u: String(d.authorExternalChannelId || '').slice(0, 80)};
    };
    S.input = () => document.querySelector('yt-live-chat-text-input-field-renderer #input[contenteditable]')
                 || document.querySelector('yt-live-chat-message-input-renderer #input[contenteditable]');
    S.isLogged = () => !!S.input();
    // 내 닉네임 (입력창 위에 보이는 내 이름) — '내 닉네임 강조'용
    S.me = () => { const e = document.querySelector('yt-live-chat-message-input-renderer #author-name, yt-live-chat-message-input-renderer #author-name-chip');
      return e ? e.textContent.trim().slice(0, 60) : ''; };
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
      m.ta = Date.now();                // 이 페이지에서 읽은 시각 (버그 기록용)
      fresh.push(m);                    // 중복 거르기는 프로그램 쪽에서 고유 번호로 함
    }
    if (S.ids.size > 3000) S.ids = new Set([...S.ids].slice(-1500));
    let init = false;
    if (!S.started) { S.started = true; init = true; S.q.push(...fresh.slice(-S.N)); }   // 처음 열었을 때 쌓여 있던 채팅은 마지막 N줄만
    else S.q.push(...fresh);
    if (S.q.length && api()) { const b = S.q.splice(0); try { api().push(b, init); } catch (e) {} }
  };
  S.status = function() {
    const logged = S.isLogged(), ok = S.items().length > 0 || !!S.input() || !!document.querySelector('textarea, yt-live-chat-item-list-renderer');
    let me = S.myName || '';
    if (logged && P === 'yt') me = S.me();
    if (logged && P === 'cz' && !S.myName && !S.meBusy && Date.now() - (S.meT || 0) > 60000) {   // 내 네이버(치지직) 닉네임
      S.meBusy = true; S.meT = Date.now();
      fetch('https://comm-api.game.naver.com/nng_main/v1/user/getUserStatus', {credentials: 'include'})
        .then(r => r.json()).then(j => { const n = j && j.content && j.content.nickname; if (n) S.myName = String(n).slice(0, 60); })
        .catch(() => {}).finally(() => { S.meBusy = false; });
    }
    if (!logged) me = '';
    if (logged !== S.logged || ok !== S.ok || me !== S.meSent) { S.logged = logged; S.ok = ok; S.meSent = me; try { api().status({logged: logged, ok: ok, me: me}); } catch (e) {} }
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
    return items.some(el => { const m = S.extract(el); return m && !m.skip && !S.before.has(S.key(el) || el) && txt(m.p).replace(/\s+/g, ' ') === t.trim().replace(/\s+/g, ' '); });
  };
  // 보내기 직전에 이미 있던 줄: 같은 글(같은 링크)을 다시 보낼 때 예전 줄을 '보내졌다'고 착각하지 않게
  S.before = new Set();
  S.markBefore = function() { S.before = new Set(S.items().map(el => S.key(el) || el)); };
  // 치지직: 링크가 든 글을 보내면 "외부 링크가 포함되어 있습니다" 확인 창(취소 / 등록하기)이 떠야 보내짐.
  // 클래스 이름은 자주 바뀌어서 글자로 찾음. 버튼 둘과 안내 글이 다 있는 이 창만 건드림 (규칙 동의 등 다른 창은 그대로)
  S.linkDlg = function(yes) {
    if (P !== 'cz') return false;
    const vis = e => e.getClientRects().length > 0, label = e => e.textContent.replace(/\s+/g, '');
    const btns = [...document.querySelectorAll('button, [role=button]')].filter(vis);
    for (const ok of btns.filter(b => label(b) === '등록하기')) {
      for (let box = ok.parentElement, i = 0; box && box !== document.body && i < 6; box = box.parentElement, i++) {
        const no = btns.find(b => box.contains(b) && label(b) === '취소');
        if (!no) continue;
        if (box.contains(S.input())) break;
        if (!/외부링크가포함/.test(label(box))) continue;
        (yes ? ok : no).click();
        return true;
      }
    }
    return false;
  };
  S.diag = function() {
    const b = S.sendBtn();
    const dl = [...document.querySelectorAll('[role=dialog],[role=alertdialog],[class*="_modal_"],[class*="_dialog_"],[class*="_agree"],[class*="popup_layer"],[class*="_tooltip_"]')]
      .filter(e => e.getClientRects().length > 0).map(e => e.innerText.replace(/\s+/g, ' ').slice(0, 120));
    return 'btn=' + (b ? ('disabled=' + b.disabled) : 'none') + ' val=' + JSON.stringify((S.getVal() || '').slice(0, 40)) + ' dialogs=' + JSON.stringify(dl);
  };
  S.clickSend = function() { const b = S.sendBtn(); if (b && !b.disabled) { b.click(); return true; } return false; };
  S.clear = function() { const e = S.input(); if (!e) return; e.focus();
    if (e.tagName === 'TEXTAREA') { Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(e, ''); e.dispatchEvent(new Event('input', {bubbles: true})); }
    else { document.execCommand('selectAll'); document.execCommand('delete'); } };
  let timer = null;
  new MutationObserver(() => { if (!timer) timer = setTimeout(() => { timer = null; S.scan(); }, 250); })
    .observe(document.documentElement, {childList: true, subtree: true});
  S.beat = Date.now();
  setInterval(() => { S.beat = Date.now(); S.scan(); S.status(); }, 1000);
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

# ---------------------------------------------------------------- 상자·말풍선 배경 창 (진짜 반투명)
# 오버레이 창은 색 키(1,1,1) 투명이라 반투명 픽셀이 검게 굳음. 그래서 상자 배경만 따로, 픽셀마다 알파가 있는
# 레이어드 창(UpdateLayeredWindow)에 그려서 오버레이 바로 뒤에 붙임. 클릭은 통과.
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


_sig(user32.GetDC, wintypes.HDC, HWND)
_sig(user32.ReleaseDC, ctypes.c_int, HWND, wintypes.HDC)
_sig(gdi32.CreateCompatibleDC, wintypes.HDC, wintypes.HDC)
_sig(gdi32.DeleteDC, wintypes.BOOL, wintypes.HDC)
_sig(gdi32.SelectObject, wintypes.HGDIOBJ, wintypes.HDC, wintypes.HGDIOBJ)
_sig(gdi32.DeleteObject, wintypes.BOOL, wintypes.HGDIOBJ)
_sig(user32.UpdateLayeredWindow, wintypes.BOOL, HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
     ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT), wintypes.DWORD,
     ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD)
_sig(user32.GetWindowRect, wintypes.BOOL, HWND, ctypes.POINTER(wintypes.RECT))
_sig(user32.GetWindow, HWND, HWND, wintypes.UINT)


# ---------------------------------------------------------------- 투명 처리 (v3.8.2)
# alpha: 픽셀마다 알파 (DWM 유리 + WebView2 투명 배경). 색에 기대지 않음.
# key:   예전 방식. 바탕색(1,1,1)과 '똑같은' 색만 투명 → 색이 조금이라도 바뀌는 PC에서는 온통 검게 보임.
# compat: alpha와 같고 창 전체를 254/255로 섞어 그리게 함 (100%일 때만 불투명해지는 PC용).
# 어느 쪽이든 정말 비쳐 보이는지는 오버레이 바로 뒤에 작은 점을 두 가지 색으로 놓고 화면에서 읽어 확인함.
dwmapi = ctypes.WinDLL("dwmapi")
_sig(dwmapi.DwmExtendFrameIntoClientArea, ctypes.c_long, HWND, ctypes.c_void_p)
_sig(dwmapi.DwmGetWindowAttribute, ctypes.c_long, HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
_sig(dwmapi.DwmSetWindowAttribute, ctypes.c_long, HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
_sig(user32.SetLayeredWindowAttributes, wintypes.BOOL, HWND, wintypes.DWORD, ctypes.c_ubyte, wintypes.DWORD)
_sig(user32.PrintWindow, wintypes.BOOL, HWND, wintypes.HDC, wintypes.UINT)
_sig(user32.RedrawWindow, wintypes.BOOL, HWND, ctypes.c_void_p, wintypes.HANDLE, wintypes.UINT)
_sig(user32.DestroyWindow, wintypes.BOOL, HWND)
_sig(user32.MonitorFromWindow, wintypes.HANDLE, HWND, wintypes.DWORD)
_sig(gdi32.GetPixel, wintypes.DWORD, wintypes.HDC, ctypes.c_int, ctypes.c_int)
_sig(gdi32.CreateCompatibleBitmap, wintypes.HANDLE, wintypes.HDC, ctypes.c_int, ctypes.c_int)
_sig(gdi32.BitBlt, wintypes.BOOL, wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD)
_sig(gdi32.CreateDIBSection, wintypes.HANDLE, wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
     ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD)
_sig(gdi32.CreateSolidBrush, wintypes.HANDLE, wintypes.DWORD)
_sig(user32.FillRect, ctypes.c_int, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.HANDLE)
_sig(gdi32.CreateDCW, wintypes.HDC, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p)
_sig(gdi32.GetICMProfileW, wintypes.BOOL, wintypes.HDC, ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR)
_sig(user32.SetWindowDisplayAffinity, wintypes.BOOL, HWND, wintypes.DWORD)
_sig(user32.GetWindowDisplayAffinity, wintypes.BOOL, HWND, ctypes.POINTER(wintypes.DWORD))
WDA_NONE, WDA_EXCLUDEFROMCAPTURE = 0x0, 0x11
TRANS_METHODS = ("auto", "alpha", "compat", "key")
TRANS_ORDER = ("alpha", "compat", "key")      # '자동'이 써 보는 순서
TRANS_NAME = {"alpha": "알파", "compat": "호환", "key": "색 키"}
KEY_RGB = (1, 1, 1)
PROBE_A, PROBE_B = (60, 60, 60), (150, 150, 150)


def system_backdrop(h):
    """윈도우가 창 뒤에 깔아 주는 배경(Mica) 종류. 1 = 없음. 윈도우 10 등 모르면 None."""
    v = wintypes.DWORD()
    return None if dwmapi.DwmGetWindowAttribute(h, 38, ctypes.byref(v), 4) else v.value     # 38 = DWMWA_SYSTEMBACKDROP_TYPE


def no_system_backdrop(h):
    """Mica 끄기. pywebview는 윈도우 앱 색이 '어둡게'면 모든 창에 Mica를 켜는데, 그러면 투명한 곳이 온통 (32,32,32)로 막힘."""
    v = wintypes.DWORD(1)
    dwmapi.DwmSetWindowAttribute(h, 38, ctypes.byref(v), 4)


def capture_hide_supported():
    """윈도우 10 2004(빌드 19041)부터. 그 전 버전에서는 캡처에 검은 네모로 찍혀서 쓰지 않음."""
    return sys.getwindowsversion().platform_version[2] >= 19041


def capture_hidden(h):
    v = wintypes.DWORD()
    return bool(h and user32.GetWindowDisplayAffinity(h, ctypes.byref(v)) and v.value == WDA_EXCLUDEFROMCAPTURE)


def set_capture_hidden(h, on):
    """창을 화면 캡처에서 빼기 / 되돌리기. 됐으면 True."""
    if capture_hidden(h) == on:
        return True
    ok = bool(user32.SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE if on else WDA_NONE))
    err = ctypes.get_last_error()
    ok = ok and capture_hidden(h) == on
    log(f"캡처에서 숨기기 hwnd={h} {'켬' if on else '끔'} → {'됨' if ok else f'실패 (오류 {err})'}")
    return ok


def _rgb(c):
    return (c & 255, c >> 8 & 255, c >> 16 & 255)


def screen_pixel(x, y):
    """화면에 실제로 보이는 색. 못 읽으면 None."""
    sdc = user32.GetDC(None)
    mdc = gdi32.CreateCompatibleDC(sdc)
    bm = gdi32.CreateCompatibleBitmap(sdc, 1, 1)
    old = gdi32.SelectObject(mdc, bm)
    try:
        if not gdi32.BitBlt(mdc, 0, 0, 1, 1, sdc, x, y, 0x00CC0020):
            return None
        c = gdi32.GetPixel(mdc, 0, 0)
        return None if c == 0xFFFFFFFF else _rgb(c)
    finally:
        gdi32.SelectObject(mdc, old)
        gdi32.DeleteObject(bm)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(None, sdc)


def window_pixels(h, pts):
    """창이 스스로 그린 색 (PrintWindow). 기록용."""
    r = wintypes.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    w, ht = r.right - r.left, r.bottom - r.top
    sdc = user32.GetDC(None)
    mdc = gdi32.CreateCompatibleDC(sdc)
    bm = gdi32.CreateCompatibleBitmap(sdc, max(1, w), max(1, ht))
    old = gdi32.SelectObject(mdc, bm)
    try:
        if not user32.PrintWindow(h, mdc, 2):      # PW_RENDERFULLCONTENT
            return []
        return [_rgb(gdi32.GetPixel(mdc, x - r.left, y - r.top)) for x, y in pts]
    finally:
        gdi32.SelectObject(mdc, old)
        gdi32.DeleteObject(bm)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(None, sdc)


def covered_by_other(h, x, y):
    """오버레이보다 위에 있는 보통 창이 그 점을 덮고 있는지 (다른 오버레이 같은 투명 창은 빼고)."""
    w, n = user32.GetWindow(h, 3), 0        # 3 = GW_HWNDPREV
    while w and n < 300:
        n += 1
        if user32.IsWindowVisible(w) and not user32.IsIconic(w) and not _get_long(w, GWL_EXSTYLE) & WS_EX_LAYERED:
            r, ck = wintypes.RECT(), wintypes.DWORD()
            user32.GetWindowRect(w, ctypes.byref(r))
            if r.left <= x < r.right and r.top <= y < r.bottom:
                dwmapi.DwmGetWindowAttribute(w, 14, ctypes.byref(ck), 4)    # 14 = DWMWA_CLOAKED
                if not ck.value:
                    return True
        w = user32.GetWindow(w, 3)
    return False


def probe_transparency(h, behind=None, at=None, top=8):
    """behind = 점을 놓을 자리(이 창 바로 뒤, 기본은 오버레이), at = 볼 자리(창 안 좌표), top = 맨 윗줄 점의 높이.
    {'v'': 'ok'|'opaque'|'unknown', 'pts': [...], 'why'}: 오버레이 뒤의 점이 비쳐 보이는지."""
    r = wintypes.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    w, ht = r.right - r.left, r.bottom - r.top
    pts = [(r.left + 8, r.top + top), (r.right - 12, r.top + top), (r.left + w // 2, r.top + top),
           (r.right - 12, r.top + max(top, ht // 3)), (r.left + 8, r.top + max(top, ht // 3)), (r.left + w // 2, r.top + max(top, ht // 2))]
    if at is not None:
        pts = [(r.left + x, r.top + y) for x, y in at]
    S = 4
    ex = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | 0x8
    pw = user32.CreateWindowExW(ex, "Static", "ChzzkChatOverlay3-Probe", 0x80000000, r.left, r.top, S, S,
                                None, None, kernel32.GetModuleHandleW(None), None)
    if not pw:
        return {"v": "unknown", "why": "probe window", "pts": []}
    sdc = user32.GetDC(None)
    mdc = gdi32.CreateCompatibleDC(sdc)
    bm = gdi32.CreateCompatibleBitmap(sdc, S, S)
    old = gdi32.SelectObject(mdc, bm)
    out, flat, follow, why = [], [], 0, ""

    def put(rgb, x, y):
        br = gdi32.CreateSolidBrush(rgb[0] | rgb[1] << 8 | rgb[2] << 16)
        user32.FillRect(mdc, ctypes.byref(wintypes.RECT(0, 0, S, S)), br)
        gdi32.DeleteObject(br)
        bf = BLENDFUNCTION(0, 0, 255, 0)
        user32.UpdateLayeredWindow(pw, sdc, ctypes.byref(wintypes.POINT(x - 1, y - 1)), ctypes.byref(wintypes.SIZE(S, S)),
                                   mdc, ctypes.byref(wintypes.POINT(0, 0)), 0, ctypes.byref(bf), 2)
        user32.SetWindowPos(pw, behind or h, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | 0x40)   # 바로 뒤
        time.sleep(0.05)
        return screen_pixel(x, y)
    try:
        for x, y in pts:
            if covered_by_other(h, x, y):
                why = "covered"
                continue
            a, b = put(PROBE_A, x, y), put(PROBE_B, x, y)
            if a is None or b is None:
                why = "capture"
                continue
            out.append({"at": [x - r.left, y - r.top], "a": a, "b": b})
            if sum(b) - sum(a) >= 90:       # 뒤의 점이 바뀐 만큼 화면도 바뀜 = 투명
                follow += 1
            elif max(abs(p - q) for p, q in zip(a, b)) <= 6:
                flat.append(a)
        # 일부만 불투명한 경우도 있어서 여러 점을 다 봄. 글자에 가린 점 하나쯤은 괜찮음
        same = max((sum(max(abs(p - q) for p, q in zip(c, d)) <= 3 for d in flat) for c in flat), default=0)
        v = "opaque" if same >= 2 or len(flat) >= 3 else "ok" if follow else "unknown"
        return {"v": v, "pts": out, "why": why}
    finally:
        user32.DestroyWindow(pw)
        gdi32.SelectObject(mdc, old)
        gdi32.DeleteObject(bm)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(None, sdc)


def display_info():
    """모니터마다 HDR · 색 프로필 · 배율 (버그 기록용)."""
    hdr = {}
    try:
        np, nm = wintypes.UINT(), wintypes.UINT()
        user32.GetDisplayConfigBufferSizes(2, ctypes.byref(np), ctypes.byref(nm))       # 2 = 켜진 화면만
        paths, modes = (ctypes.c_ubyte * (72 * np.value))(), (ctypes.c_ubyte * (64 * nm.value))()
        if user32.QueryDisplayConfig(2, ctypes.byref(np), paths, ctypes.byref(nm), modes, None) == 0:
            raw = bytes(paths)
            for i in range(np.value):
                p = raw[i * 72:(i + 1) * 72]
                nb = ctypes.create_string_buffer(struct.pack("<II", 1, 84) + p[0:12], 84)          # 장치 이름
                cb = ctypes.create_string_buffer(struct.pack("<II", 9, 32) + p[20:32], 32)         # 고급 색(HDR)
                if user32.DisplayConfigGetDeviceInfo(nb) == 0:
                    name = nb.raw[20:84].decode("utf-16-le").split("\0")[0]
                    if user32.DisplayConfigGetDeviceInfo(cb) == 0:
                        v, _, bpc = struct.unpack("<III", cb.raw[20:32])
                        hdr[name] = {"hdr_supported": bool(v & 1), "advanced_color_on": bool(v & 2),
                                     "wide_color": bool(v & 4), "bits": bpc}
    except Exception as e:  # noqa
        hdr["err"] = repr(e)
    out = []
    try:
        from System.Windows.Forms import Screen
        for s in Screen.AllScreens:
            b, name = s.Bounds, str(s.DeviceName).split("\0")[0]
            d = {"name": name, "rect": [b.X, b.Y, b.Width, b.Height], "primary": bool(s.Primary), **hdr.get(name, {})}
            dc = gdi32.CreateDCW(None, name, None, None)
            if dc:
                n, buf = wintypes.DWORD(520), ctypes.create_unicode_buffer(520)
                if gdi32.GetICMProfileW(dc, ctypes.byref(n), buf):
                    d["icc"] = os.path.basename(buf.value)
                gdi32.DeleteDC(dc)
            out.append(d)
    except Exception as e:  # noqa
        out.append({"err": repr(e)})
    if "err" in hdr:
        out.append({"hdr_err": hdr["err"]})
    return out


class Backdrop(threading.Thread):
    hold = False        # 투명 확인 중엔 창 순서를 건드리지 않음

    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self.hwnd = None
        self.ok = False
        self.bad = False          # 이 창이 불투명하게 나오는 PC → 숨기고 상자를 오버레이 창 안에서 그림
        self.checked = None       # 확인 결과 (None = 아직)
        self.want = None          # (css 너비, css 높이, [상자...])  ← 오버레이 JS가 보냄
        self.lock = threading.Lock()
        self.ev = threading.Event()
        self._proc = WNDPROC(lambda h, m, w, l: user32.DefWindowProcW(h, m, w, l))
        self.shown = False
        self._drawn = None
        self._zt = 0.0
        self._err = 0

    def set(self, w, h, boxes):
        with self.lock:
            self.want = (float(w or 1), float(h or 1), boxes or [])
        self.ev.set()

    def poke(self):
        self.ev.set()

    def run(self):
        try:
            hinst = kernel32.GetModuleHandleW(None)
            wc = WNDCLASSW()
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = "CCO3BackWnd"
            user32.RegisterClassW(ctypes.byref(wc))
            ex = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | 0x8   # 0x8 = TOPMOST
            self.hwnd = user32.CreateWindowExW(ex, "CCO3BackWnd", "ChzzkChatOverlay3-Back", 0x80000000,  # WS_POPUP
                                               0, 0, 1, 1, None, None, hinst, None)
            self.ok = bool(self.hwnd)
            log(f"배경 창 hwnd={self.hwnd}")
        except Exception as e:  # noqa
            log(f"배경 창 만들기 오류: {e!r}")
        if self.ok:
            try:
                self.app.on_backdrop_ready()
            except Exception:  # noqa
                pass
        msg = wintypes.MSG()
        while not self.app.quitting:
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            self.ev.wait(0.25)
            self.ev.clear()
            if not self.ok:
                continue
            try:
                self._sync()
            except Exception as e:  # noqa
                self._err += 1
                if self._err <= 5:
                    log(f"배경 창 오류: {e!r}")

    def _hide(self):
        if self.shown:
            user32.ShowWindow(self.hwnd, SW_HIDE)
            self.shown = False
        self._drawn = None

    def _sync(self):
        a = self.app
        ov = a.hwnd
        with self.lock:
            want = self.want
        # 기본 모양은 상자가 없지만 후원/강조 줄은 물든 상자를 그림 (상자 목록이 비면 숨김)
        if self.bad or not (ov and user32.IsWindowVisible(ov) and a.mode != "edit" and want and want[2]):
            return self._hide()
        r = wintypes.RECT()
        user32.GetWindowRect(ov, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
        if w <= 0 or h <= 0:
            return self._hide()
        key = (r.left, r.top, w, h, id(want))
        if key != self._drawn:
            self._draw(r.left, r.top, w, h, want)
            self._drawn = key
        now = time.monotonic()
        if not self.shown:
            user32.SetWindowPos(self.hwnd, ov, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | 0x40)  # SHOWWINDOW
            self.shown = True
            self._zt = now
        elif now - self._zt > 0.5 and not self.hold:
            self._zt = now
            if user32.GetWindow(ov, 2) != self.hwnd:   # 2 = GW_HWNDNEXT: 오버레이 바로 뒤에 있게
                user32.SetWindowPos(self.hwnd, ov, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    def free_points(self):
        """상자가 없는(= 완전히 비쳐야 하는) 자리 몇 곳. 창 안 좌표."""
        with self.lock:
            want = self.want
        if not (self.shown and self._drawn and want):
            return []
        W, H = self._drawn[2:4]
        sx, sy = W / max(1.0, want[0]), H / max(1.0, want[1])
        rc = [(b[0] * sx - 3, b[1] * sy - 3, (b[0] + b[2]) * sx + 3, (b[1] + b[3]) * sy + 3) for b in want[2]]
        xs = (3, W - 4, W // 2, W // 4, W * 3 // 4)
        top = self.app.strip_px()       # 맨 위 링크 띠 자리는 뺌
        out = [(x, H * i // 12) for i in range(1, 12) for x in xs
               if H * i // 12 > top and not any(l <= x <= r and t <= H * i // 12 <= b for l, t, r, b in rc)]
        return out[::max(1, len(out) // 6)][:6]

    def _draw(self, x0, y0, W, H, want):
        from System.Drawing import Bitmap, Graphics, Color, SolidBrush, RectangleF, Rectangle
        from System.Drawing.Imaging import PixelFormat, ImageLockMode
        from System.Drawing.Drawing2D import GraphicsPath, SmoothingMode
        sx, sy = W / max(1.0, want[0]), H / max(1.0, want[1])
        bmp = Bitmap(W, H, PixelFormat.Format32bppPArgb)
        g = Graphics.FromImage(bmp)
        g.SmoothingMode = SmoothingMode.AntiAlias
        g.Clear(Color.FromArgb(255 if os.environ.get("CCO3_BACK_BREAK") else 0, 0, 0, 0))    # 테스트용: 일부러 불투명하게
        for b in want[2]:
            try:
                x, y, w, h, r1, r2, r3, r4, ct, cb, R, G, B, A = [float(v) for v in b[:14]]
            except (TypeError, ValueError):
                continue
            X, Y, Wd, Hd = x * sx, y * sy, w * sx, h * sy
            if Wd < 1 or Hd < 1:
                continue
            p = GraphicsPath()

            def arc(ax, ay, rr, start):
                d = max(0.02, 2 * rr * sx)
                p.AddArc(float(ax), float(ay), float(d), float(d), float(start), 90.0)
                return d
            d = max(0.02, 2 * r2 * sx)
            arc(X, Y, r1, 180.0)
            arc(X + Wd - d, Y, r2, 270.0)
            d = max(0.02, 2 * r3 * sx)
            arc(X + Wd - d, Y + Hd - d, r3, 0.0)
            d = max(0.02, 2 * r4 * sx)
            arc(X, Y + Hd - d, r4, 90.0)
            p.CloseFigure()
            g.SetClip(RectangleF(0.0, float(ct * sy), float(W), float(max(0.0, (cb - ct) * sy))))
            br = SolidBrush(Color.FromArgb(max(0, min(255, int(A * 255 + 0.5))), int(R), int(G), int(B)))
            g.FillPath(br, p)
            br.Dispose()
            p.Dispose()
        g.Dispose()
        # 알파가 그대로 남게 32비트 그림(DIB)을 직접 만들어 옮김 (GetHbitmap은 알파 보존이 보장되지 않음)
        bi = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, W, -H, 1, 32, 0, 0, 0, 0, 0, 0), 44)
        bits = ctypes.c_void_p()
        sdc = user32.GetDC(None)
        hb = gdi32.CreateDIBSection(sdc, bi, 0, ctypes.byref(bits), None, 0)
        if not hb:
            user32.ReleaseDC(None, sdc)
            bmp.Dispose()
            raise OSError("CreateDIBSection")
        d = bmp.LockBits(Rectangle(0, 0, W, H), ImageLockMode.ReadOnly, PixelFormat.Format32bppPArgb)
        ctypes.memmove(bits, d.Scan0.ToInt64(), W * H * 4)      # 32비트라 줄 간격 = 너비 × 4
        bmp.UnlockBits(d)
        bmp.Dispose()
        mdc = gdi32.CreateCompatibleDC(sdc)
        old = gdi32.SelectObject(mdc, hb)
        try:
            bf = BLENDFUNCTION(0, 0, 255, 1)   # AC_SRC_OVER, 255, AC_SRC_ALPHA
            user32.UpdateLayeredWindow(self.hwnd, sdc, ctypes.byref(wintypes.POINT(x0, y0)),
                                       ctypes.byref(wintypes.SIZE(W, H)), mdc, ctypes.byref(wintypes.POINT(0, 0)),
                                       0, ctypes.byref(bf), 2)   # ULW_ALPHA
        finally:
            gdi32.SelectObject(mdc, old)
            gdi32.DeleteDC(mdc)
            user32.ReleaseDC(None, sdc)
            gdi32.DeleteObject(hb)


# ---------------------------------------------------------------- 오버레이 화면 (자체 페이지)
OVERLAY_HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:transparent;overflow:hidden;font-family:'Malgun Gothic','맑은 고딕',sans-serif}
#wrap{transition:opacity .5s ease;position:absolute;left:0;right:0;top:0;bottom:0;display:flex;flex-direction:row;overflow:hidden}
.pane{flex:1 1 0;min-width:0;min-height:0;display:none;flex-direction:column;justify-content:flex-end;overflow:hidden;padding:4px 6px;box-sizing:border-box}
html.v-mix #list,html.v-tb #pcz,html.v-tb #pyt,html.v-lr #pcz,html.v-lr #pyt,html.v-cz #pcz,html.v-yt #pyt{display:flex}
html.v-tb #wrap{flex-direction:column;gap:8px}html.v-lr #wrap{gap:12px}
.ln{color:#fff;font-weight:bold;font-size:calc(14px * var(--fs));line-height:1.35;margin:1px 0;word-break:break-word;opacity:var(--op);
 text-shadow:-1px -1px 0 #000,1px -1px 0 #000,-1px 1px 0 #000,1px 1px 0 #000,0 0 4px #000}
.b{display:inline-block;font-size:.68em;line-height:1.5;padding:0 .4em;margin-right:.35em;border-radius:.35em;vertical-align:.12em;text-shadow:none;letter-spacing:.02em}
.b.sys{background:#555;color:#fff}
/* 플랫폼 배지: 닉네임 앞 18×18 둥근 네모 (치 / 유) */
.b.cz,.b.yt{width:calc(18px * var(--fs));height:calc(18px * var(--fs));padding:0;font-size:calc(11px * var(--fs));line-height:calc(18px * var(--fs));
 text-align:center;font-weight:bold;border-radius:calc(5px * var(--fs));vertical-align:calc(1px * var(--fs));letter-spacing:0;box-sizing:border-box;flex:none}
.b.cz{background:#3BE0A0;color:#0b1f17}.b.yt{background:#E5413A;color:#fff}
html.nobadge .b.cz,html.nobadge .b.yt{display:none}
.nk{margin-right:.4em}.amt{color:#ffd54a;margin-right:.4em}
.ln img{height:1.45em;vertical-align:middle;margin:0 1px}
.ln.sys{color:#ddd;font-weight:normal;font-size:calc(12px * var(--fs))}
.dt{display:none}
/* 오래된 줄 서서히 사라지기: 불투명도 설정(--op)에서 0까지 1초 동안 */
.ln.gone{opacity:0 !important;transition:opacity 1s ease}
/* 채팅 모양 A/B/C. 상자 배경은 뒤에 있는 반투명 창(진짜 반투명)이 그림. 위치 조정 중이나 그 창이 없을 땐 여기서 그림(html.cssbg) */
html.st-a .ln:not(.sys),html.st-b .ln:not(.sys),html.st-c .ln:not(.sys){align-self:flex-start;max-width:100%;box-sizing:border-box}
html.st-a .ln:not(.sys){padding:calc(7px * var(--fs)) calc(12px * var(--fs));border-radius:10px;margin:0 0 8px}
html.st-a .nk,html.st-c .nk{margin-right:.5em}
html.st-a .ln[data-s=cz] .nk,html.st-c .ln[data-s=cz] .nk{color:#3BE0A0 !important}
html.st-a .ln[data-s=yt] .nk,html.st-c .ln[data-s=yt] .nk{color:#FF7A72 !important}
html.st-b .ln:not(.sys){display:flex;flex-direction:column;align-items:flex-start;margin:0 0 12px}
html.st-b .ln:not(.sys) .hd{display:flex;align-items:center;gap:5px;font-size:calc(12px * var(--fs));color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.9);margin:0 0 3px 2px}
html.st-b .ln:not(.sys) .dt{display:inline-block;width:7px;height:7px;border-radius:50%;flex:none}
html.st-b .ln[data-s=cz] .dt{background:#3BE0A0}html.st-b .ln[data-s=yt] .dt{background:#FF7A72}
html.st-b.nobadge .ln:not(.sys) .dt{display:inline-block}
html.st-b .ln:not(.sys) .dt{display:none}
html.st-b .ln:not(.sys) .b{margin:0}
html.st-b .ln:not(.sys) .nk{color:#fff !important;margin:0}
html.st-b .ln:not(.sys) .bd{display:block;box-sizing:border-box;max-width:100%;padding:calc(7px * var(--fs)) calc(12px * var(--fs));border-radius:4px 14px 14px 14px;color:#16191c;text-shadow:none;font-weight:600}
html.st-b .ln:not(.sys) .bd .amt{color:#b8860b}
html.st-b.lowbg .ln:not(.sys) .bd{color:#fff;font-weight:bold;text-shadow:-1px -1px 0 #000,1px -1px 0 #000,-1px 1px 0 #000,1px 1px 0 #000,0 0 4px #000}
html.st-b.lowbg .ln:not(.sys) .bd .amt{color:#ffd54a}
html.st-c .ln:not(.sys){padding:calc(5px * var(--fs)) calc(14px * var(--fs));border-radius:999px;border:1.5px solid;margin:0 0 6px}
html.st-c .ln.wr:not(.sys){border-radius:16px}
html.st-c .ln[data-s=cz]{border-color:#3BE0A0}html.st-c .ln[data-s=yt]{border-color:#FF7A72}
/* 닉네임 색 = 사람마다 (A·B·C의 플랫폼 색보다 우선). B는 게임 화면 위에 있으니 외곽선 그림자 */
html.nc-user .ln:not(.sys)[data-s] .nk{color:var(--uc) !important}
html.nc-user.st-b .ln:not(.sys)[data-s] .nk{text-shadow:-1px -1px 0 #000,1px -1px 0 #000,-1px 1px 0 #000,1px 1px 0 #000,0 0 4px #000}
html.cssbg.st-a .ln:not(.sys){background:rgba(12,14,18,calc(.74 * var(--bgo)))}
html.cssbg.st-b .ln:not(.sys) .bd{background:rgba(248,249,250,calc(.92 * var(--bgo)))}
html.cssbg.st-c .ln:not(.sys){background:rgba(12,14,18,calc(.62 * var(--bgo)))}
/* 후원·슈퍼챗 강조(.pin): 왼쪽 색 띠(--bc) + 금액 칩 + 살짝 물든 배경. 강조 단어(.hl): 노란 테두리 */
.ln img.stk{height:3.4em;vertical-align:middle}
.xl{display:inline-block;font-size:.8em;line-height:1.45;padding:0 .45em;margin-right:.4em;border-radius:.35em;background:#0F9D58;color:#fff;text-shadow:none;vertical-align:.05em}
.ln.pin:not(.sys){border-left:calc(4px * var(--fs)) solid var(--bc);padding-left:calc(8px * var(--fs));border-radius:3px 8px 8px 3px}
.ln.pin .amt{display:inline-block;background:var(--bc);color:var(--bct);text-shadow:none;padding:0 .45em;border-radius:.35em;line-height:1.45;font-size:.92em}
.ln.hl:not(.sys){box-shadow:inset 0 0 0 calc(2px * var(--fs)) #FFD54A;border-radius:8px;padding-right:calc(6px * var(--fs))}
.ln.hl:not(.pin):not(.sys){padding-left:calc(6px * var(--fs))}
html.st-c .ln.pin:not(.sys){border-color:var(--bc);border-width:calc(2px * var(--fs))}html.st-c .ln.hl:not(.sys){border-color:#FFD54A;box-shadow:none}
html.st-b .ln.pin:not(.sys),html.st-b .ln.hl:not(.sys){border-left:0;box-shadow:none;padding-left:0;padding-right:0}
html.st-b .ln.pin:not(.sys) .bd{border-left:calc(4px * var(--fs)) solid var(--bc)}
html.st-b .ln.hl:not(.sys) .bd{box-shadow:inset 0 0 0 calc(2px * var(--fs)) #FFD54A}
html.st-b .ln.pin:not(.sys) .bd .amt{color:var(--bct)}
html.cssbg .ln.pin:not(.sys),html.cssbg .ln.hl:not(.sys){background:rgba(var(--tdk),calc(.78 * var(--bgx)))}
html.cssbg.st-b .ln.pin:not(.sys),html.cssbg.st-b .ln.hl:not(.sys){background:none}
html.cssbg.st-b .ln.pin:not(.sys) .bd,html.cssbg.st-b .ln.hl:not(.sys) .bd{background:rgba(var(--tlt),calc(.92 * var(--bgo)))}
html{--bgx:max(var(--bgo),.6)}
#inbox{display:none;position:absolute;left:4px;right:4px;bottom:4px;background:rgba(0,0,0,.82);border-radius:8px;padding:6px 8px 4px;border:2px solid #00c896}
#inbox.yt{border-color:#ff2b2b}
#tgt{font:bold 12px 'Malgun Gothic',sans-serif;color:#00e0a8;margin-bottom:3px}#inbox.yt #tgt{color:#ff6b6b}
#inp{width:100%;box-sizing:border-box;background:#111;color:#fff;border:1px solid #444;border-radius:5px;padding:6px 7px;font:14px 'Malgun Gothic',sans-serif;outline:none}
#hint{font:11px 'Malgun Gothic',sans-serif;color:#aaa;margin-top:2px}
html.idle:not(.chat):not(.edit) #wrap{opacity:0}
/* 링크 보관함: 맨 위 얇은 띠. 새 링크 주소를 10초만 보이고 사라짐. 아이콘 + 개수는 입력창을 연 동안만 (그때만 클릭됨) */
#lk{display:none;position:absolute;left:4px;top:4px;max-width:calc(100% - 8px);box-sizing:border-box;z-index:4;background:rgba(0,0,0,.82);border-radius:7px;overflow:hidden;
 color:#fff;font:calc(12px * var(--fs))/1.45 'Malgun Gothic','맑은 고딕',sans-serif;opacity:var(--op);transition:opacity .5s ease;user-select:none;cursor:pointer}
html.haslk:not(.edit) #lk,html.links #lk{display:block}
html.idle:not(.chat):not(.edit) #lk{opacity:0}
html.lkopen #lk{right:4px;opacity:1}
html.lkonly #wrap{opacity:0;transition:none}
#lkh{padding:calc(3px * var(--fs)) calc(9px * var(--fs));font-weight:bold}
#lkh .u,.lkr .u{color:#7CC7FF}#lkh div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#lkh .m,.lkr .m{color:#c4c8ce;font-weight:normal;font-size:.88em}
html.lkopen #lkh{display:flex;justify-content:space-between;border-bottom:1px solid #444}
#lkl{display:none;max-height:45vh;overflow-y:auto}html.lkopen #lkl{display:block}
.lkr{display:flex;align-items:center;gap:calc(7px * var(--fs));padding:calc(5px * var(--fs)) calc(9px * var(--fs))}
.lkr:hover{background:#2b3a48}.lkr .u{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lkr .m{flex:none;max-width:45%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lkr .no{display:none;flex:none;min-width:1.5em;text-align:center;border:1px solid #666;border-radius:4px;font-size:.88em}html.links .lkr .no{display:block}
.lkn{color:#c4c8ce;font-size:.88em}
.lkn{padding:calc(5px * var(--fs)) calc(9px * var(--fs))}
#toast{position:absolute;left:6px;bottom:6px;max-width:calc(100% - 12px);box-sizing:border-box;padding:4px 10px;border-radius:6px;background:rgba(0,0,0,.8);
 border-left:4px solid #00c896;color:#fff;font:bold calc(14px * var(--fs)) 'Malgun Gothic',sans-serif;opacity:0;transition:opacity .3s;pointer-events:none;z-index:5;
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#toast.on{opacity:1}#toast.warn{border-left-color:#ffb020}
html.chat #toast{bottom:88px}
html.chat #inbox{display:block}
html.chat #wrap{bottom:84px}
html.edit body{background:rgba(0,0,0,.45);outline:2px dashed #3fd;outline-offset:-2px}
#bar,#grip{display:none}
html.edit #bar{display:flex;position:fixed;z-index:9;left:0;right:0;top:0;height:28px;align-items:center;justify-content:center;background:rgba(0,170,140,.92);color:#fff;font:12px 'Malgun Gothic',sans-serif;cursor:move}
html.edit #grip{display:block;position:fixed;z-index:9;right:0;bottom:0;width:22px;height:22px;background:linear-gradient(135deg,transparent 50%,#3fd 50%);cursor:nwse-resize}
</style></head><body>
<div id="wrap"><div id="list" class="pane"></div><div id="pcz" class="pane"></div><div id="pyt" class="pane"></div></div>
<div id="inbox"><div id="tgt"></div><input id="inp" maxlength="200" autocomplete="off" spellcheck="false"><div id="hint">Enter: 보내기 · Esc: 취소</div></div>
<div id="lk"><div id="lkh"></div><div id="lkl"></div></div>
<div id="toast"></div>
<div id="bar" class="pywebview-drag-region">끌어서 이동 · 오른쪽 아래 모서리로 크기 조절</div>
<div id="grip"></div>
<script>
const H=document.documentElement, list=document.getElementById('list'), inp=document.getElementById('inp'), inbox=document.getElementById('inbox');
const pane={cz:document.getElementById('pcz'), yt:document.getElementById('pyt')};
const ov=window.ov={mode:'view', target:'cz', max:15, fair:true, view:'mix', lastAt:{cz:0,yt:0}};
H.classList.add('v-mix');
const api=()=>window.pywebview&&window.pywebview.api;
var PIN_HOLD=30000;
function hue(s){let h=0;for(const ch of s)h=(h*31+ch.charCodeAt(0))>>>0;return 'hsl('+(h%360)+',75%,72%)';}
// 사람마다 고정 색: 플랫폼 + 사용자 고유값(없으면 닉네임)을 FNV-1a로 해시 → 어두운 배경에서 잘 보이는 10색 중 하나 (다시 켜도 같은 색)
const UPAL=['#FFB86B','#7CC7FF','#C9A7FF','#FFD95A','#FF8FC7','#8CE99A','#6EE7E7','#FFA3A3','#B8E0FF','#E6C79C'];
function ucol(m){ const s=m.s+':'+(m.u||m.n||''); let h=0x811c9dc5; for(let i=0;i<s.length;i++){ h^=s.charCodeAt(i); h=Math.imul(h,0x01000193)>>>0; } return UPAL[h%UPAL.length]; }
// 후원 강조 색: 띠 색(bc) → 칩 글자색(밝기로 검정/흰색), 어두운 상자용 물든 색, 밝은 말풍선용 물든 색
function rgbOf(h){ const m=/^#([0-9a-f]{6})$/i.exec(h||''); if(!m) return null; const n=parseInt(m[1],16); return [n>>16&255,n>>8&255,n&255]; }
function mixc(a,b,t){ return a.map((v,i)=>Math.round(v*t+b[i]*(1-t))); }
function tintVars(d,bc){ const c=rgbOf(bc)||[255,193,7];
  const lum=(.299*c[0]+.587*c[1]+.114*c[2]); d.style.setProperty('--bc','rgb('+c.join(',')+')'); d.style.setProperty('--bct',lum>150?'#111':'#fff');
  d.style.setProperty('--tdk',mixc(c,[12,14,18],.32).join(',')); d.style.setProperty('--tlt',mixc(c,[248,249,250],.22).join(',')); d._tdk=mixc(c,[12,14,18],.32); d._tlt=mixc(c,[248,249,250],.22); }
// 강조 고정: 최근 강조 줄 3개까지만 줄 수 정리에서 빼 줌 (PIN_HOLD 동안)
function pinActive(e,now){ return +e.dataset.pu>(now||Date.now()); }
function exemptSet(el){ const now=Date.now(); return new Set([...el.children].filter(c=>pinActive(c,now)).slice(-3)); }
function victim(el,pick){ const ex=exemptSet(el); for(const c of el.children){ if(!ex.has(c) && (!pick||pick(c))) return c; } for(const c of el.children){ if(!ex.has(c)) return c; } return el.firstElementChild; }
function line(m){
  const d=document.createElement('div'); d.className='ln'+(m.s==='sys'?' sys':''); d.dataset.s=m.s; if(m.k) d.dataset.k=m.k; d.dataset.t=Date.now();
  if(m.s!=='sys'){ if(m.pin){ d.classList.add('pin'); d.dataset.pu=Date.now()+PIN_HOLD; tintVars(d,m.bc); } else if(m.hl) tintVars(d,'#FFD54A');
    if(m.hl) d.classList.add('hl'); if(m.x) d.dataset.x=m.x; }
  // .hd = [점][배지][닉네임], .bd = [후원 금액][글]  (기본 모양에선 그냥 한 줄로 이어짐, B 모양에선 닉네임 줄 + 말풍선)
  const hd=document.createElement('span'); hd.className='hd'; d.appendChild(hd);
  const bd=document.createElement('span'); bd.className='bd'; d.appendChild(bd);
  const dt=document.createElement('span'); dt.className='dt'; hd.appendChild(dt);
  const b=document.createElement('span'); b.className='b '+m.s; b.textContent=m.s==='cz'?'치':m.s==='yt'?'유':'알림'; if(m.s==='cz'||m.s==='yt') b.title=m.s==='cz'?'치지직':'유튜브'; hd.appendChild(b);
  if(m.n){const n=document.createElement('span'); n.className='nk'; n.textContent=m.n; n.style.color=m.c||hue(m.n); n.style.setProperty('--uc',ucol(m)); hd.appendChild(n);}
  if(m.x==='mem'||m.x==='sub'){const a=document.createElement('span'); a.className='xl'; a.textContent=m.x==='mem'?'멤버십':'구독'; bd.appendChild(a);}
  if(m.a){const a=document.createElement('span'); a.className='amt'; a.textContent=m.a; bd.appendChild(a);}
  for(const p of (m.pl||m.p||[])){
    if(typeof p==='string') bd.appendChild(document.createTextNode(p));
    else if(p&&p.i&&/^https:\/\//.test(p.i)){const im=document.createElement('img'); im.src=p.i; im.alt=p.a||''; im.referrerPolicy='no-referrer'; im.decoding='async'; if(p.z==='stk') im.className='stk';
      im.onerror=()=>{ if(im.alt) im.replaceWith(document.createTextNode(im.alt)); else im.remove(); }; bd.appendChild(im);}
  }
  return d;
}
// 혼합 목록(#list)과 플랫폼별 목록(#pcz/#pyt)에 같이 넣어 두고, 보기 모드는 CSS로만 바꿈 (바꿔도 순서/내용 그대로)
ov.add=function(arr,fresh){ const now=Date.now();
  for(const m of arr){ if(m.s==='cz'||m.s==='yt'){ ov.lastAt[m.s]=now; pane[m.s].appendChild(line(m)); } list.appendChild(line(m)); }
  ov.trim(); if(fresh&&arr.length) ov.ahArm(); };
// 유튜브가 내 채팅을 임시 줄 → 확정 줄로 바꿀 때: 새 줄을 더하지 않고 그 자리에서 바꿈
ov.rep=function(oldk,m){ let n=0; for(const e of [...document.querySelectorAll('.ln[data-k]')]) if(e.dataset.k===oldk){ const nl=line(m); nl.dataset.t=e.dataset.t; if(e.dataset.pu&&nl.dataset.pu) nl.dataset.pu=e.dataset.pu; e.replaceWith(nl); n++; } return n; };
// 자동 숨김: 새 채팅이 ah.sec초 동안 없으면 글자를 서서히 숨김 (입력/조정 중엔 안 숨김)
ov.ah={on:false,sec:15,t:null};
ov.ahArm=function(){ clearTimeout(ov.ah.t); ov.ah.t=null; H.classList.remove('idle');
  if(ov.ah.on && ov.mode==='view') ov.ah.t=setTimeout(()=>{ ov.ah.t=null; if(ov.ah.on && ov.mode==='view') H.classList.add('idle'); }, ov.ah.sec*1000); };
ov.toast=function(t,ms,warn){ const e=document.getElementById('toast'); e.textContent=t; e.classList.add('on'); e.classList.toggle('warn',!!warn);
  clearTimeout(ov._tt); ov._tt=setTimeout(()=>e.classList.remove('on'),ms||2800); };
// 줄 수 넘치면 오래된 줄부터 지움. 혼합 보기 + 공평 분배: 최근(2분) 채팅이 있는 플랫폼은 최소 30% 줄을 남김
function trimEl(el,max,fair){
  while(el.children.length>max){
    let pick=null;
    if(fair){ const now=Date.now(), cnt={}, minN=Math.ceil(max*0.3);
      for(const c of el.children) cnt[c.dataset.s]=(cnt[c.dataset.s]||0)+1;
      const keep=s=>(s==='cz'||s==='yt') && now-ov.lastAt[s]<120000 && cnt[s]<=minN;
      pick=c=>!keep(c.dataset.s); }
    victim(el,pick).remove();
  } }
ov.trim=function(){ trimEl(list,ov.max,ov.fair); trimEl(pane.cz,ov.max,false); trimEl(pane.yt,ov.max,false); };
ov.sys=function(text,ms){ const ds=[list,pane.cz,pane.yt].map(el=>{ const d=line({s:'sys',p:[text]}); el.appendChild(d); return d; });
  ov.trim(); if(ms) setTimeout(()=>ds.forEach(d=>d.remove()),ms); };
ov.setView=function(v){ if(!/^(mix|tb|lr|cz|yt)$/.test(v)) v='mix'; ov.view=v; for(const x of ['mix','tb','lr','cz','yt']) H.classList.toggle('v-'+x,x===v); };
ov.dump=function(){ const t=el=>[...el.children].map(c=>(c.dataset.k||'-')+' | '+c.innerText.replace(/\s+/g,' ')).join('\n');
  return JSON.stringify({view:ov.view, cls:H.className, mix:t(list), cz:t(pane.cz), yt:t(pane.yt)}); };
ov.cfg=function(c){ const on=!!c.auto_hide, sec=Math.max(5,Math.min(600,+c.auto_hide_sec||15));
  if(on!==ov.ah.on||sec!==ov.ah.sec){ ov.ah.on=on; ov.ah.sec=sec; ov.ahArm(); }
  ov.fair=c.fair_share!==false; ov.setView(c.view_mode||'mix'); PIN_HOLD=Math.max(5,Math.min(300,+c.don_hold||30))*1000;
  ov.max=c.max_lines||15; H.style.setProperty('--op',c.opacity/100); H.style.setProperty('--fs',c.font_scale/100); H.classList.toggle('nobadge',!c.show_badge); H.classList.toggle('nc-user',c.nick_color!=='platform');
  // 채팅 모양 + 배경 불투명도 (상자 배경 = 기본 알파 × 배경 불투명도 × 불투명도(--op) × 사라지는 정도)
  const st=/^(basic|a|b|c)$/.test(c.chat_style)?c.chat_style:'basic'; ov.style=st; ov.bgo=Math.max(0,Math.min(100,+c.bg_opacity))/100;
  if(isNaN(ov.bgo)) ov.bgo=1;
  for(const x of ['basic','a','b','c']) H.classList.toggle('st-'+x,x===st);
  H.style.setProperty('--bgo',ov.bgo); H.classList.toggle('lowbg',BD_BASE.b[3]*ov.bgo<0.5);
  if('bd' in c) ov.bdOK=!!c.bd; ov.cssbgSync();
  const fo=!!c.fade_old, fs=Math.max(5,Math.min(120,+c.fade_sec||20));
  if(fo!==ov.fd.on||fs!==ov.fd.sec){ ov.fd.on=fo; ov.fd.sec=fs; ov.ahArm(); }
  ov.trim(); ov.fadeTick(); ov.bdSig=null; ov.bdTick(); };
// ---- 오래된 줄 서서히 사라지기: 줄마다 만든 시각(data-t) 기준. 보기 모드에서만 (입력창/위치 조정 중엔 모두 보임)
ov.fd={on:false,sec:20};
function shownPanes(){ return [list,pane.cz,pane.yt].filter(p=>getComputedStyle(p).display!=='none'); }
ov.fadeTick=function(){ const now=Date.now(), act=ov.fd.on && ov.mode==='view', lim=ov.fd.sec*1000;
  if(document.querySelector('.ln[data-pu]')) ov.trim();   // 강조 고정이 끝난 줄은 줄 수에 맞게 정리
  for(const e of document.querySelectorAll('.ln')){ const g=act && now-(+e.dataset.t||now)>lim && !pinActive(e,now); if(g!==e.classList.contains('gone')) e.classList.toggle('gone',g); }
  // 자동 숨김도 켜져 있으면: 보이는 줄이 모두 사라졌을 때 창(글자 전체)도 숨김. 새 채팅이 오면 ahArm()으로 다시 보임
  if(act && ov.ah.on && !H.classList.contains('idle')){ let n=0, g=0;
    for(const p of shownPanes()) for(const e of p.children){ n++; if(e.classList.contains('gone')) g++; }
    if(n && n===g) H.classList.add('idle'); } };
setInterval(()=>ov.fadeTick(),500);
// ---- 상자/말풍선 배경: 오버레이 창은 색 키 투명이라 반투명을 못 그림 → 뒤에 붙은 반투명 창에 상자 위치/알파를 넘겨서 그리게 함
const BD_BASE={a:[12,14,18,.74], b:[248,249,250,.92], c:[12,14,18,.62]};
ov.style='basic'; ov.bgo=1; ov.bdOK=false; ov.bdSig=null;
ov.cssbgSync=function(){ H.classList.toggle('cssbg', ov.mode==='edit' || !ov.bdOK); };
function opChain(e){ let p=1; for(let x=e;x&&x!==document.documentElement;x=x.parentElement) p*=+getComputedStyle(x).opacity; return p; }
function px(v){ return parseFloat(v)||0; }
ov.bdTick=function(){ const out=[], st=ov.style, base=BD_BASE[st];
  if(base && st==='c'){ const lh=14*(+getComputedStyle(H).getPropertyValue('--fs')||1)*1.35;
    for(const e of document.querySelectorAll('.ln:not(.sys)')) if(e.offsetHeight) e.classList.toggle('wr', e.offsetHeight>lh*1.8+12); }
  if(ov.bdOK && ov.mode!=='edit' && (ov.bgo>0 || document.querySelector('.ln.pin,.ln.hl'))){
    for(const p of shownPanes()){ const pr=p.getBoundingClientRect();
      for(const e of p.children){ if(e.classList.contains('sys')) continue;
        const em=e._tdk&&(e.classList.contains('pin')||e.classList.contains('hl'));   // 강조 줄: 물든 색 상자 (기본 모양에서도)
        const b0=base||(em?[12,14,18,.78]:null); if(!b0) continue;
        const bx=st==='b'?e.querySelector('.bd'):e; if(!bx) continue; const r=bx.getBoundingClientRect();
        if(!r.width||!r.height||r.bottom<=pr.top||r.top>=pr.bottom) continue;
        const a=(em&&st!=='b'?.78*Math.max(ov.bgo,.6):b0[3]*ov.bgo)*opChain(e); if(a<0.004) continue;
        const rgb=em?(st==='b'?e._tlt:e._tdk):b0.slice(0,3);
        const cs=getComputedStyle(bx), m=Math.min(r.width,r.height)/2, rad=[cs.borderTopLeftRadius,cs.borderTopRightRadius,cs.borderBottomRightRadius,cs.borderBottomLeftRadius].map(v=>Math.min(px(v),m));
        out.push([r.left,r.top,r.width,r.height].concat(rad,[pr.top,pr.bottom],rgb,[a]).map(v=>Math.round(v*100)/100)); } } }
  const sig=JSON.stringify(out)+innerWidth+'x'+innerHeight;
  if(sig!==ov.bdSig){ ov.bdSig=sig; try{ api().bd(innerWidth,innerHeight,out); }catch(e){ ov.bdSig=null; } } };
setInterval(()=>ov.bdTick(),90);
// ---- 링크 보관함. 열려 있는 동안 새 링크가 와도 목록 순서를 바꾸지 않음 (누르려던 것이 밀리지 않게, 닫을 때 반영)
const lkEl=document.getElementById('lk'), lkh=document.getElementById('lkh'), lkl=document.getElementById('lkl');
const lk=ov.lk={items:[],max:5,rev:-1,open:false,goT:0,fresh:false,t:null,next:null};
const lkMk=(t,c,x)=>{ const e=document.createElement(t); if(c) e.className=c; if(x!=null) e.textContent=x; return e; };
const lkShort=u=>u.replace(/^https?:\/\/(www\.)?/i,'').replace(/\/$/,'');
function lkTime(t){ if(!t) return ''; const d=new Date(t), n=new Date(); if(n-d<60000) return '방금';
  const h=d.getHours(), s=(h<12?'오전 ':'오후 ')+(h%12||12)+':'+String(d.getMinutes()).padStart(2,'0');
  return d.toDateString()===n.toDateString()?s:(d.getMonth()+1)+'/'+d.getDate()+' '+s; }
ov.lkSet=function(items,max,rev,fresh){ if(rev<lk.rev) return; lk.rev=rev;
  if(lk.open){ lk.next=[items,max]; return; }
  lk.items=items; lk.max=max;
  if(fresh&&items.length){ lk.fresh=true; clearTimeout(lk.t); lk.t=setTimeout(()=>{ lk.fresh=false; ov.lkDraw(); },10000); }
  ov.lkDraw(); };
ov.lkDraw=function(){ const L=lk.items, C=H.classList;
  C.toggle('haslk',L.length>0&&(lk.fresh||ov.mode==='chat')); C.toggle('lkopen',lk.open);
  lkh.textContent=''; lkl.textContent='';
  if(!lk.open){
    if(lk.fresh&&L.length){ const a=lkMk('div',null,'🔗 '); a.appendChild(lkMk('span','u',lkShort(L[0].u))); lkh.appendChild(a);
      lkh.appendChild(lkMk('div','m',[L[0].n,'방금',L.length>1?'외 '+(L.length-1)+'개':''].filter(Boolean).join(' · '))); }
    else lkh.appendChild(lkMk('div',null,'🔗 '+L.length));
  } else {
    lkh.appendChild(lkMk('span',null,'🔗 링크 '+L.length+'/'+lk.max)); lkh.appendChild(lkMk('span',null,'▴'));
    if(!L.length) lkl.appendChild(lkMk('div','lkn','아직 모은 링크가 없어요'));
      L.forEach((x,i)=>{ const r=lkMk('div','lkr'); r.appendChild(lkMk('span','no',i<9?i+1:'·')); r.appendChild(lkMk('span','u',lkShort(x.u)));
        r.appendChild(lkMk('span','m',[x.n,lkTime(x.t)].filter(Boolean).join(' · '))); r.title=x.u; r.onclick=()=>ov.lkGo(x); lkl.appendChild(r); });
      if(ov.mode==='links') lkl.appendChild(lkMk('div','lkn',(L.length?'숫자 키나 클릭으로 고르기 · ':'')+'Esc: 닫기')); }
  ov.lkLayout(); };
ov.lkLayout=function(){ document.getElementById('wrap').style.top=lkEl.offsetHeight?(lkEl.offsetTop+lkEl.offsetHeight+4)+'px':''; };
new ResizeObserver(()=>ov.lkLayout()).observe(lkEl);
ov.lkOpen=function(on){ lk.open=!!on; if(on) lk.fresh=false;
  else if(lk.next){ [lk.items,lk.max]=lk.next; lk.next=null; } ov.lkDraw(); };
ov.lkToggle=function(){ ov.lkOpen(!lk.open); };
// 고르면 바로 기본 브라우저로. 두 번 눌러도 한 번만 열리게 함 (목록을 바로 접으면 두 번째 클릭이 빈 곳에 떨어져 입력창 포커스를 잃어서 조금 뒤에 접음)
ov.lkGo=function(x){ const n=Date.now(); if(!x||n-lk.goT<800) return; lk.goT=n; if(ov.mode==='chat') setTimeout(()=>{ if(ov.mode==='chat') ov.lkOpen(false); },800); try{ api().open_link(x.id); }catch(e){} };
// 누를 때 입력창이 포커스를 잃지 않게 (쓰던 글 · 한글 조합 유지)
lkEl.addEventListener('mousedown',e=>e.preventDefault());
lkh.addEventListener('click',()=>{ if(ov.mode==='links') api().links_done(); else if(ov.mode==='chat') ov.lkToggle(); });
// 숫자 · Esc는 보관함만 따로 열었을 때만. 채팅 입력 중의 키는 건드리지 않음
document.addEventListener('keydown',e=>{ if(ov.mode!=='links'||e.repeat||e.ctrlKey||e.altKey||e.metaKey) return;
  const d=/^(?:Digit|Numpad)([1-9])$/.exec(e.code);
  if(e.key==='Escape'){ e.preventDefault(); api().links_done(); }
  else if(d&&lk.items[d[1]-1]){ e.preventDefault(); ov.lkGo(lk.items[d[1]-1]); } });
ov.setMode=function(m,t,only){
  const was=ov.mode; ov.mode=m; if(t) ov.target=t;
  H.classList.toggle('links',m==='links'); H.classList.toggle('lkonly',m==='links'&&!!only);
  if(m!==was) ov.lkOpen(m==='links');
  H.classList.toggle('chat',m==='chat'); H.classList.toggle('edit',m==='edit');
  if(m==='chat'){ inbox.classList.toggle('yt',ov.target==='yt'); document.getElementById('tgt').textContent=(ov.target==='yt'?'유튜브':'치지직')+' 채팅에 보내기';
    inp.value=''; setTimeout(()=>inp.focus(),20); setTimeout(()=>inp.focus(),200); }
  else { inp.blur(); }
  if(m==='edit' && !list.children.length && !pane.cz.children.length && !pane.yt.children.length){ ov.sys('(위치 조정용 예시 줄)'); }
  ov.ahArm();   // 입력/조정 중엔 타이머 멈춤, 보기 모드로 돌아오면 다시 시작
  ov.cssbgSync(); ov.fadeTick(); ov.bdTick();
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

# ---------------------------------------------------------------- 방송 송출 (OBS 브라우저 소스)
# 오버레이와 같은 채팅 모양(CSS)·줄 그리기(JS)를 그대로 잘라 써서 모양이 똑같음. 배경은 진짜 투명이라 상자 배경은 CSS로 그림(cssbg).
_OBS_CSS = OVERLAY_HTML[OVERLAY_HTML.index(".ln{color"):OVERLAY_HTML.index("#inbox{")]
_OBS_LINE_JS = OVERLAY_HTML[OVERLAY_HTML.index("function hue("):OVERLAY_HTML.index("// 혼합 목록")]
OBS_HTML = r"""<!DOCTYPE html><html class="cssbg"><head><meta charset="utf-8"><title>채팅 (방송 송출)</title><style>
html,body{margin:0;height:100%;background:transparent;overflow:hidden;font-family:'Malgun Gothic','맑은 고딕',sans-serif}
#list{position:absolute;left:0;right:0;top:0;bottom:0;display:flex;flex-direction:column;justify-content:flex-end;overflow:hidden;padding:4px 6px;box-sizing:border-box}
__CSS__
/* 쌓는 방향: 위부터 = 맨 위에서 시작해 새 줄이 아래로 붙음 */
html.va-top #list{justify-content:flex-start}
/* 가로 정렬 (모든 모양). 여러 줄로 넘어간 글도 같은 쪽으로 */
html.al-center .ln{text-align:center}html.al-right .ln{text-align:right}
html.al-center.st-a .ln:not(.sys),html.al-center.st-b .ln:not(.sys),html.al-center.st-c .ln:not(.sys){align-self:center}
html.al-right.st-a .ln:not(.sys),html.al-right.st-b .ln:not(.sys),html.al-right.st-c .ln:not(.sys){align-self:flex-end}
html.al-center.st-b .ln:not(.sys){align-items:center}html.al-right.st-b .ln:not(.sys){align-items:flex-end}
html.al-center.st-b .ln:not(.sys) .hd{margin:0 0 3px}html.al-right.st-b .ln:not(.sys) .hd{margin:0 2px 3px 0}
html.al-center.st-b .ln:not(.sys) .bd{border-radius:14px}html.al-right.st-b .ln:not(.sys) .bd{border-radius:14px 4px 14px 14px}
/* 선명한 글자: 번지는 그림자(0 0 4px) 없이 8방향 딱 떨어지는 테두리만. 굵기(--ow)는 글자 크기에 맞춰 정수 1px / 2px (소수점 px는 다시 번짐) */
html.sharp{--nw:calc(-1 * var(--ow))}
html.sharp body{-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}
html.sharp .ln,html.sharp.st-b.lowbg .ln:not(.sys) .bd,html.sharp.nc-user.st-b .ln:not(.sys)[data-s] .nk,html.sharp.st-b .ln:not(.sys) .hd{text-shadow:var(--ow) 0 0 #000,var(--nw) 0 0 #000,0 var(--ow) 0 #000,0 var(--nw) 0 #000,var(--ow) var(--ow) 0 #000,var(--nw) var(--ow) 0 #000,var(--ow) var(--nw) 0 #000,var(--nw) var(--nw) 0 #000}
html.sharp .b,html.sharp.st-b:not(.lowbg) .ln:not(.sys) .bd{text-shadow:none}
/* 줄 높이를 정수 px로 (소수점 위치에 글자가 걸려 번지는 것 방지) */
html.sharp .ln{line-height:var(--lhpx)}html.sharp .ln.sys{line-height:var(--lhpx2)}
</style></head><body><div id="list"></div><script>
const H=document.documentElement, list=document.getElementById('list'), Q=new URLSearchParams(location.search);
var PIN_HOLD=30000;
__JS__
// 프로그램 설정(S) + 주소 뒤 옵션(?lines=&fade=&style=&mode=&font=&bg=&op=&badge=&nick=&sharp=&align=&valign=)이 이김
let S={style:'basic',view:'mix',lines:15,fade:0,opacity:100,font_scale:100,show_badge:true,nick_color:'user',bg_opacity:100,fair:true,sharp:true,align:'left',valign:'bottom'};
let C=S, all=[], keys=new Set(), lastAt={cz:0,yt:0};
function qn(k,lo,hi){ if(!Q.has(k)) return null; const v=parseInt(Q.get(k),10); return isNaN(v)?null:Math.max(lo,Math.min(hi,v)); }
function eff(){ const c=Object.assign({},S); let v;
  if((v=qn('lines',1,100))!==null) c.lines=v;
  if((v=qn('fade',0,600))!==null) c.fade=v;
  if((v=qn('font',50,300))!==null) c.font_scale=v;
  if((v=qn('bg',0,100))!==null) c.bg_opacity=v;
  if((v=qn('op',10,100))!==null) c.opacity=v;
  const st=(Q.get('style')||'').toLowerCase(); if(/^(basic|a|b|c)$/.test(st)) c.style=st;
  const md={mixed:'mix',mix:'mix',chzzk:'cz',cz:'cz',youtube:'yt',yt:'yt'}[(Q.get('mode')||'').toLowerCase()]; if(md) c.view=md;
  if(Q.has('badge')) c.show_badge=Q.get('badge')!=='0';
  const nc=(Q.get('nick')||'').toLowerCase(); if(nc==='user'||nc==='platform') c.nick_color=nc;
  if(Q.has('sharp')) c.sharp=Q.get('sharp')!=='0';
  const al=(Q.get('align')||'').toLowerCase(); if(/^(left|center|right)$/.test(al)) c.align=al;
  const va=(Q.get('valign')||'').toLowerCase(); if(va==='top'||va==='bottom') c.valign=va;
  return c; }
function applyCfg(){ C=eff();
  H.style.setProperty('--op',C.opacity/100); H.style.setProperty('--fs',C.font_scale/100); PIN_HOLD=Math.max(5,Math.min(300,+C.hold||30))*1000;
  H.classList.toggle('nobadge',!C.show_badge); H.classList.toggle('nc-user',C.nick_color!=='platform');
  const bgo=Math.max(0,Math.min(100,+C.bg_opacity))/100; H.style.setProperty('--bgo',isNaN(bgo)?1:bgo); H.classList.toggle('lowbg',.92*bgo<.5);
  for(const x of ['basic','a','b','c']) H.classList.toggle('st-'+x,x===C.style);
  H.classList.toggle('sharp',C.sharp!==false);
  for(const x of ['center','right']) H.classList.toggle('al-'+x,x===C.align);
  H.classList.toggle('va-top',C.valign==='top');
  const fs=(+C.font_scale||100)/100; H.style.setProperty('--ow',(fs>=1.5?2:1)+'px'); H.style.setProperty('--lhpx',Math.round(14*fs*1.35)+'px'); H.style.setProperty('--lhpx2',Math.round(12*fs*1.35)+'px');
  render(); }
const shown=m=>C.view==='mix'||m.s===C.view;
function mk(m){ const d=line(m); d.dataset.t=m._t; if(d.dataset.pu) d.dataset.pu=m._t+PIN_HOLD; return d; }
// 줄 수 넘치면 오래된 줄부터. 혼합 + 공평 분배: 최근 2분 채팅이 있는 플랫폼은 최소 30% 남김 (오버레이와 같은 규칙)
function trim(){ const max=C.lines;
  while(list.children.length>max){ let pick=null;
    if(C.view==='mix'&&C.fair){ const now=Date.now(), cnt={}, minN=Math.ceil(max*0.3);
      for(const c of list.children) cnt[c.dataset.s]=(cnt[c.dataset.s]||0)+1;
      const keep=s=>(s==='cz'||s==='yt')&&now-lastAt[s]<120000&&cnt[s]<=minN;
      pick=c=>!keep(c.dataset.s); }
    victim(list,pick).remove(); } }
function post(){ if(C.style==='c'){ const lh=14*(C.font_scale/100)*1.35;
    for(const e of list.children) if(e.offsetHeight) e.classList.toggle('wr', e.offsetHeight>lh*1.8+12); }
  // 위부터 쌓기: 화면 아래로 넘치면 새 줄이 잘리니 오래된 줄부터 뺌 (아래부터 쌓기는 위쪽이 잘려서 괜찮음)
  if(C.valign==='top'){ const lim=list.getBoundingClientRect().bottom+1;
    while(list.children.length>1 && list.lastElementChild.getBoundingClientRect().bottom>lim) list.firstElementChild.remove(); }
  fadeTick(); }
function render(){ list.innerHTML=''; for(const m of all){ if(shown(m)){ list.appendChild(mk(m)); trim(); } } post(); }
function add(arr){ const now=Date.now();
  for(const m of arr||[]){ if(!m||!m.k||keys.has(m.k)) continue; m._t=now; keys.add(m.k); all.push(m);
    if(m.s==='cz'||m.s==='yt') lastAt[m.s]=now;
    if(shown(m)){ list.appendChild(mk(m)); trim(); } }
  while(all.length>300) keys.delete(all.shift().k);
  post(); }
// 유튜브 내 채팅 임시 줄 → 확정 줄: 그 자리에서 바꿈
function rep(oldk,m){ const i=all.findIndex(x=>x.k===oldk); m._t=i>=0?all[i]._t:Date.now();
  if(i>=0){ keys.delete(oldk); all[i]=m; keys.add(m.k); }
  for(const e of [...list.children]) if(e.dataset.k===oldk) e.replaceWith(mk(m));
  post(); }
function fadeTick(){ const now=Date.now(), lim=C.fade*1000;
  if(list.querySelector('.ln[data-pu]')&&list.children.length>C.lines) trim();
  for(const e of list.children){ const g=C.fade>0 && now-(+e.dataset.t||now)>lim && !pinActive(e,now); if(g!==e.classList.contains('gone')) e.classList.toggle('gone',g); } }
setInterval(fadeTick,500);
applyCfg();
// ?demo=1 : 채팅 없이 모양/위치 맞춰 보기용 예시 줄 (이 화면에서만)
if(Q.get('demo')==='1'){ const D=[['cz','하늘','u1','안녕하세요!'],['yt','별빛','u2','오늘 방송 재밌네요 ㅋㅋ'],['cz','도토리','u3','보스 잡자'],
  ['yt','구름','u4','이 채팅은 예시예요. 실제 방송 채팅이 여기에 나와요.'],['cz','바람','u5','ㅋㅋㅋㅋ'],['yt','달님','u6','화이팅!'],
  ['cz','치즈','u7','후원 강조 예시예요!',{x:'don',a:'5,000치즈',pin:1,bc:'#1DE9B6'}],['yt','노을','u8','강조 단어가 들어간 채팅 예시',{hl:1}],
  ['yt','파도','u9','슈퍼챗 예시',{x:'don',a:'₩10,000',pin:1,bc:'#FFCA28'}]]; let n=0;
  const one=()=>{ const d=D[n%D.length]; n++; add([Object.assign({s:d[0],n:d[1],u:d[2],p:[d[3]],k:'demo:'+n},d[4]||{})]); };
  for(let i=0;i<4;i++) one(); setInterval(one,2500); }
else (function connect(){ const es=new EventSource('/events');
  es.addEventListener('cfg',e=>{ try{ S=JSON.parse(e.data); applyCfg(); }catch(x){} });
  es.addEventListener('init',e=>{ try{ const a=JSON.parse(e.data); all=[]; keys.clear(); lastAt={cz:0,yt:0}; list.innerHTML=''; add(a); }catch(x){} });
  es.addEventListener('add',e=>{ try{ add(JSON.parse(e.data)); }catch(x){} });
  es.addEventListener('rep',e=>{ try{ const d=JSON.parse(e.data); rep(d.old,d.m); }catch(x){} });
  // 프로그램을 껐다 켜면 알아서 다시 연결 (끊긴 채로 닫히면 3초 뒤 새로)
  es.onerror=()=>{ if(es.readyState===2){ es.close(); setTimeout(connect,3000); } };
})();
</script></body></html>""".replace("__CSS__", _OBS_CSS).replace("__JS__", _OBS_LINE_JS)


class ObsServer:
    """방송 송출용 작은 웹 서버. 127.0.0.1에만 열고, 채팅 메시지 말고는 아무것도 내보내지 않음.
    GET /obs = 페이지, GET /events = 채팅 흐름(Server-Sent Events)."""
    FIELDS = ("s", "n", "c", "a", "p", "k", "u", "x", "bc", "hl", "pin")

    def __init__(self, app):
        self.app = app
        self.httpd = None
        self.port = None
        self.err = ""
        self.clients = set()
        self.lock = threading.Lock()
        self.op_lock = threading.Lock()

    @classmethod
    def clean(cls, item):
        return {k: item.get(k) for k in cls.FIELDS if k in item}

    def url(self, port=None):
        return f"http://127.0.0.1:{port or self.app.cfg['obs_port']}/obs"

    def state(self):
        return {"on": bool(self.httpd), "url": self.url(self.port) if self.httpd else self.url(),
                "err": self.err, "clients": len(self.clients)}

    def cfg_payload(self):
        c = self.app.cfg
        st = c["chat_style"] if c["obs_style"] == "follow" else c["obs_style"]
        v = c["obs_view"]
        if v == "follow":
            v = c["view_mode"] if c["view_mode"] in ("cz", "yt") else "mix"
        return {"style": st, "view": v, "lines": c["obs_lines"], "fade": c["obs_fade_sec"] if c["obs_fade"] else 0,
                "opacity": c["obs_opacity"], "font_scale": c["font_scale"], "show_badge": bool(c["show_badge"]),
                "nick_color": c["nick_color"], "bg_opacity": c["bg_opacity"], "fair": c.get("fair_share") is not False,
                "sharp": bool(c["obs_sharp"]), "align": c["obs_align"], "valign": c["obs_valign"], "hold": c["don_hold"]}

    def apply(self):
        """설정(켜기/포트)에 맞게 서버를 켜거나 끄거나 다시 엶."""
        with self.op_lock:
            c = self.app.cfg
            want, port = bool(c.get("obs_enabled")), int(c.get("obs_port") or 18765)
            if want and self.httpd and self.port == port:
                return self.state()
            self._stop()
            self.err = ""
            if not want:
                return self.state()
            try:
                httpd = _ObsHTTPServer(("127.0.0.1", port), _ObsHandler)
            except OSError as e:
                self.err = (f"{port}번 포트를 다른 프로그램이 쓰고 있어요. 다른 번호로 바꿔 보세요."
                            if getattr(e, "winerror", None) in (10048, 10013) or e.errno in (98, 10048, 13)
                            else f"송출 서버를 열지 못했어요: {e}")
                log(f"OBS 서버 오류: {e!r}")
                return self.state()
            httpd.obs = self
            self.httpd, self.port = httpd, port
            threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()
            log(f"OBS 서버 켬: {self.url(port)}")
            return self.state()

    def _stop(self):
        h, self.httpd, self.port = self.httpd, None, None
        if not h:
            return
        try:
            h.shutdown()
            h.server_close()
        except Exception as e:  # noqa
            log(f"OBS 서버 끄기 오류: {e!r}")
        with self.lock:
            for q in self.clients:
                q.put(None)
            self.clients.clear()
        log("OBS 서버 끔")

    def stop(self):
        with self.op_lock:
            self._stop()

    @staticmethod
    def _ev(name, data):
        return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")

    def broadcast(self, name, data):
        if not self.clients:
            return
        b = self._ev(name, data)
        with self.lock:
            for q in self.clients:
                q.put(b)

    def push_cfg(self):
        self.broadcast("cfg", self.cfg_payload())

    def add(self, items):
        self.broadcast("add", [self.clean(x) for x in items if x.get("s") in ("cz", "yt")])

    def rep(self, oldk, item):
        self.broadcast("rep", {"old": oldk, "m": self.clean(item)})

    def subscribe(self):
        q = queue.Queue()
        with self.lock:      # 등록과 '지금까지 채팅' 꺼내기를 한 번에 (사이에 온 줄은 페이지가 번호로 거름)
            self.clients.add(q)
            hist = [self.clean(x) for x in list(self.app.history)[-100:] if x.get("s") in ("cz", "yt")]
        q.put(self._ev("cfg", self.cfg_payload()))
        q.put(self._ev("init", hist))
        return q

    def unsubscribe(self, q):
        with self.lock:
            self.clients.discard(q)


class _ObsHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False      # Windows에선 True면 이미 쓰는 포트에도 같이 열려 버림

    def server_bind(self):
        try:
            self.socket.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", 0) or socket.SO_REUSEADDR, 1)
        except OSError:
            pass
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


class _ObsHandler(http.server.BaseHTTPRequestHandler):
    server_version = "ChzzkChatOverlay3"
    sys_version = ""

    def log_message(self, fmt, *args):
        pass

    def _host_ok(self):
        # 다른 사이트가 주소를 바꿔 치기(DNS rebinding)해서 읽어 가지 못하게: 127.0.0.1 / localhost 로 온 요청만
        host = (self.headers.get("Host") or "").lower()
        port = self.server.server_address[1]
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain; charset=utf-8")
        path = self.path.split("?", 1)[0]
        if path in ("/", "/obs", "/obs/"):
            return self._send(200, OBS_HTML.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/events":
            return self._events()
        return self._send(404, b"not found", "text/plain; charset=utf-8")

    def _events(self):
        obs = self.server.obs
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        q = obs.subscribe()
        try:
            self.wfile.write(b"retry: 2000\n\n")
            while True:
                try:
                    b = q.get(timeout=15)
                except queue.Empty:
                    b = b": ping\n\n"
                if b is None:
                    break
                self.wfile.write(b)
        except (OSError, ValueError):
            pass
        finally:
            obs.unsubscribe(q)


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

    def open_link(self, lid):
        self._app.open_link(lid)

    def links_done(self):
        self._app.exit_links()

    def native_resize(self):
        self._app.native_resize()

    def bd(self, w, h, boxes):
        if self._app.backdrop:
            self._app.backdrop.set(w, h, boxes)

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
                "mods": list(PRESET_MODS), "rect": a.get_rect(), "st": a.status_snapshot(), "ver": APP_VERSION}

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
        return self._app.status_snapshot()

    def disconnect(self, plat):
        return self._app.disconnect(plat)

    def logout(self, plat):
        return self._app.logout(plat)

    def check_update(self):
        a = self._app
        if a.update.get("state") in ("latest", "error"):     # 누르자마자 '확인 중'으로 보이게
            a.update = {"state": "checking"}
        a.update_force.set()
        return True

    def do_update(self):
        return self._app.start_update()

    def open_release(self):
        url = (self._app.update or {}).get("url") or RELEASES_URL
        if url.startswith("https://github.com/" + REPO):
            os.startfile(url)
        return True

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

    def bug_report(self):
        return self._app.capture_bug("button")

    def open_bug(self, path=None):
        return self._app.open_bug(path)

    def set_value(self, key, value):
        if key == "view_mode":
            return self._app.set_view(str(value))
        if key in ("opacity", "max_lines", "font_scale"):
            self._app.cfg[key] = int(value)
        elif key in ("auto_hide_sec", "fade_sec", "bg_opacity"):
            lo, hi = {"auto_hide_sec": (5, 600), "fade_sec": (5, 120), "bg_opacity": (0, 100)}[key]
            try:
                self._app.cfg[key] = max(lo, min(hi, int(float(value))))
            except (TypeError, ValueError):
                return self._app.cfg[key]
        elif key == "link_max":
            try:
                self._app.cfg[key] = max(1, min(LINK_MAX, int(float(value))))
            except (TypeError, ValueError):
                return self._app.cfg[key]
            save_config(self._app.cfg)
            self._app.trim_links()
            return self._app.cfg[key]
        elif key == "trans_method":
            if value not in TRANS_METHODS:
                return self._app.cfg[key]
            self._app.cfg[key] = value
            if not self._app.cfg["hide_capture"]:       # 숨기는 동안엔 다시 확인할 수 없으니 잘 되던 방식을 잊지 않음
                self._app.cfg["trans_good"] = ""
            self._app.trans_v, self._app.trans_warned = None, False
            save_config(self._app.cfg)
            threading.Thread(target=self._app.trans_ensure, args=("설정에서 바꿈", True), daemon=True).start()
            return value
        elif key == "nick_color":
            if value not in NICK_COLORS:
                return self._app.cfg[key]
            self._app.cfg[key] = value
        elif key == "chat_style":
            if value not in CHAT_STYLES:
                return self._app.cfg[key]
            self._app.cfg[key] = value
        elif key in ("show_badge", "edge_ua_login", "auto_hide", "fair_share", "fade_old", "don_hl", "kw_self", "bl_cmd"):
            self._app.cfg[key] = bool(value)
        elif key in ("don_min", "don_hold"):
            lo, hi = {"don_min": (0, 10000000), "don_hold": (5, 300)}[key]
            try:
                self._app.cfg[key] = max(lo, min(hi, int(float(value))))
            except (TypeError, ValueError):
                return self._app.cfg[key]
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
        self._app._flt_build()
        self._app.push_cfg()
        return self._app.cfg[key]

    def clear_links(self):
        self._app.trim_links(0)
        return True

    # ---- 필터
    def filter_state(self):
        c = self._app.cfg
        d = self._app.filter_state()
        d.update({k: c[k] for k in ("kw_words", "bl_words", "bl_bots", "bl_users")})
        return d

    def set_list(self, key, value):
        if key not in ("kw_words", "bl_words", "bl_bots"):
            return None
        self._app.cfg[key] = clean_words(value if isinstance(value, list) else [])
        save_config(self._app.cfg)
        self._app._flt_build()
        return self._app.cfg[key]

    def block(self, plat, u, n, on=True):
        if plat not in ("cz", "yt"):
            return None
        return self._app.block_user(plat, str(u or ""), str(n or ""), bool(on))

    # ---- 방송 송출 (OBS)
    def set_hide_capture(self, on):
        return self._app.set_hide_capture(bool(on))

    def obs_state(self):
        return self._app.obs.state()

    def obs_set(self, key, value):
        a = self._app
        c = a.cfg
        try:
            if key in ("obs_enabled", "obs_fade", "obs_sharp"):
                c[key] = bool(value)
            elif key in ("obs_port", "obs_lines", "obs_fade_sec", "obs_opacity"):
                lo, hi = {"obs_port": (1024, 65535), "obs_lines": (1, 100), "obs_fade_sec": (5, 120), "obs_opacity": (10, 100)}[key]
                c[key] = max(lo, min(hi, int(float(value))))
            elif key == "obs_style" and value in ("follow",) + CHAT_STYLES:
                c[key] = value
            elif key == "obs_view" and value in OBS_VIEWS:
                c[key] = value
            elif key == "obs_align" and value in OBS_ALIGNS:
                c[key] = value
            elif key == "obs_valign" and value in OBS_VALIGNS:
                c[key] = value
            else:
                return {"v": c.get(key), "st": a.obs.state()}
        except (TypeError, ValueError):
            return {"v": c.get(key), "st": a.obs.state()}
        save_config(c)
        st = a.obs.apply() if key in ("obs_enabled", "obs_port") else a.obs.state()
        a.obs.push_cfg()
        return {"v": c[key], "st": st}

    def obs_copy(self):
        url = self._app.obs.state()["url"]
        try:
            from System.Windows.Forms import Clipboard
            ok = self._app._ui(lambda f: Clipboard.SetText(url) or True, self._app.settings)
            return {"ok": bool(ok), "url": url}
        except Exception as e:  # noqa
            log(f"주소 복사 오류: {e!r}")
            return {"ok": False, "url": url}

    def obs_open(self, demo=False):
        st = self._app.obs.state()
        if st["on"]:
            os.startfile(st["url"] + ("?demo=1" if demo else ""))
        return st["on"]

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
        self.t0 = time.monotonic()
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
        self.trans_now, self.trans_v = None, None    # 지금 투명 방식 / 확인 결과 (ok, opaque, unknown)
        self.trans_key = KEY_RGB
        self.trans_warned = False
        self.trans_lock = threading.Lock()
        self.trans_log = collections.deque(maxlen=40)
        self.lock = threading.RLock()
        self.js_lock = threading.Lock()
        self.history = collections.deque(maxlen=120)
        self.ov_ready = False
        self.login_wins = {}
        self.src_url = {"cz": "", "yt": ""}
        self.src_state = {p: {"url": "", "logged": None, "ok": None, "msg": "", "conn": "off", "reason": "", "name": ""}
                          for p in ("cz", "yt")}
        # 연결 감시: 페이지 응답/채팅 읽기/새 채팅/보내기 실패를 보고 끊기면 다시 연결
        self.wd = {p: {"nav_t": time.monotonic(), "msg_t": time.monotonic(), "fail": 0, "bad_since": None,
                       "retry_at": None, "backoff": 0, "ok_since": None, "send_fail": 0} for p in ("cz", "yt")}
        self.acct = {"cz": None, "yt": None}     # 계정 로그인 상태 (True/False/None=모름)
        self.cookie_ready = threading.Event()
        self.update = {"state": "idle"}
        self.update_force = threading.Event()
        self.quitting = False
        self.cookie_lock = threading.Lock()
        self._nv_saved = None
        self.tray = Tray(self)
        self.backdrop = Backdrop(self)
        self.backdrop.bad = self.cfg["hide_capture"] and self.cfg["back_bad"]
        self.cap_err = ""             # 캡처에서 숨기기를 켰는데 적용하지 못한 이유
        self.obs = ObsServer(self)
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
        # v3.4 채팅 흐름: 고유 번호로 중복 거르기 → 0.4초 모아서 시각순 정렬 → 오버레이
        self.seen = {"cz": collections.OrderedDict(), "yt": collections.OrderedDict()}   # 이미 보여 준 메시지 번호
        self.buf = []                 # [도착(monotonic), 정렬 시각(ms), 순번, item]
        self.buf_lock = threading.Lock()
        self.seq = 0
        self.sent_recent = collections.deque(maxlen=30)   # (플랫폼, 글, 보낸 시각): 내 채팅 임시/확정 줄 합치기
        self.yt_recent = collections.deque(maxlen=200)     # 최근 유튜브 줄: 임시 줄 → 확정 줄 짝 맞추기 (on_msgs)
        self.emit_lock = threading.RLock()   # 내보내는 중에 '그 자리에서 바꾸기'가 끼어들지 않게
        # '방금 이상했어' 기록용 (최근 몇 분만 메모리에)
        self.raw_log = {"cz": collections.deque(maxlen=4000), "yt": collections.deque(maxlen=4000)}
        self.render_log = collections.deque(maxlen=3000)
        self.decision_log = collections.deque(maxlen=6000)
        self.last_bug = None
        # v3.7 필터: 내 닉네임(메모리에만), 최근 채팅한 사람(차단 목록에 넣기용, 최근 50명)
        self.my_name = {"cz": "", "yt": ""}
        self.senders = collections.OrderedDict()
        self.flt_count = 0
        self._flt_build()
        # v3.9 링크 보관함 (오래된 것 → 새 것 순서)
        self.link_lock = threading.Lock()
        self.link_seq = self.link_rev = 0
        self.links = load_links(self.cfg["link_max"])
        self.link_pool = collections.OrderedDict()     # 번호 → 주소. 목록을 보는 사이 밀려난 링크도 열 수 있게 조금 더 기억
        for x in self.links:
            self._link_id(x)
        self.links_rehide = False     # 숨겨 둔 오버레이를 보관함 때문에 잠깐 보인 것 → 닫으면 다시 숨김

        # 치지직 주소
        cz = normalize_chzzk(self.cfg.get("chzzk_input")) if self.cfg.get("cz_enabled") else ""
        self.src_url["cz"] = cz or ""
        # 유튜브: 영상 ID면 바로, 채널이면 방송 중인 영상을 찾은 뒤 엶
        kind, val = parse_youtube(self.cfg.get("youtube_input"))
        if not self.cfg.get("yt_enabled"):
            kind, val = "none", None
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
            self.src_state[p]["conn"] = "connecting" if url else "off"
        # '지금 방송 중' 목록을 불러올 도우미 창 두 개 (가벼운 페이지, 화면 밖)
        self.hp = {}
        for p in ("cz", "yt"):
            self.hp[p] = webview.create_window(
                f"{APP_ID}-도우미-{PLAT_NAME[p]}", url=HELPER_URL[p], width=320, height=240,
                x=self.off_x, y=self.off_y + 800, focus=False)
        self.settings = webview.create_window(
            f"채팅 오버레이 v{APP_VERSION} - 설정", html=SETTINGS_HTML, js_api=SettingsApi(self),
            width=560, height=760, resizable=True, min_size=(480, 560), background_color="#111318")
        self.overlay.events.before_show += self._capture_before_show
        self.overlay.events.loaded += self._on_loaded
        for p in ("cz", "yt"):
            self.src[p].events.loaded += (lambda p=p: self._src_loaded(p))
            self.hp[p].events.loaded += (lambda p=p: self._stash(self.hp[p], "hp" + p))
        self.settings.events.closing += self._settings_closing
        # 숨은 창(원본/도우미/오버레이)은 실수로 닫히지 않게 (Alt+F4 등). 종료할 때만 닫힘
        for nm, w in (("cz", self.src["cz"]), ("yt", self.src["yt"]), ("hpcz", self.hp["cz"]),
                      ("hpyt", self.hp["yt"]), ("overlay", self.overlay)):
            w.events.closing += (lambda nm=nm: self._guard_close(nm))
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
            # 결과를 기다리지 않고 바로 넘김 (pywebview의 evaluate_js는 브라우저가 죽으면 끝없이 기다려서)
            with self.js_lock:
                self._ui(lambda f: f.webview.ExecuteScriptAsync(code) and True)
        except Exception as e:  # noqa
            log(f"오버레이 스크립트 오류: {e!r}")

    def start(self):
        self.prev_hwnd = user32.GetForegroundWindow()
        self.register_hotkeys()
        threading.Thread(target=self._loop, daemon=True).start()
        threading.Thread(target=self._src_loop, daemon=True).start()
        threading.Thread(target=self._yt_resolver, daemon=True).start()
        threading.Thread(target=self._live_loop, daemon=True).start()
        threading.Thread(target=self._cookie_loop, daemon=True).start()
        threading.Thread(target=self._update_loop, daemon=True).start()
        threading.Thread(target=self._emit_loop, daemon=True).start()
        threading.Thread(target=self._trans_loop, daemon=True).start()
        self.tray.start()
        self.backdrop.start()
        threading.Thread(target=self.obs.apply, daemon=True).start()
        self.refresh_names_async()
        if not self.cfg.get("recent"):
            self.record_recent_async()
        if os.environ.get("CCO3_DEBUG"):
            threading.Thread(target=self._debug_loop, daemon=True).start()
        if os.environ.get("CCO3_UPDATE_TOKEN"):
            threading.Thread(target=self._health_loop, daemon=True).start()
        if os.environ.get("CCO3_UPDATE_FAILED"):
            v = os.environ["CCO3_UPDATE_FAILED"]
            threading.Thread(target=lambda: (time.sleep(6), self.notice(
                f"⚠ v{v} 업데이트가 정상 실행되지 않아 이전 버전으로 되돌렸어요 (update.log)", ms=15000)), daemon=True).start()
        log(f"시작 v{APP_VERSION}")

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
                    elif cmd == "links":
                        self.enter_links()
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
                    elif cmd.startswith("break "):     # 감시 테스트: 원본 페이지를 엉뚱한 곳으로 보냄
                        p = cmd.split()[1]
                        self._ui(lambda f: f.webview.CoreWebView2.Navigate("https://example.invalid/"), self.src[p])
                    elif cmd.startswith("freeze "):    # 감시 테스트: 읽기 스크립트를 멈춘 것처럼
                        p = cmd.split()[1]
                        self._exec_js(self.src[p], "for (let i = 0; i < 100000; i++) clearInterval(i); window.__src && (window.__src.beat = 1); 1")
                    elif cmd.startswith("disconnect "):
                        log(f"[debug] disconnect -> {self.disconnect(cmd.split()[1])}")
                    elif cmd.startswith("apply "):
                        p = cmd.split()[1]
                        log(f"[debug] apply -> {self.set_source(p, self.cfg['chzzk_input' if p == 'cz' else 'youtube_input'])}")
                    elif cmd.startswith("tray "):
                        self.tray.command(int(cmd.split()[1]))
                    elif cmd == "settings close":
                        self._ui(lambda f: f.Close(), self.settings)
                    elif cmd == "update":
                        self.update_force.set()
                    elif cmd == "doupdate":
                        log(f"[debug] doupdate -> {self.start_update()}")
                    elif cmd == "status":
                        log(f"[debug] status -> {json.dumps(self.status_snapshot(), ensure_ascii=False)}")
                    elif cmd == "cookies":
                        log(f"[debug] cookies -> {self._cookie_tick()}")
                    elif cmd.startswith("sjs "):       # 설정창에서 스크립트
                        log(f"[debug] sjs -> {str(self.settings.evaluate_js(cmd[4:]))[:1500]}")
                    elif cmd.startswith("mode "):
                        self.set_mode(cmd.split()[1])
                    elif cmd.startswith("js "):
                        _, p, code = cmd.split(" ", 2)
                        w = self.overlay if p == "ov" else self.src[p]
                        log(f"[debug] js -> {str(w.evaluate_js(code))[:1500]}")
                    elif cmd.startswith("view "):
                        log(f"[debug] view -> {self.set_view(cmd.split()[1], announce=True)}")
                    elif cmd == "cycle":
                        log(f"[debug] cycle -> {self.cycle_view()}")
                    elif cmd == "bug":
                        log(f"[debug] bug -> {self.capture_bug('debug')}")
                    elif cmd == "bughk":
                        self.capture_bug_hotkey()
                    elif cmd.startswith("feed "):      # 가짜 채팅 넣기: feed cz|yt json-list [init]
                        _, p, rest = cmd.split(" ", 2)
                        init = rest.endswith(" init")
                        self.on_msgs(p, json.loads(rest[:-5] if init else rest), init)
                    elif cmd.startswith("sent "):      # 보낸 것으로 기록만: sent yt 글
                        _, p, text = cmd.split(" ", 2)
                        self.sent_recent.append((p, self._plain([text]), time.time()))
                    elif cmd.startswith("shot "):      # 설정창 화면 캡처: shot 파일경로
                        import base64
                        r = self._cdp_call(self.settings, "Page.captureScreenshot", {"format": "png"}, timeout=10) or {}
                        with open(cmd[5:].strip(), "wb") as f:
                            f.write(base64.b64decode(r.get("data", "")))
                        log("[debug] shot saved")
                    elif cmd == "ovdump":
                        log(f"[debug] ovdump -> {self._exec_js(self.overlay, 'ov.dump()', timeout=4)}")
                    elif cmd == "dump":
                        t = self.overlay.evaluate_js("document.getElementById('list').innerText")
                        log(f"[debug] overlay:\n{t}")
            except Exception as e:  # noqa
                log(f"[debug] 오류 {e!r}")

    # ---------------- 오버레이 창
    def _on_loaded(self):
        try:
            if not self.keyed:
                want, good = self.cfg["trans_method"], self.cfg.get("trans_good")
                if want == "auto":
                    want = good if good in TRANS_ORDER else TRANS_ORDER[0]
                self._trans_apply(want)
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
        self.push_links()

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

    # ---------------- 방송 · 화면 캡처에서 숨기기
    def _capture_before_show(self):
        """창이 처음 보이기 전(UI 스레드)에 미리 숨김. 페이지를 다 읽은 뒤에 하면 그동안 회색 네모가 방송에 찍힘."""
        form = self.overlay.native

        def hide(*_):
            try:
                if self.cfg["hide_capture"] and capture_hide_supported():
                    set_capture_hidden(int(form.Handle.ToInt64()), True)
            except Exception as e:  # noqa
                log(f"캡처에서 숨기기 오류: {e!r}")
        form.HandleCreated += hide          # 창 핸들이 새로 만들어질 때마다 바로 다시 적용
        hide()

    def _apply_capture(self):
        """오버레이 창 + 상자 배경 창에 적용. 창이 새로 만들어지면 풀리므로 _apply_style에서도 부름."""
        on = self.cfg["hide_capture"]
        if on and not capture_hide_supported():
            self.cap_err = "Windows 10 2004 이상에서만 쓸 수 있어요."
            return False
        ok = not self.hwnd or set_capture_hidden(self.hwnd, on)
        self.cap_err = "" if ok or not on else "이 PC에서는 적용하지 못했어요. 방송에 오버레이가 보일 수 있어요."
        bd = self.backdrop
        if bd.hwnd and not set_capture_hidden(bd.hwnd, on) and on and ok and not bd.bad:
            bd.bad = True           # 배경 창만 방송에 찍히지 않게, 상자를 오버레이 창 안에서 그림
            bd.poke()
            self.push_cfg()
        return ok

    def set_hide_capture(self, on):
        with self.lock:
            old = self.cfg["hide_capture"]
            self.cfg["hide_capture"] = on
            ok = self._apply_capture()
            err = self.cap_err
            if on and not ok:
                self.cfg["hide_capture"] = False
                self._apply_capture()
            save_config(self.cfg)
        if old and not on:          # 숨기는 동안 미뤄 둔 투명 확인을 다시 함
            self.trans_v = None
            self.backdrop.checked = None
            self.backdrop.bad = False
            self.push_cfg()
            threading.Thread(target=self.trans_ensure, args=("캡처에서 숨기기 끔",), daemon=True).start()
        return {"v": self.cfg["hide_capture"], "err": err}

    def on_backdrop_ready(self):
        self._apply_capture()
        if self.ov_ready:
            self.push_cfg()

    def push_cfg(self):
        c = {k: self.cfg[k] for k in ("opacity", "max_lines", "font_scale", "show_badge", "auto_hide", "auto_hide_sec",
                                      "view_mode", "fair_share", "chat_style", "bg_opacity", "fade_old", "fade_sec", "nick_color",
                                      "don_hold")}
        c["bd"] = bool(self.backdrop and self.backdrop.ok and not self.backdrop.bad)
        self._ov_js("ov.cfg(" + json.dumps(c) + ")")
        self.obs.push_cfg()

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
        self._apply_capture()
        no_system_backdrop(h)
        if self.trans_now in ("alpha", "compat"):
            user32.SetLayeredWindowAttributes(h, 0, 255 if self.trans_now == "alpha" else 254, 2)     # 이게 없으면 레이어드 창이 아예 안 보임
        user32.SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    # ---------------- 투명 처리
    def _trans_apply(self, method, key=None):
        """투명 방식을 창에 적용. key = 투명으로 볼 색 (색 키 방식에서 보정할 때)."""
        from System.Drawing import Color
        brk = os.environ.get("CCO3_TRANS_BREAK")        # 테스트용: 바탕색을 일부러 어긋나게 ("3,3,3")
        bg = tuple(int(v) for v in brk.split(",")) if brk else KEY_RGB
        self.trans_key = tuple(key or KEY_RGB)

        def f_(f):
            m = (ctypes.c_int * 4)(*([0] * 4 if method == "key" else [-1] * 4))
            if method != "key":
                f.TransparencyKey = Color.Empty
                f.Opacity = 1.0
                f.BackColor = Color.FromArgb(0, 0, 0)
            else:
                f.BackColor = Color.FromArgb(*bg)
                f.TransparencyKey = Color.FromArgb(*self.trans_key)
            h = f.Handle.ToInt64()
            dwmapi.DwmExtendFrameIntoClientArea(h, m)
            return h
        with self.lock:
            if self.mode == "edit":
                return False
            self.trans_now = method
            h = self._ui(f_)
            if h:
                self.hwnd = int(h)
            self._apply_style()
            # 창 전체(내장 브라우저 자리까지)를 새 바탕색으로 다시 칠함: 옛 색이 남으면 그 부분만 불투명해짐
            self._ui(lambda f: user32.RedrawWindow(self.hwnd, None, None, 0x1 | 0x4 | 0x80 | 0x100) and True)
        return True

    def strip_px(self):
        """맨 위 링크 띠(접힌 상태)가 차지할 수 있는 높이. 불투명한 띠를 '투명 안 됨'으로 잘못 보지 않게 확인할 때 뺌."""
        try:
            dpi = int(user32.GetDpiForWindow(wintypes.HWND(self.hwnd))) or 96
        except Exception:  # noqa
            dpi = 96
        return int((10 + 48 * self.cfg["font_scale"] / 100) * dpi / 96)

    def _trans_probe(self, reason):
        if not (self.hwnd and self.visible and self.mode == "view" and user32.IsWindowVisible(self.hwnd)):
            return {"v": "unknown", "why": "hidden", "pts": []}
        if self.cfg["hide_capture"]:        # 화면을 읽어도 오버레이가 안 찍혀서 늘 '투명함'으로 잘못 보임
            return {"v": "skip", "why": "hide_capture", "pts": []}
        self.backdrop.hold = True
        try:
            r = probe_transparency(self.hwnd, top=self.strip_px() + 8)
        finally:
            self.backdrop.hold = False
        if self.cfg["hide_capture"]:        # 확인하는 사이에 켬 → 결과를 믿을 수 없음
            return {"v": "skip", "why": "hide_capture", "pts": []}
        rec = {"at": time.strftime("%H:%M:%S"), "reason": reason, "method": self.trans_now, "key": self.trans_key,
               "sys_backdrop": system_backdrop(self.hwnd), **r}
        try:
            wr = wintypes.RECT()
            user32.GetWindowRect(self.hwnd, ctypes.byref(wr))
            rec["window"] = window_pixels(self.hwnd, [(p["at"][0] + wr.left, p["at"][1] + wr.top) for p in r["pts"]])
            rec["rect"] = [wr.left, wr.top, wr.right - wr.left, wr.bottom - wr.top]
            rec["dpi"] = int(user32.GetDpiForWindow(wintypes.HWND(self.hwnd)))
        except Exception as e:  # noqa
            rec["err"] = repr(e)
        self.trans_log.append(rec)
        log(f"투명 확인: {json.dumps(rec, ensure_ascii=False)}")
        return r

    def _trans_try(self, reason):
        """지금 방식이 잘 되는지. 검게 나오면 한 번 더 보고, 색 키면 실제 색으로 보정해 봄."""
        r = self._trans_probe(reason)
        if r["v"] != "opaque":
            return r["v"]
        time.sleep(0.8)
        r = self._trans_probe(reason + " 재확인")
        if r["v"] != "opaque" or self.trans_now != "key":
            return r["v"]
        cols = collections.Counter(tuple(p["a"]) for p in r["pts"] if p["a"] == p["b"]).most_common(1)
        if cols and cols[0][1] >= 2 and max(cols[0][0]) <= 24:      # 한 가지 색의 거의 검정일 때만
            c = cols[0][0]
            if c != tuple(self.trans_key) and self._trans_apply("key", c):
                log(f"투명 색 보정: {KEY_RGB} → {c}")
                time.sleep(0.4)
                return self._trans_probe("색 보정")["v"]
        return "opaque"

    def trans_ensure(self, reason, reset=False):
        """투명이 되는지 확인하고, '자동'이면 되는 방식으로 바꿈."""
        with self.trans_lock:
            want = self.cfg["trans_method"]
            order = list(TRANS_ORDER) if want == "auto" else [want]
            if want == "auto" and self.cfg.get("trans_good") in order:      # 지난번에 잘 된 방식 먼저
                order.sort(key=lambda m: m != self.cfg["trans_good"])
            if reset or self.trans_now not in order:
                if not self._trans_apply(order[0]):
                    return
                time.sleep(0.4)
            first = self.trans_now
            v = self._trans_try(reason)
            if v == "opaque":
                for m in [m for m in order if m != first]:
                    log(f"투명 안 됨({first}) → {m} 방식으로")
                    if not self._trans_apply(m):
                        return
                    time.sleep(0.4)
                    v = self._trans_try(f"자동 전환 {m}")
                    if v in ("ok", "skip"):     # skip = 확인하는 사이에 캡처에서 숨기기를 켬
                        break
                if v not in ("ok", "skip") and self.trans_now != first:
                    self._trans_apply(first)        # 다 안 되면 처음 방식으로 되돌림
                    v = "opaque"
            self.trans_v = v
            if v == "ok" and want == "auto" and self.cfg.get("trans_good") != self.trans_now:
                self.cfg["trans_good"] = self.trans_now
                save_config(self.cfg)
            if v == "opaque":
                log(f"투명 처리 실패: {json.dumps(display_info(), ensure_ascii=False)}")
                if not self.trans_warned:
                    self.trans_warned = True
                    self.notice("⚠ 배경이 투명하게 안 나와요 — 설정 > 보기 > 투명 방식을 바꿔 보세요", ms=12000)
            self.backdrop.poke()

    def _back_check(self):
        """상자 배경 창이 비쳐 보이는지. 불투명하면 숨기고 상자를 오버레이 창 안에서 그림."""
        bd = self.backdrop
        at = bd.free_points()
        if not at:
            return
        with self.trans_lock:
            bd.hold = True
            try:
                r = probe_transparency(self.hwnd, bd.hwnd, at)
                if r["v"] == "opaque":
                    time.sleep(0.5)
                    at = bd.free_points()       # 그새 채팅이 올라와 상자가 움직였을 수 있음
                    r = probe_transparency(self.hwnd, bd.hwnd, at) if at else {"v": "unknown", "pts": [], "why": "moved"}
            finally:
                bd.hold = False
        if self.cfg["hide_capture"]:        # 확인하는 사이에 켬 → 결과를 믿을 수 없음
            return
        bd.checked = r["v"]
        if r["v"] in ("ok", "opaque") and self.cfg["back_bad"] != (r["v"] == "opaque"):
            self.cfg["back_bad"] = r["v"] == "opaque"
            save_config(self.cfg)
        rec = {"at": time.strftime("%H:%M:%S"), "reason": "상자 배경 창", "method": self.trans_now, **r}
        self.trans_log.append(rec)
        log(f"상자 배경 창 투명 확인: {json.dumps(rec, ensure_ascii=False)}")
        if r["v"] == "opaque":
            bd.bad = True
            bd.poke()
            self.push_cfg()
            log("상자 배경 창이 불투명함 → 창 안에서 그리기")

    def _trans_loop(self):
        """켠 뒤 / 모니터·배율·해상도가 바뀐 뒤 / 못 봤을 때 다시 확인."""
        last, due, tries, bdue, cdue = None, None, 0, 0.0, 0.0
        while not self.quitting:
            time.sleep(0.5)
            try:
                h = self.hwnd
                if not (h and self.keyed and self.visible and self.mode == "view"):
                    continue
                sig = (user32.MonitorFromWindow(h, 2), int(user32.GetDpiForWindow(wintypes.HWND(h))),
                       tuple(user32.GetSystemMetrics(i) for i in (76, 77, 78, 79, 80)))
                now = time.monotonic()
                if sig != last:
                    why = "시작" if last is None else "화면 바뀜"
                    last, due, tries = sig, (now + 1.5, why), 0
                    self.backdrop.checked = None
                if system_backdrop(h) not in (None, 1):     # 윈도우 테마가 바뀌면 pywebview가 다시 켬
                    no_system_backdrop(h)
                    log("윈도우 창 배경(Mica) 다시 끔")
                if self.cfg["hide_capture"] and now >= cdue and not (capture_hidden(h) and (not self.backdrop.hwnd or self.backdrop.bad
                                                                            or capture_hidden(self.backdrop.hwnd))):
                    if not self._apply_capture():       # 창이 다시 만들어지는 등으로 풀렸으면 다시 숨김
                        if not cdue:
                            self.notice("⚠ 오버레이를 방송에서 숨기지 못했어요 — 방송 화면에 보일 수 있어요", ms=15000)
                        cdue = now + 30
                if due and now >= due[0]:
                    why, due = due[1], None
                    self.trans_ensure(why)
                    if self.trans_v == "unknown" and tries < 6:
                        tries += 1
                        due = (time.monotonic() + 10 * tries, "다시 확인")
                elif self.trans_v == "ok" and now >= bdue and self.backdrop.shown and self.backdrop.checked in (None, "unknown"):
                    bdue = now + (3 if self.backdrop.checked is None else 30)
                    self._back_check()
            except Exception as e:  # noqa
                log(f"투명 확인 오류: {e!r}")

    def trans_state(self):
        return {"want": self.cfg["trans_method"], "now": self.trans_now, "v": self.trans_v,
                "boxes": "창 안" if self.backdrop.bad else "배경 창",
                "hide_capture": self.cfg["hide_capture"], "capture_hidden": capture_hidden(self.hwnd)}

    def trans_report(self):
        return {"state": self.trans_state(), "key": self.trans_key, "displays": display_info(),
                "sys_backdrop": system_backdrop(self.hwnd) if self.hwnd else None, "dark_apps": self._ui(lambda f: f.is_dark_theme()),
                "windows": sys.getwindowsversion()[:3], "browser_args": os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"),
                "webview2": self._ui(lambda f: str(f.webview.CoreWebView2.Environment.BrowserVersionString)),
                "checks": list(self.trans_log)}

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
            r = self._exec_js(self.src[p], code, timeout=8)
            if r == "ok":
                log(f"{p}: 읽기 스크립트 넣음")
        except Exception as e:  # noqa
            log(f"{p}: 스크립트 주입 오류 {e!r}")

    PROBE_JS = ("(window.__src ? {s: 1, ok: window.__src.ok, b: Date.now() - (window.__src.beat || 0), href: location.href}"
                " : {s: 0, href: String(location.href)})")
    BACKOFF = (5, 15, 30, 60, 120, 300)
    QUIET_RELOAD = 15 * 60      # 새 채팅이 이만큼 없으면 조용히 새로고침
    BAD_GRACE = 45              # 페이지를 연 뒤 이만큼 지나도 채팅을 못 읽으면 '끊김'

    def _src_loop(self):
        """연결 감시: 읽기 스크립트가 늘 들어 있게 + 끊기면 점점 간격을 늘려 가며 다시 연결."""
        n = 0
        while not self.quitting:
            time.sleep(2.5)
            n += 1
            if n % 4 == 0:
                self._check_browser()
            for p in ("cz", "yt"):
                try:
                    self._watch(p)
                except Exception as e:  # noqa
                    log(f"{p}: 감시 오류 {e!r}")

    def _check_browser(self):
        """내장 브라우저(WebView2) 자체가 죽으면 새로고침으로는 못 살려서, 프로그램을 다시 시작."""
        try:
            self._exec_js(self.hp["cz"], "1", timeout=6)
            self._wv_dead = 0
        except Exception as e:  # noqa
            if self.hp["cz"].native is None:
                return
            self._wv_dead = getattr(self, "_wv_dead", 0) + 1
            log(f"내장 브라우저 응답 없음 {self._wv_dead}: {e!r}"[:200])
            if self._wv_dead >= 3:
                self.restart_self()

    def restart_self(self):
        if getattr(self, "_restarting", False):
            return
        if os.environ.get("CCO3_RESTARTED") and time.monotonic() - self.t0 < 180:
            if not getattr(self, "_restart_warned", False):
                self._restart_warned = True
                log("내장 브라우저가 또 멈춤 → 자동 재시작 안 함")
                self.notice("⚠ 내장 브라우저가 멈췄어요 — 트레이에서 종료 후 다시 켜 주세요", ms=15000)
            return
        self._restarting = True
        log("내장 브라우저가 멈춤 → 프로그램 다시 시작")
        self.notice("⚠ 내장 브라우저가 멈춰서 프로그램을 다시 시작할게요", ms=4000)
        try:
            env = dict(os.environ, CCO3_RESTARTED="1", PYINSTALLER_RESET_ENVIRONMENT="1")
            args = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)]
            subprocess.Popen(args, env=env, close_fds=True, creationflags=0x00000008 | 0x00000200)
        except Exception as e:  # noqa
            log(f"다시 시작 실패: {e!r}")
        time.sleep(1)
        self.quit(save_cookies=False)

    def _watch(self, p):
        st, w = self.src_state[p], self.wd[p]
        now = time.monotonic()
        url = self.src_url[p]
        if not url or self.src[p].native is None:
            if st["conn"] != "off":
                st.update(conn="off", reason="")
            w["retry_at"] = None
            return
        if st["conn"] == "lost" and w["retry_at"]:
            if now >= w["retry_at"]:
                log(f"{p}: 다시 연결 시도 ({st['reason']})")
                w["retry_at"] = None
                self._navigate(p, url, keep_lost=True)
            return
        try:
            r = self._exec_js(self.src[p], self.PROBE_JS, timeout=6) or {}
            w["fail"] = 0
        except Exception as e:  # noqa
            w["fail"] += 1
            log(f"{p}: 페이지 확인 실패 {w['fail']} {e!r}"[:200])
            if w["fail"] >= 3:
                self._lost(p, "페이지 응답 없음")
            return
        good, reason = False, ""
        if not r.get("s"):
            if str(r.get("href") or "").startswith("http"):
                self._inject(p)
            reason = "채팅 페이지가 안 열림"
        elif (r.get("b") or 0) > 30000:
            reason = "채팅 감시가 멈춤"
        elif r.get("ok") is not True:
            reason = "채팅을 못 읽음"
        else:
            good = True
        if good:
            w["bad_since"] = None
            if st["conn"] != "ok":
                was_lost = st["conn"] == "lost"
                st.update(conn="ok", reason="")
                w["ok_since"] = now
                if was_lost:
                    log(f"{p}: 다시 연결됨")
                    self.notice(f"✓ {PLAT_NAME[p]} 다시 연결됐어요", warn=False, ms=4000)
            elif w["ok_since"] and now - w["ok_since"] > 120:
                w["backoff"] = 0
            if now - max(w["msg_t"], w["nav_t"]) > self.QUIET_RELOAD:
                log(f"{p}: 새 채팅이 {self.QUIET_RELOAD // 60}분 동안 없어서 새로고침")
                self._navigate(p, url)
            return
        if w["bad_since"] is None:
            w["bad_since"] = now
        if now - w["bad_since"] > 20 and now - w["nav_t"] > self.BAD_GRACE:   # 잠깐 새로고침 정도는 봐 줌
            self._lost(p, reason)

    def _lost(self, p, reason):
        st, w = self.src_state[p], self.wd[p]
        if st["conn"] == "lost" and w["retry_at"]:
            return
        first = st["conn"] != "lost"
        delay = self.BACKOFF[min(w["backoff"], len(self.BACKOFF) - 1)]
        w["backoff"] += 1
        w.update(retry_at=time.monotonic() + delay, bad_since=None, fail=0, ok_since=None, send_fail=0)
        st.update(conn="lost", reason=reason)
        log(f"{p}: 연결 끊김 ({reason}) → {delay}초 뒤 다시 연결")
        if first:
            self.notice(f"⚠ {PLAT_NAME[p]} 연결 끊김 ({reason}) — 다시 연결할게요")

    def notice(self, text, warn=True, ms=8000, line=True):
        """오버레이에 알림 (보이기/숨기기 상태는 그대로 둠)."""
        self._ov_js(f"ov.toast({json.dumps(text)}, {int(ms)}, {'true' if warn else 'false'})")
        if line and warn:
            self._ov_js(f"ov.sys({json.dumps(text)}, 20000)")

    def _navigate(self, p, url, keep_lost=False):
        self.src_url[p] = url or ""
        st = self.src_state[p]
        st.update(url=url or "", logged=None, ok=None)
        if not url:
            st.update(conn="off", reason="")
        elif not (keep_lost and st["conn"] == "lost"):
            st.update(conn="connecting", reason="")
        now = time.monotonic()
        self.wd[p].update(nav_t=now, msg_t=now, bad_since=None, fail=0)
        win = self.src[p]

        def nav(f):
            if url:
                f.webview.CoreWebView2.Navigate(url)
            else:
                f.webview.CoreWebView2.NavigateToString(BLANK_HTML)
            return True
        if win.native is not None:
            if not self._ui(nav, win):     # 내장 브라우저가 죽은 경우: load_url은 끝없이 기다리므로 쓰지 않음
                log(f"{p}: 페이지 이동 실패 (내장 브라우저 응답 없음)")
            return
        if url:
            win.load_url(url)
        else:
            win.load_html(BLANK_HTML)

    # ---------------- 채팅 흐름 (중복 거르기 / 순서 / 내 채팅 합치기)
    SEEN_MAX = 6000          # 플랫폼마다 기억하는 메시지 번호 수 (오래된 것부터 잊음)
    ORDER_DELAY = 0.4        # 이만큼 모았다가 시각순으로 내보냄
    OWN_WINDOW = 60          # 임시 줄이 나온 뒤 이 시간 안에 온 같은 사람·같은 글의 확정 줄은 그 자리에서 바꿈
    SENT_WINDOW = 20         # 번호 모양을 모를 때: 보낸 뒤 이 시간 안의 같은 글만 '임시 → 확정'으로 봄
    SAME_WINDOW = 5          # 유튜브: 같은 사람이 같은 글을 이 시간 안에 또 올리면 한 줄로 봄

    @staticmethod
    def _plain(parts):
        out = []
        for x in parts or []:
            if isinstance(x, str):
                out.append(x)
            elif isinstance(x, dict):
                out.append(str(x.get("a") or ""))
        return re.sub(r"\s+", " ", "".join(out)).strip()

    def _decide(self, p, item, decision, extra=""):
        self.decision_log.append({"at": round(time.time(), 3), "s": p, "id": item.get("id", ""), "k": item.get("k", ""),
                                  "n": item.get("n", ""), "text": self._plain(item.get("p"))[:200],
                                  "decision": decision, "why": extra})

    @staticmethod
    def _yt_kind(mid):
        """유튜브 줄 번호의 종류. 임시 줄(보내자마자 페이지가 그림)은 'CKTr…'처럼 C+A~P,
        서버가 확정한 줄은 'ChwK…'처럼 C+g~v 로 시작 (번호 앞부분의 형식이 다름)."""
        if re.match(r"C[A-P]", mid or ""):
            return "tmp"
        if re.match(r"C[g-v]", mid or ""):
            return "ok"
        return "?"

    def _yt_pair(self, item, now, init=False):
        """새 유튜브 줄이 이미 있는 줄과 같은 채팅인지. ('replace'|'drop', 있던 줄 키) 또는 ('', '')"""
        text, kind = self._plain(item["p"]), self._yt_kind(item["id"])
        u, n, t = item.get("u") or "", item["n"].lower(), item["t"]
        same = [e for e in self.yt_recent if text and e["text"] == text
                and (e["u"] == u if e["u"] and u else e["n"] == n)]
        hit = None
        if kind != "tmp":        # 확정 줄: 아직 짝이 없는 가장 오래된 임시 줄의 자리로
            hit = next((e for e in same if e["kind"] == "tmp" and now - e["at"] < self.OWN_WINDOW), None)
        elif not init:           # 임시 줄이 확정 줄보다 늦게 읽힌 경우
            late = next((e for e in same if e["kind"] == "ok" and not e["paired"] and now - e["at"] < self.SAME_WINDOW), None)
            if late:
                late["paired"] = True
                return "drop", late["k"]
        if not hit and not init and "?" in [kind] + [e["kind"] for e in same]:     # 번호 모양을 모름: 방금 보낸 글일 때만
            if any(sp == "yt" and st == text and now - at < self.SENT_WINDOW for sp, st, at in list(self.sent_recent)):
                hit = next((e for e in same if not e["paired"] and now - e["at"] < self.SENT_WINDOW), None)
        if hit:
            old = hit["k"]
            hit.update(k=item["k"], kind=kind, t=t, paired=True, u=hit["u"] or u)
            return "replace", old
        if kind != "tmp" and not init:      # 안전장치: 같은 사람 + 같은 글이 5초 안에 또 (서버 시각 기준, 없으면 읽은 시각)
            for e in same:
                if e["kind"] == "tmp" or e["init"]:
                    continue
                gap = abs(t - e["t"]) / 1000 if t and e["t"] else now - e["at"]
                if gap <= self.SAME_WINDOW:
                    old, e["k"] = e["k"], item["k"]
                    return "replace", old
        self.yt_recent.append({"k": item["k"], "text": text, "u": u, "n": n, "t": t, "at": now, "kind": kind,
                               "paired": False, "init": bool(init)})
        return "", ""

    def _seen_add(self, p, mid):
        d = self.seen[p]
        d[mid] = time.time()
        d.move_to_end(mid)
        while len(d) > self.SEEN_MAX:
            d.popitem(last=False)

    # ---------------- 필터 (차단 / 강조 / 후원 강조) — 여기 한 곳에서 걸러서 오버레이와 송출 화면이 똑같음
    def _flt_build(self):
        c = self.cfg
        lw = lambda k: [w.lower() for w in c.get(k) or [] if w]
        users_u, users_n = set(), set()
        for x in c.get("bl_users") or []:
            if x.get("u"):
                users_u.add((x["p"], x["u"]))
            elif x.get("n"):        # 고유값을 모를 때만 닉네임으로
                users_n.add((x["p"], x["n"].lower()))
        kw = lw("kw_words")
        if c.get("kw_self"):
            kw += [n.lower() for n in self.my_name.values() if len(n or "") >= 2]
        self._flt = {"bw": lw("bl_words"), "bots": set(lw("bl_bots")), "uu": users_u, "un": users_n,
                     "cmd": bool(c.get("bl_cmd")), "kw": kw, "don": bool(c.get("don_hl")), "min": int(c.get("don_min") or 0)}

    def _filter(self, item):
        """차단이면 이유(문자열), 아니면 None. 강조/후원 표시(hl, pin, bc, av)도 여기서 붙임."""
        F = self._flt
        p, n, u = item["s"], item["n"], item.get("u") or ""
        nl = n.lower()
        text = self._plain(item["p"])
        tl = text.lower()
        if u and (p, u) in F["uu"]:
            return "차단한 사람"
        if nl and (p, nl) in F["un"]:
            return "차단한 사람(닉네임)"
        if nl and nl in F["bots"]:
            return "봇"
        if F["cmd"] and text.startswith("!") and not item.get("x"):
            return "명령어"
        for w in F["bw"]:
            if w in tl:
                return "차단 단어"
        if any(w and w in tl for w in F["kw"]):
            item["hl"] = 1
        x = item.get("x") or ""
        if x:
            av = 0
            if item.get("a"):
                av = amount_krw(item["a"]) if p == "yt" else int(re.sub(r"\D", "", item["a"]) or 0)
            item["av"] = av
            if not item.get("bc"):
                item["bc"] = tier_color(av) if x in ("don", "stk") else "#0F9D58"
            if F["don"] and (x in ("mem", "sub") or av >= F["min"]):
                item["pin"] = 1
        return None

    def _sender_add(self, item):
        if not item.get("n"):
            return
        key = (item["s"], item.get("u") or "n:" + item["n"].lower())
        self.senders[key] = {"p": item["s"], "u": item.get("u") or "", "n": item["n"], "t": self._plain(item["p"])[:40],
                             "at": time.time()}
        self.senders.move_to_end(key)
        while len(self.senders) > 50:
            self.senders.popitem(last=False)

    def filter_state(self):
        blocked = {(x["p"], x["u"] or "n:" + x["n"].lower()) for x in self.cfg.get("bl_users") or []}
        rec = [dict(v, b=(k in blocked or (v["p"], "n:" + v["n"].lower()) in blocked)) for k, v in reversed(self.senders.items())]
        return {"recent": rec, "me": {p: bool(n) for p, n in self.my_name.items()},
                "me_names": dict(self.my_name), "hidden": self.flt_count}

    def block_user(self, p, u, n, on=True):
        lst = [x for x in self.cfg.get("bl_users") or []
               if not (x["p"] == p and ((u and x["u"] == u) or (not u and not x["u"] and x["n"].lower() == str(n).lower())))]
        if on:
            lst.append({"p": p, "u": u or "", "n": n or ""})
        self.cfg["bl_users"] = clean_users(lst)
        save_config(self.cfg)
        self._flt_build()
        return self.cfg["bl_users"]

    def on_msgs(self, p, msgs, init=False):
        self.wd[p]["msg_t"] = time.monotonic()
        now_w, now_m = time.time(), time.monotonic()
        # 고유 번호가 없을 때만 쓰는 예비 규칙: 페이지를 다시 불러올 때 들어오는 '처음 N줄' 중 이미 보여 준 것
        sig = {(h["s"], h["n"], json.dumps(h["p"], ensure_ascii=False)) for h in self.history} if init else set()
        out, reps = [], []
        for m in msgs or []:
            if not isinstance(m, dict):
                continue
            item = {"s": p, "n": str(m.get("n", ""))[:60], "c": str(m.get("c", ""))[:40],
                    "a": str(m.get("a", ""))[:30], "p": m.get("p") or [],
                    "id": str(m.get("id") or "")[:120], "u": str(m.get("u") or "")[:80]}
            urls, short = find_links(item["p"], m.get("l"))
            if urls:
                item["pl"] = short      # 오버레이에는 주소 대신 🔗 (송출 화면과 기록은 원래 글 그대로)
            x = str(m.get("x") or "")
            if x in ("don", "stk", "mem", "sub"):
                item["x"] = x
                bc = str(m.get("bc") or "")
                if re.fullmatch(r"#[0-9a-fA-F]{6}", bc):
                    item["bc"] = bc
            try:
                item["t"] = int(m.get("t") or 0)
            except (TypeError, ValueError):
                item["t"] = 0
            self.seq += 1
            item["k"] = f"{p}:{item['id']}" if item["id"] else f"{p}:x{self.seq}"
            self.raw_log[p].append({"at": round(now_w, 3), "init": bool(init), "id": item["id"], "t": item["t"],
                                    "ta": m.get("ta"), "n": item["n"], "a": item["a"], "x": item.get("x", ""),
                                    "text": self._plain(item["p"])[:300]})
            if not init or not (item["id"] and item["id"] in self.seen[p]):
                self._sender_add(item)
            why = self._filter(item)
            if why:
                if item["id"]:
                    self._seen_add(p, item["id"])
                self.flt_count += 1
                self._decide(p, item, "hide", why)
                continue
            if item["id"]:
                if item["id"] in self.seen[p]:
                    self._decide(p, item, "drop", "이미 보여 준 번호" + (" (다시 불러옴)" if init else ""))
                    continue
                self._seen_add(p, item["id"])
            elif init and (p, item["n"], json.dumps(item["p"], ensure_ascii=False)) in sig:
                self._decide(p, item, "drop", "번호 없음 + 다시 불러온 같은 줄")
                continue
            # 유튜브는 내가 보낸 글을 임시 줄로 먼저 그렸다가 번호가 다른 확정 줄로 다시 그림 → 그 자리에서 바꿈
            if p == "yt" and not item.get("x"):
                act, old = self._yt_pair(item, now_w, init)
                if act == "replace":
                    reps.append((old, item))
                    self._decide(p, item, "replace", f"같은 채팅 {old} → 그 자리에서 바꿈")
                    continue
                if act == "drop":
                    self._decide(p, item, "drop", f"이미 확정 줄 {old} 이(가) 있는 임시 줄")
                    continue
            self._decide(p, item, "show", "초기 줄" if init else "")
            if item.get("x"):
                log(f"{p}: 후원/특별 줄 x={item['x']} 금액={item.get('a') or '-'} 강조={'예' if item.get('pin') else '아니오'}"
                    f" 이미지={sum(1 for z in item['p'] if isinstance(z, dict))}")
            out.append(item)
            if urls:
                self.add_links(item, urls, init)
        for oldk, item in reps:
            i = next((i for i, o in enumerate(out) if o["k"] == oldk), None)
            if i is not None:        # 임시 줄과 확정 줄이 한 묶음으로 같이 들어온 경우
                out[i] = item
            else:
                self._emit_rep(oldk, item)
        if not out:
            return
        if init:
            # 처음 불러온 채팅(init)은 바로 보여 줌 ('새 채팅'으로 치지 않음 → 자동 숨김 타이머 안 켬)
            out.sort(key=lambda x: x["t"] or 0)
            self._emit(out, init=True)
            return
        with self.buf_lock:
            for item in out:
                self.seq += 1
                self.buf.append([now_m, item["t"] or int(now_w * 1000), self.seq, item])

    # ---------------- 링크 보관함
    def _link_id(self, x):
        self.link_seq += 1
        x["id"] = self.link_seq
        self.link_pool[x["id"]] = x["u"]
        while len(self.link_pool) > 200:
            self.link_pool.popitem(last=False)

    def add_links(self, item, urls, init=False):
        """걸러진 뒤 화면에 나가는 채팅의 링크만 모음. 같은 주소가 또 올라오면 맨 위로 옮김."""
        fresh = False
        with self.link_lock:
            for u in urls:
                old = next((x for x in self.links if x["u"] == u), None)
                if old and init:        # 다시 불러온 지난 채팅
                    continue
                if old:
                    self.links.remove(old)
                x = {"u": u, "n": item["n"], "s": item["s"], "t": item["t"] or int(time.time() * 1000)}
                self._link_id(x)
                self.links.append(x)
                fresh = True
            if not fresh:
                return
            if init:
                self.links.sort(key=lambda x: x["t"])
            del self.links[:-self.cfg["link_max"]]
            save_links(self.links)
        self.push_links(fresh=not init)

    def trim_links(self, n=None):
        with self.link_lock:
            n = self.cfg["link_max"] if n is None else n
            self.links = self.links[-n:] if n else []
            save_links(self.links)
        self.push_links()

    def push_links(self, fresh=False):
        with self.link_lock:
            self.link_rev += 1
            args = [[dict(x) for x in reversed(self.links)], self.cfg["link_max"], self.link_rev, bool(fresh)]
        self._ov_js("ov.lkSet(" + ", ".join(json.dumps(a, ensure_ascii=False) for a in args) + ")")

    def open_link(self, lid):
        url = clean_url(self.link_pool.get(lid) or "") if isinstance(lid, int) and lid in self.link_pool else ""
        if not url:
            return
        try:
            os.startfile(url)       # http(s)만 → 기본 브라우저
        except OSError as e:
            log(f"링크 열기 오류: {e!r}")
            self._ov_js(f"ov.toast({json.dumps('링크를 열지 못했어요')}, 4000, true)")
            return
        # 보관함만 연 것이면 닫음 (게임을 앞으로 되돌리면 브라우저가 가려지니 그대로 둠). 채팅 입력 중이면 입력창 유지
        self.exit_links(restore=False)

    def enter_links(self):
        """보관함만 열기/닫기 (단축키). 채팅 입력 중이면 쓰던 글을 두고 목록만 펼침."""
        with self.lock:
            if not self.hwnd:
                return
            if self.mode == "links":
                return self.exit_links()
            if self.mode == "chat":
                return self._ov_js("ov.lkToggle()")
            fg = user32.GetForegroundWindow()
            if fg and fg != self.hwnd:
                self.prev_hwnd = fg
            if self.mode == "edit":
                self.set_mode("view")
            self.links_rehide = not self.visible
            if not self.visible:
                self.visible = True
                user32.ShowWindow(self.hwnd, SW_SHOWNA)
            self.mode = "links"
            self._apply_style()
            self._ov_js(f"ov.setMode('links', null, {json.dumps(self.links_rehide)})")
            force_foreground(self.hwnd)
            self._focus_overlay()

    def exit_links(self, restore=True):
        with self.lock:
            if self.mode != "links":
                return
            self.mode = "view"
            self._ov_js("ov.setMode('view')")
            self._apply_style()
            if self.links_rehide:
                self.links_rehide = False
                self.visible = False
                user32.ShowWindow(self.hwnd, SW_HIDE)
                self.backdrop.poke()
            if restore and self.prev_hwnd and user32.IsWindow(self.prev_hwnd):
                force_foreground(self.prev_hwnd)

    def _emit(self, items, init=False):
        self.history.extend(items)
        now = round(time.time(), 3)
        for it in items:
            self.render_log.append({"at": now, "op": "add", "init": init, "view": self.cfg.get("view_mode"), "k": it["k"],
                                    "s": it["s"], "n": it["n"], "t": it["t"], "text": self._plain(it["p"])[:300]})
        self._ov_js("ov.add(" + json.dumps(items, ensure_ascii=False) + (")" if init else ", true)"))
        self.obs.add(items)     # 방송 송출 화면은 오버레이 숨김/자동 숨김과 상관없이 받음

    def _emit_rep(self, oldk, item):
        with self.emit_lock:
            with self.buf_lock:      # 아직 화면에 안 나간 줄이면 나가기 전에 바꿈 (순서는 그대로)
                for x in self.buf:
                    if x[3].get("k") == oldk:
                        x[3] = item
                        return
            self._emit_rep_now(oldk, item)

    def _emit_rep_now(self, oldk, item):
        for i, h in enumerate(self.history):
            if h.get("k") == oldk:
                self.history[i] = item
        self.render_log.append({"at": round(time.time(), 3), "op": "replace", "old": oldk, "view": self.cfg.get("view_mode"),
                                "k": item["k"], "s": item["s"], "n": item["n"], "t": item["t"],
                                "text": self._plain(item["p"])[:300]})
        self._ov_js(f"ov.rep({json.dumps(oldk)}, {json.dumps(item, ensure_ascii=False)})")
        self.obs.rep(oldk, item)

    def _emit_loop(self):
        """0.4초 모은 채팅을 플랫폼 시각순으로 내보냄. 한꺼번에 몰려오면(유튜브 묶음) 0.6초쯤에 걸쳐 나눠서."""
        while not self.quitting:
            time.sleep(0.1)
            try:
                with self.emit_lock:
                    with self.buf_lock:
                        if not self.buf:
                            continue
                        cut = time.monotonic() - self.ORDER_DELAY
                        ready = [x for x in self.buf if x[0] <= cut]
                        if not ready:
                            continue
                        ready.sort(key=lambda x: (x[1], x[2]))
                        n = len(ready) if len(ready) <= 3 else max(2, -(-len(ready) // 6))
                        take = ready[:n]
                        ids = {id(x) for x in take}
                        self.buf = [x for x in self.buf if id(x) not in ids]
                    self._emit([x[3] for x in take])
            except Exception as e:  # noqa
                log(f"채팅 내보내기 오류: {e!r}")

    def drop_pending(self, p):
        with self.buf_lock:
            self.buf = [x for x in self.buf if x[3]["s"] != p]

    # ---------------- 보기 모드
    def set_view(self, v, announce=False):
        if v not in VIEW_MODES:
            return self.cfg["view_mode"]
        self.cfg["view_mode"] = v
        save_config(self.cfg)
        self.push_cfg()
        log(f"보기 모드: {v}")
        if announce:
            self.toast(f"보기: {VIEW_NAME[v]}")
        return v

    def cycle_view(self):
        cur = self.cfg.get("view_mode", "mix")
        i = VIEW_MODES.index(cur) if cur in VIEW_MODES else 0
        return self.set_view(VIEW_MODES[(i + 1) % len(VIEW_MODES)], announce=True)

    # ---------------- '방금 이상했어' (버그 기록)
    BUG_SECONDS = 120
    SECRET_RE = re.compile(
        r"(?i)\b(NID_AUT|NID_SES|NID_JKL|SAPISID|APISID|HSID|SSID|SID|LOGIN_INFO|__Secure-[\w-]+|extraToken|"
        r"accessToken|refreshToken|access_token|refresh_token|Authorization|SAPISIDHASH|cookie|password|passwd)"
        r"(\\?[\"']?\s*[:=]\s*\\?[\"']?)([^\s;\"'&,}\]]+)")

    def _scrub(self, text):
        return self.SECRET_RE.sub(lambda m: m.group(1) + m.group(2) + "<삭제됨>", text)

    def _bug_dir(self):
        return os.path.join(data_dir(), "bugreports")

    def capture_bug(self, source="button"):
        """최근 2분 동안의 원본 채팅/화면에 나온 줄/중복 판단/로그/설정을 폴더+zip으로 저장. 쿠키·토큰은 넣지 않음."""
        try:
            ts = time.strftime("%Y%m%d-%H%M%S")
            d = os.path.join(self._bug_dir(), ts)
            os.makedirs(d, exist_ok=True)
            cut = time.time() - self.BUG_SECONDS

            def jl(name, rows):
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    for r in rows:
                        f.write(self._scrub(json.dumps(r, ensure_ascii=False)) + "\n")
            jl("raw_chzzk.jsonl", [r for r in list(self.raw_log["cz"]) if r["at"] >= cut])
            jl("raw_youtube.jsonl", [r for r in list(self.raw_log["yt"]) if r["at"] >= cut])
            jl("rendered.jsonl", [r for r in list(self.render_log) if r["at"] >= cut])
            jl("dedupe.jsonl", [r for r in list(self.decision_log) if r["at"] >= cut])
            with self.buf_lock:
                pend = [{"s": x[3]["s"], "k": x[3]["k"], "sort_t": x[1], "text": self._plain(x[3]["p"])[:200]} for x in self.buf]
            jl("pending.jsonl", pend)
            # 지금 오버레이에 보이는 줄 (화면 그대로)
            try:
                dom = self._exec_js(self.overlay, "window.ov && ov.dump ? ov.dump() : null", timeout=4)
                dom = json.loads(dom) if isinstance(dom, str) else {}
            except Exception as e:  # noqa
                dom = {"err": repr(e)}
            with open(os.path.join(d, "overlay_now.txt"), "w", encoding="utf-8") as f:
                f.write(self._scrub(f"보기 모드: {dom.get('view')}  (class: {dom.get('cls')})\n\n"
                                    f"== 혼합 ==\n{dom.get('mix', '')}\n\n== 치지직 칸 ==\n{dom.get('cz', '')}\n\n"
                                    f"== 유튜브 칸 ==\n{dom.get('yt', '')}\n" + (f"\n오류: {dom['err']}\n" if dom.get("err") else "")))
            # 최근 로그
            lines = []
            lp = os.path.join(data_dir(), "debug.log")
            for fp in (lp + ".old", lp):
                try:
                    with open(fp, encoding="utf-8", errors="replace") as f:
                        lines.extend(f.readlines())
                except OSError:
                    pass
            with open(os.path.join(d, "debug_log_tail.txt"), "w", encoding="utf-8") as f:
                f.write(self._scrub("".join(lines[-400:])))
            # 버전/설정/상태 (쿠키·토큰 없음: 설정 파일엔 원래 없고, 혹시 몰라 이름으로도 거름)
            cfg = {k: v for k, v in self.cfg.items() if not re.search(r"(?i)cookie|token|secret|pass|auth", k)}
            info = {"app": APP_NAME, "version": APP_VERSION, "captured_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "trigger": source, "seconds": self.BUG_SECONDS, "python": sys.version.split()[0],
                    "frozen": bool(getattr(sys, "frozen", False)), "config": cfg, "status": self.status_snapshot(),
                    "hotkey_errors": {str(k): v for k, v in self.hk_errors.items()},
                    "seen_ids": {p: len(self.seen[p]) for p in ("cz", "yt")},
                    "counts": {"raw_cz": len(self.raw_log["cz"]), "raw_yt": len(self.raw_log["yt"]),
                               "rendered": len(self.render_log), "decisions": len(self.decision_log)}}
            with open(os.path.join(d, "info.json"), "w", encoding="utf-8") as f:
                f.write(self._scrub(json.dumps(info, ensure_ascii=False, indent=2)))
            try:
                tr = self.trans_report()
            except Exception as e:  # noqa
                tr = {"err": repr(e), "checks": list(self.trans_log)}
            with open(os.path.join(d, "transparency.json"), "w", encoding="utf-8") as f:
                f.write(self._scrub(json.dumps(tr, ensure_ascii=False, indent=1)))
            with open(os.path.join(d, "README.txt"), "w", encoding="utf-8") as f:
                f.write("채팅 오버레이 '방금 이상했어' 기록\n"
                        f"- 최근 {self.BUG_SECONDS}초 동안 치지직/유튜브에서 읽은 원본 채팅(raw_*.jsonl), 오버레이에 나온 줄(rendered.jsonl),\n"
                        "  중복 거르기 판단(dedupe.jsonl), 지금 화면(overlay_now.txt), 투명 처리·모니터 정보(transparency.json), 최근 로그, 버전/설정(info.json)\n"
                        "- 로그인 쿠키·토큰은 들어 있지 않아요. 남의 닉네임/채팅 글은 들어 있으니 공유할 때 참고하세요.\n")
            zp = shutil.make_archive(d, "zip", d)
            self.last_bug = d
            log(f"버그 기록 저장: {d} ({source})")
            return {"ok": True, "path": d, "zip": zp}
        except Exception as e:  # noqa
            log(f"버그 기록 저장 오류: {e!r}")
            return {"ok": False, "msg": f"저장 실패: {e}"}

    def capture_bug_hotkey(self):
        r = self.capture_bug("hotkey")
        if r.get("ok"):
            self.notice(f"🐞 기록 저장함: {r['path']}", warn=False, ms=7000, line=False)
            self.tray.balloon("'방금 이상했어' 기록 저장됨", r["path"] + "\n이 알림을 누르면 폴더가 열려요.")
        else:
            self.notice("⚠ " + r.get("msg", "기록 저장 실패"), ms=6000, line=False)

    def open_bug(self, path=None):
        path = path or self.last_bug
        base = os.path.normcase(os.path.abspath(self._bug_dir()))
        if path and os.path.normcase(os.path.abspath(path)).startswith(base) and os.path.isdir(path):
            os.startfile(path)
            return True
        if os.path.isdir(self._bug_dir()):
            os.startfile(self._bug_dir())
            return True
        return False

    def on_src_status(self, p, st):
        if isinstance(st, dict):
            self.src_state[p]["logged"] = st.get("logged")
            self.src_state[p]["ok"] = st.get("ok")
            self.my_name[p] = str(st.get("me") or "")[:60]     # 내 닉네임 (강조용, 메모리에만)
            self._flt_build()
            log(f"{p}: 상태 logged={st.get('logged')} ok={st.get('ok')} me={'있음' if st.get('me') else '없음'}")
            if st.get("logged") is True:
                self.set_acct(p, True)
            elif st.get("logged") is False and st.get("ok") and self.acct[p] is not False:
                self.live_force.set()   # 정말 풀렸는지 계정 쪽에서 다시 확인

    def set_acct(self, p, logged):
        """계정 로그인 상태 반영. 로그인돼 있던 게 풀리면 오버레이에 알림."""
        if logged is None:
            return
        self.acct[p] = bool(logged)
        key = p + "_was_logged"
        if logged:
            if not self.cfg.get(key):
                self.cfg[key] = True
                save_config(self.cfg)
        elif self.cfg.get(key):
            # 치지직: 한 번은 마지막으로 확인된 로그인 쿠키(백업)로 되살려 보고, 그래도 안 되면 '풀림' 알림
            if p == "cz" and not getattr(self, "_nv_tried", False):
                self._nv_tried = True
                threading.Thread(target=self._nv_restore, daemon=True).start()
                return
            self.cfg[key] = False
            save_config(self.cfg)
            log(f"{p}: 로그인 풀림")
            self.notice(f"⚠ {PLAT_NAME[p]} 로그인 풀림 — 설정 > 계정에서 다시 로그인", ms=12000)

    def status_snapshot(self):
        src = {}
        for p in ("cz", "yt"):
            d = dict(self.src_state[p])
            d["enabled"] = bool(self.cfg.get(p + "_enabled"))
            d["input"] = self.cfg.get("chzzk_input" if p == "cz" else "youtube_input", "")
            d["acct"] = self.acct[p]
            src[p] = d
        upd = {k: v for k, v in (self.update or {}).items() if k != "assets"}
        return {"src": src, "vis": self.visible, "upd": dict(upd, cur=current_version()),
                "hk": self.cfg["toggle_hotkey"], "obs": self.obs.state(),
                "trans": self.trans_state(), "cap_err": self.cap_err}

    def refresh_names_async(self):
        threading.Thread(target=self._refresh_names, daemon=True).start()

    def _refresh_names(self):
        try:
            self.src_state["cz"]["name"] = chzzk_name(chzzk_id(self.cfg.get("chzzk_input", ""))) or ""
        except Exception as e:  # noqa
            log(f"이름 오류(cz): {e!r}")
        try:
            path, name = yt_info(self.cfg.get("youtube_input", ""))
            self.src_state["yt"]["name"] = name or path or ""
        except Exception as e:  # noqa
            log(f"이름 오류(yt): {e!r}")

    def disconnect(self, p):
        """그 플랫폼 채팅만 오버레이에서 빼고 불러오기를 멈춤. 주소는 남겨 둠."""
        if p not in ("cz", "yt"):
            return {"ok": False, "msg": "?"}
        with self.src_lock:
            self.cfg[p + "_enabled"] = False
            save_config(self.cfg)
            if p == "yt":
                self.yt_kind, self.yt_val = "none", None   # 방송 자동 찾기도 멈춤
            self._navigate(p, "")
            self.src_state[p]["msg"] = ""
            self.wd[p].update(retry_at=None, backoff=0)
        self.drop_pending(p)
        log(f"{p}: 연결 해제")
        self._ov_js(f"ov.sys({json.dumps(PLAT_NAME[p] + ': 연결 해제')}, 4000)")
        return {"ok": True, "msg": "연결 해제됨 — 주소는 남아 있어요. [적용]을 누르면 다시 연결돼요."}

    def set_source(self, p, text, record=True):
        with self.src_lock:
            r = self._set_source(p, text)
        if record and r.get("ok"):
            self.record_recent_async()
        if r.get("ok"):
            self.refresh_names_async()
        return r

    def _set_source(self, p, text):
        text = (text or "").strip()
        self.cfg[p + "_enabled"] = True
        self.wd[p].update(retry_at=None, backoff=0)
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
        # 보내기가 끝나기 전에 채팅 줄이 먼저 읽히기도 해서, 보내기 '전에' 적어 둠 (실패하면 지움)
        sent = (p, self._plain([text]), time.time())
        with self.sending:
            self.sent_recent.append(sent)
            try:
                r = self._send_inner(p, text)
            except Exception as e:  # noqa
                log(f"보내기 오류({p}): {e!r}")
                r = "error"
        log(f"보내기 {p}: {r}")
        if r != "ok":
            try:
                self.sent_recent.remove(sent)
            except ValueError:
                pass
        w = self.wd.get(p)
        if w is not None:
            if r in ("noscript", "noinput", "insertfail", "stuck", "error"):
                w["send_fail"] += 1
                if w["send_fail"] >= 2:
                    self._lost(p, "보내기 실패")
            elif r == "ok":
                w["send_fail"] = 0
            if r == "nologin":
                self.live_force.set()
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
        w.evaluate_js("window.__src && window.__src.linkDlg(false)")   # 전에 남은 링크 확인 창이 있으면 닫기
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
        w.evaluate_js("window.__src.markBefore()")
        w.evaluate_js("window.__src.clickSend()")
        r = self._wait_sent(p, text)
        if r == "ok":
            return r
        log(f"보내기 {p}: 버튼 후 상태 {w.evaluate_js('window.__src.diag()')}")
        if r == "confirmed":   # [등록하기]까지 눌렀는데 확인이 안 됨: Enter로 또 보내면 두 번 올라갈 수 있어서 그만둠
            return self._send_giveup(p)
        # 버튼이 안 먹으면 Enter 키
        w.evaluate_js("window.__src.input() && window.__src.input().focus()")
        for t in ("rawKeyDown", "char", "keyUp"):
            prm = {"type": t, "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13}
            if t == "char":
                prm["text"] = "\r"
            self._cdp(p, "Input.dispatchKeyEvent", prm)
        if self._wait_sent(p, text) == "ok":
            return "ok"
        log(f"보내기 {p}: Enter 후 상태 {w.evaluate_js('window.__src.diag()')}")
        return self._send_giveup(p)

    def _wait_sent(self, p, text):
        """보내졌는지 기다림. 치지직 링크 확인 창이 뜨면 [등록하기]를 한 번만 눌러 줌.
        'ok' = 보내짐, 'confirmed' = 눌렀는데 보내졌는지 모름, 'no' = 안 보내짐"""
        w = self.src[p]
        tj = json.dumps(text)
        confirmed = False
        left = 12
        while left > 0:
            left -= 1
            time.sleep(0.2)
            if not confirmed and w.evaluate_js("window.__src.linkDlg(true)"):
                confirmed = True
                left = 20
                log(f"보내기 {p}: 링크 확인 창 [등록하기] 누름")
                continue
            if not (w.evaluate_js("window.__src.getVal()") or "").strip():
                return "ok"
            if w.evaluate_js(f"window.__src.posted({tj})"):   # 보내졌는데 입력창만 안 비워진 경우: 두 번 보내지 않게
                w.evaluate_js("window.__src.clear()")
                return "ok"
        return "confirmed" if confirmed else "no"

    def _send_giveup(self, p):
        w = self.src[p]
        w.evaluate_js("window.__src.linkDlg(false)")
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
                elif hid == ID_VIEW:
                    threading.Thread(target=self.cycle_view, daemon=True).start()
                elif hid == ID_BUG:
                    threading.Thread(target=self.capture_bug_hotkey, daemon=True).start()
                elif hid == ID_LINK:
                    self.enter_links()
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
            self.exit_links()
            self.visible = not self.visible
            user32.ShowWindow(self.hwnd, SW_SHOWNA if self.visible else SW_HIDE)
            self.backdrop.poke()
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
            self.links_rehide = False
            self.mode = "chat"
            self.target = p
            self._apply_style()
            self._ov_js(f"ov.setMode('chat', {json.dumps(p)})")
            force_foreground(self.hwnd)
            self._focus_overlay()
            self._ov_js(f"ov.setMode('chat', {json.dumps(p)})")
            log(f"채팅 입력 시작 {p} (이전 창={self.prev_hwnd}, 활성창={user32.GetForegroundWindow()})")

    def _focus_overlay(self):
        def focus(f):
            f.Activate()
            wv = getattr(f, "webview", None)
            if wv is not None:
                wv.Focus()
        self._ui(focus)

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
            self.backdrop.poke()
            if (mode == "edit") != (prev == "edit"):
                self._set_keyed(mode != "edit")
            self._apply_style()
            self._ov_js(f"ov.setMode({json.dumps(mode)})")
            if mode == "view":
                self.save_rect()

    def _set_keyed(self, on):
        from System.Drawing import Color
        if self.trans_now != "key":       # 알파 · 호환 방식은 위치 조정 중에도 그대로 (클릭 통과만 끔)
            return

        def f_(f):
            if on:
                f.Opacity = 1.0
                f.TransparencyKey = Color.FromArgb(*self.trans_key)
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
        self.refresh_names_async()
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
        return self._await_str_task(win, lambda f: f.webview.ExecuteScriptAsync(code), timeout)

    def _cdp_call(self, win, method, params, timeout=8):
        """DevTools 명령 (쿠키 읽기/쓰기 등) 결과를 기다림."""
        return self._await_str_task(
            win, lambda f: f.webview.CoreWebView2.CallDevToolsProtocolMethodAsync(method, json.dumps(params)), timeout)

    def _await_str_task(self, win, start, timeout):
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
        if win.native is None:
            raise RuntimeError("window not ready")
        self._ui(lambda f: start(f).ContinueWith(Action[Task[String]](cb)), win)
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

    def _settings_hwnd(self):
        h = self.src_hwnd.get("settings")
        if not h or not user32.IsWindow(h):
            h = int(self._ui(lambda f: f.Handle.ToInt64(), self.settings) or 0)
            if h:
                self.src_hwnd["settings"] = h
        return h

    def _settings_active(self):
        h = self._settings_hwnd()
        return bool(h and user32.IsWindowVisible(h) and not user32.IsIconic(h))

    def _guard_close(self, nm):
        if self.quitting:
            return True
        log(f"창 닫기 막음: {nm}")
        return False

    def _settings_closing(self):
        """설정창 X: 끄지 않고 트레이로 숨김."""
        if self.quitting:
            return True
        threading.Thread(target=self.hide_settings, daemon=True).start()
        return False

    def hide_settings(self):
        try:
            self.settings.hide()
        except Exception as e:  # noqa
            log(f"설정창 숨기기 오류: {e!r}")
        log("설정창 → 트레이")
        if not self.cfg.get("tray_tip_shown"):
            self.cfg["tray_tip_shown"] = True
            save_config(self.cfg)
            self.tray.balloon("채팅 오버레이는 계속 실행 중", "트레이 아이콘을 누르면 설정창이 다시 열려요. 끄려면 오른쪽 클릭 → 종료.")

    def show_settings(self):
        try:
            self.settings.show()
            h = self._settings_hwnd()
            if h:
                if user32.IsIconic(h):
                    user32.ShowWindow(h, 9)   # SW_RESTORE
                force_foreground(h)
        except Exception as e:  # noqa
            log(f"설정창 열기 오류: {e!r}")

    # ---------------- 로그인 유지 (네이버 쿠키)
    NAVER_URLS = ["https://nid.naver.com/", "https://chzzk.naver.com/", "https://www.naver.com/",
                  "https://api.chzzk.naver.com/"]
    NID_KEEP = ("NID_AUT", "NID_SES", "NID_JKL")
    NV_BACKUP = "login_nv.bin"

    def _cookie_loop(self):
        for _ in range(120):     # 도우미 창(치지직)이 열릴 때까지
            if self.src_hwnd.get("hpcz") or self.quitting:
                break
            time.sleep(0.5)
        try:
            self._cookie_tick(startup=True)
        except Exception as e:  # noqa
            log(f"로그인 쿠키 확인 오류: {e!r}")
        finally:
            self.cookie_ready.set()
        while not self.quitting:
            time.sleep(60)
            try:
                self._cookie_tick()
            except Exception as e:  # noqa
                log(f"로그인 쿠키 확인 오류: {e!r}")

    def _set_cookie(self, win, c, expires):
        prm = {"name": c["name"], "value": c["value"], "domain": c["domain"], "path": c.get("path") or "/",
               "secure": bool(c.get("secure")), "httpOnly": bool(c.get("httpOnly")), "expires": expires}
        if c.get("sameSite"):
            prm["sameSite"] = c["sameSite"]
        return self._cdp_call(win, "Network.setCookie", prm)

    def _cookie_tick(self, startup=False):
        """네이버 로그인 쿠키를 '브라우저 끄면 사라짐'에서 30일짜리로 바꿔 두고, 암호화해서 백업.
        '로그인 상태 유지'를 안 켰거나 강제 종료돼도 다음에 켤 때 다시 로그인 안 해도 되게."""
        win = self.hp["cz"]
        with self.cookie_lock:
            r = self._cdp_call(win, "Network.getCookies", {"urls": self.NAVER_URLS}) or {}
            nid = [c for c in r.get("cookies", []) if c.get("name") in self.NID_KEEP
                   and str(c.get("domain", "")).lstrip(".").endswith("naver.com")]
            if any(c["name"] == "NID_AUT" for c in nid):
                exp = time.time() + 30 * 86400
                conv = [c["name"] for c in nid if c.get("session")]
                for c in nid:
                    if c.get("session"):
                        self._set_cookie(win, c, exp)
                if conv:
                    log(f"네이버 로그인 쿠키 유지로 바꿈: {conv}")
                slim = sorted(({k: c.get(k) for k in ("name", "value", "domain", "path", "secure", "httpOnly", "sameSite")}
                               for c in nid), key=lambda c: (c["name"], c["domain"]))
                # 백업은 '로그인 확인됨' 상태일 때만 갱신 (강제 종료 뒤 남은 낡은 쿠키로 좋은 백업을 덮어쓰지 않게)
                if slim != self._nv_saved and self.acct.get("cz") is True:
                    save_secret(self.NV_BACKUP, slim)
                    self._nv_saved = slim
                return "ok"
            if startup and self.cfg.get("cz_was_logged"):
                bk = load_secret(self.NV_BACKUP)
                if isinstance(bk, list) and any(isinstance(c, dict) and c.get("name") == "NID_AUT" for c in bk):
                    exp = time.time() + 30 * 86400
                    for c in bk:
                        if isinstance(c, dict) and c.get("name") in self.NID_KEEP:
                            self._set_cookie(win, c, exp)
                    log("네이버 로그인 쿠키 복원함 (백업에서)")
                    if self.src_url["cz"]:
                        self._navigate("cz", self.src_url["cz"])
                    return "restored"
            return "none"

    def _nv_restore(self):
        try:
            self.cookie_ready.wait(70)
            with self.cookie_lock:
                bk = load_secret(self.NV_BACKUP)
                if not (isinstance(bk, list) and any(isinstance(c, dict) and c.get("name") == "NID_AUT" for c in bk)):
                    log("네이버 로그인 백업 없음")
                    ok = False
                else:
                    win = self.hp["cz"]
                    exp = time.time() + 30 * 86400
                    for c in bk:
                        if isinstance(c, dict) and c.get("name") in self.NID_KEEP:
                            self._set_cookie(win, c, exp)
                    log("네이버 로그인 쿠키 복원함 (로그인 풀림 감지 → 백업에서)")
                    ok = True
            if ok:
                if self.src_url["cz"]:
                    self._navigate("cz", self.src_url["cz"])
                time.sleep(3)
                self.live_force.set()     # 다시 확인. 그래도 풀려 있으면 그때 알림
            else:
                self.set_acct("cz", False)
        except Exception as e:  # noqa
            log(f"로그인 복원 오류: {e!r}")

    def logout(self, p):
        if p not in ("cz", "yt"):
            return {"ok": False, "msg": "?"}
        doms = ("naver.com",) if p == "cz" else ("google.com", "youtube.com", "google.co.kr")
        self.cfg[p + "_was_logged"] = False     # 직접 로그아웃한 건 '풀림' 알림 안 띄움
        save_config(self.cfg)
        n = 0
        try:
            with self.cookie_lock:
                win = self.hp[p]
                r = self._cdp_call(win, "Network.getAllCookies", {}) or {}
                for c in r.get("cookies", []):
                    d = str(c.get("domain", "")).lstrip(".")
                    if any(d == x or d.endswith("." + x) for x in doms):
                        self._cdp_call(win, "Network.deleteCookies",
                                       {"name": c["name"], "domain": c["domain"], "path": c.get("path") or "/"})
                        n += 1
                if p == "cz":
                    drop_secret(self.NV_BACKUP)
                    self._nv_saved = None
        except Exception as e:  # noqa
            log(f"로그아웃 오류({p}): {e!r}")
            return {"ok": False, "msg": f"로그아웃 중 오류: {e}"}
        self.acct[p] = False
        log(f"{p}: 로그아웃 (쿠키 {n}개 삭제)")
        if self.src_url[p]:
            self._navigate(p, self.src_url[p])
        self.live_force.set()
        return {"ok": True, "msg": "로그아웃했어요"}

    # ---------------- 새 버전 확인
    def _update_loop(self):
        time.sleep(6)
        while not self.quitting:
            if self.update.get("state") not in ("downloading", "applying"):
                self.update = {"state": "checking"}
            try:
                tag, url = check_latest()
                assets = dict(getattr(check_latest, "assets", {}) or {})
                cur = current_version()
                if self.update.get("state") in ("downloading", "applying"):
                    pass
                elif tag and ver_tuple(tag) > ver_tuple(cur):
                    can = bool(assets.get("exe") and assets.get("sha") and getattr(sys, "frozen", False))
                    self.update = {"state": "new", "ver": tag.lstrip("vV"), "url": url, "assets": assets, "can": can,
                                   "why": "" if can else ("소스로 실행 중이라 자동 업데이트를 못 해요" if not getattr(sys, "frozen", False)
                                                          else "이 릴리즈엔 자동 업데이트 파일이 없어요")}
                    log(f"새 버전 있음: {tag} (지금 {cur}, 자동 업데이트 {'가능' if can else '불가'})")
                    if self.cfg.get("upd_noticed") != tag:
                        self.cfg["upd_noticed"] = tag
                        save_config(self.cfg)
                        self.tray.balloon("새 버전이 나왔어요", f"v{tag.lstrip('vV')} — " +
                                          ("트레이 메뉴나 설정창 아래 [지금 업데이트]를 누르세요." if can else "설정창 아래에서 다운로드 페이지를 열 수 있어요."),
                                          kind="update")
                else:
                    self.update = {"state": "latest", "ver": tag.lstrip("vV"), "at": time.strftime("%H:%M")}
                    log(f"새 버전 확인: 최신 ({tag}, 지금 {cur})")
            except Exception as e:  # noqa
                if self.update.get("state") not in ("downloading", "applying"):
                    self.update = {"state": "error"}
                log(f"새 버전 확인 오류: {e!r}")
            self.update_force.wait(24 * 3600)
            self.update_force.clear()

    def start_update(self):
        """[지금 업데이트]: 새 exe + .sha256을 임시 폴더에 받고 SHA-256을 확인한 뒤, 새 exe를 도우미로 실행.
        도우미가 이 프로그램을 정상 종료(--quit과 같음) → 백업 → 바꾸기 → 실행 → 정상인지 확인(아니면 되돌림)."""
        u = self.update or {}
        if u.get("state") == "downloading" or u.get("state") == "applying":
            return {"ok": True, "msg": "이미 진행 중이에요"}
        if u.get("state") != "new" or not u.get("can"):
            return {"ok": False, "msg": u.get("why") or "받을 새 버전이 없어요"}
        threading.Thread(target=self._do_update, args=(dict(u),), daemon=True).start()
        return {"ok": True, "msg": "내려받는 중…"}

    def _do_update(self, u):
        ver, a = u["ver"], u["assets"]
        back = dict(u)
        try:
            self.update = dict(back, state="downloading", pct=0)
            tmp = os.path.join(os.environ.get("TEMP") or data_dir(), "ChzzkChatOverlay3-update", "v" + re.sub(r"[^0-9.]", "", ver))
            os.makedirs(tmp, exist_ok=True)
            exe = os.path.join(tmp, EXE_NAME)
            ulog(f"v{ver} 내려받기 시작")
            text = download(a["sha"], limit=4096).decode("utf-8", "replace")
            m = re.search(r"\b([0-9a-fA-F]{64})\b", text)
            if not m:
                raise ValueError("SHA-256 파일을 읽지 못했어요")
            want = m.group(1).lower()

            def prog(got, total):
                self.update = dict(back, state="downloading", pct=int(got * 100 / total) if total else 0)
            download(a["exe"], exe, prog)
            self.update = dict(back, state="downloading", pct=100, msg="확인 중")
            got = sha256_file(exe)
            if got != want:
                ulog(f"SHA-256 다름 → 거절 (받은 {got[:16]}…, 기대 {want[:16]}…)")
                try:
                    os.remove(exe)
                except OSError:
                    pass
                self.update = dict(back, state="new", err="받은 파일의 SHA-256이 릴리즈와 달라서 업데이트를 멈췄어요")
                return
            ulog(f"SHA-256 일치 ({got[:16]}…)")
            target = os.path.abspath(sys.executable)
            token = uuid_hex()
            self.update = dict(back, state="applying")
            self.notice(f"⟳ v{ver}로 업데이트해요 — 잠깐 꺼졌다가 다시 켜져요", warn=False, ms=8000)
            time.sleep(1.5)
            env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
            subprocess.Popen([exe, "--apply-update", target, str(os.getpid()), token, ver], env=env, close_fds=True,
                             cwd=tmp, creationflags=0x00000008 | 0x00000200)
            ulog(f"도우미 실행: {exe}")
        except Exception as e:  # noqa
            ulog(f"업데이트 실패: {e!r}")
            self.update = dict(back, state="new", err=f"업데이트 실패: {str(e)[:120]}")

    def _health_loop(self):
        """업데이트 직후: 화면이 뜨고 내장 브라우저가 15초 이상 정상이면 도우미에게 '정상' 신호."""
        token = os.environ.get("CCO3_UPDATE_TOKEN")
        if os.environ.get("CCO3_TEST_NOHEALTH"):     # 테스트용: 되돌리기 확인
            log("[테스트] 정상 신호 안 보냄")
            return
        end = time.monotonic() + 50
        ok_since = None
        while time.monotonic() < end and not self.quitting:
            time.sleep(1)
            alive = False
            if self.ov_ready:
                try:
                    self._exec_js(self.hp["cz"], "1", timeout=4)
                    alive = True
                except Exception:  # noqa
                    alive = False
            ok_since = (ok_since or time.monotonic()) if alive else None
            if ok_since and time.monotonic() - ok_since >= 15:
                try:
                    with open(os.path.join(data_dir(), "update_health.json"), "w", encoding="utf-8") as f:
                        json.dump({"token": token, "ver": APP_VERSION, "pid": os.getpid(), "at": time.time()}, f)
                    log(f"업데이트 후 정상 실행 확인 (v{APP_VERSION})")
                    self.notice(f"✓ v{APP_VERSION}로 업데이트했어요", warn=False, ms=8000)
                except OSError as e:
                    log(f"정상 신호 쓰기 실패 {e!r}")
                return

    def _live_loop(self):
        """2분마다(설정창이 열려 있을 때) + [새로고침]을 누르면 목록을 새로 불러옴."""
        time.sleep(4)
        self.cookie_ready.wait(30)      # 로그인 쿠키 복원이 끝난 뒤에 확인
        while not self.quitting:
            try:
                force = self.live_force.wait(1.0)
                every = 120 if self._settings_active() else 600   # 설정창을 안 볼 땐 10분마다 (로그인 확인 겸)
                if force or time.monotonic() - self.live_t > every:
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
                if isinstance(r.get("login"), bool) and not r.get("err"):
                    self.set_acct(p, r["login"])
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
            if p == "cz":
                threading.Thread(target=lambda: (time.sleep(1), self._cookie_tick()), daemon=True).start()
            targets = ("cz",) if p == "cz" else ("yt",)
            for t in targets:
                if self.src_url[t]:
                    self._navigate(t, self.src_url[t])
        win.events.loaded += loaded
        win.events.closed += closed

    def quit(self, save_cookies=True):
        if self.quitting:
            return
        self.quitting = True
        log("종료")
        try:
            save_config(self.cfg)
            try:
                if save_cookies:
                    self._cookie_tick()
            except Exception as e:  # noqa
                log(f"종료 때 쿠키 저장 오류: {e!r}")
        finally:
            try:
                self.obs.stop()
            except Exception:  # noqa
                pass
            self.tray.remove()
            for w in list(webview.windows):
                try:
                    w.destroy()
                except Exception:  # noqa
                    pass


SETTINGS_HTML = r"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>
:root{--bg:#111318;--hd:#0E1014;--card:#1A1D24;--bd:#2A2E37;--bd2:#343944;--tx:#E8EAED;--sub:#C4C8CE;--mut:#9AA0A6;--cz:#00C896;--yt:#FF4E45;--ok:#7FE3C0;--warn:#FFB4A8;--amber:#FFC266}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--tx);font:13px 'Noto Sans KR','Malgun Gothic','맑은 고딕',system-ui,sans-serif;overflow:hidden}
body{display:flex;flex-direction:column}
button{font:inherit;cursor:pointer;color:var(--tx)}
button:disabled{cursor:default}
input,select{font:inherit;color:var(--tx)}
::-webkit-scrollbar{width:10px}::-webkit-scrollbar-thumb{background:#2c313b;border-radius:6px;border:2px solid var(--bg)}::-webkit-scrollbar-track{background:transparent}
header{display:flex;align-items:center;justify-content:space-between;padding:12px 18px;background:var(--hd);border-bottom:1px solid var(--bd);flex:none}
.brand{display:flex;align-items:center;gap:10px}
.logo{width:26px;height:26px;border-radius:7px;background:var(--cz);display:flex;align-items:center;justify-content:center}
h1{margin:0;font-size:15px;font-weight:700}
.pill{font-size:11px;color:var(--mut);border:1px solid var(--bd);border-radius:999px;padding:2px 8px}
.btn{background:#23272F;border:1px solid var(--bd2);border-radius:8px;padding:0 14px;height:36px;font-size:13px;white-space:nowrap}
.btn:hover:not(:disabled){background:#2B303A}
.btn.sm{height:30px;padding:0 10px;font-size:12px;border-radius:6px}
.btn.pri{background:var(--cz);color:#0B0D10;border:0;font-weight:700}
.btn.pri:hover{background:#1ED8A8}
.btn.ytp{background:var(--yt);color:#0B0D10;border:0;font-weight:700}
.btn.ghost{background:transparent;color:var(--ok);border-color:#2E5C4E}
.btn.ghost:hover{background:#15261f}
.btn.off{background:transparent;color:var(--warn);border-color:#5C2E2A}
.btn.off:hover:not(:disabled){background:#2a1716}
.btn.off:disabled{color:#5F6670;border-color:var(--bd)}
.btn.plain{background:transparent;border:0;color:var(--mut);padding:0 6px}
.btn.plain:hover{color:var(--tx)}
#tgl{height:34px;padding:0 14px;font-size:12px}
.cards{display:grid;grid-template-columns:1fr 1fr;gap:10px;padding:12px 18px;flex:none}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:6px;min-width:0}
.ch{display:flex;align-items:center;gap:8px;min-width:0}
.bdg{font-size:11px;font-weight:700;border-radius:4px;padding:1px 6px;color:#0B0D10;white-space:nowrap;flex:none}
.bdg.cz{background:var(--cz)}.bdg.yt{background:var(--yt)}
.cn{font-size:12px;color:var(--sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cs{display:flex;gap:12px;font-size:12px;flex-wrap:wrap}
.c-ok{color:var(--ok)}.c-mut{color:var(--mut)}.c-warn{color:var(--warn)}.c-amb{color:var(--amber)}
nav{display:flex;gap:2px;padding:0 18px;border-bottom:1px solid var(--bd);flex:none}
nav button{background:transparent;border:0;border-bottom:2px solid transparent;color:var(--mut);font-weight:500;font-size:13px;padding:10px 11px;min-height:42px}
nav button:hover{color:var(--tx)}
nav button.on{border-bottom-color:var(--cz);color:var(--tx);font-weight:700}
main{flex:1;overflow:auto;padding:16px 18px}
.pane{display:none;flex-direction:column;gap:14px}.pane.on{display:flex}
.fld{display:flex;flex-direction:column;gap:6px}
.lbl{font-size:12px;color:var(--sub);font-weight:500}
.row{display:flex;gap:8px;align-items:center}
.inp{flex:1;min-width:0;background:var(--hd);border:1px solid var(--bd);border-radius:8px;padding:0 12px;height:38px;font-size:13px;outline:none}
.inp:focus{border-color:#3f8f76}
.inp.num{flex:none;width:72px;text-align:center;padding:0 6px;height:32px}
.msg{font-size:12px;min-height:0}.msg.ok{color:var(--ok)}.msg.err{color:var(--warn)}.msg.hint{color:var(--mut)}
p.note{margin:0;font-size:12px;color:var(--mut);line-height:1.55}
.box{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:12px;display:flex;flex-direction:column;gap:10px}
.box.dash{border-style:dashed;border-color:var(--bd2);flex-direction:row;align-items:center;justify-content:space-between}
.sec{display:flex;align-items:center;justify-content:space-between;gap:8px}
h2{margin:0;font-size:13px;font-weight:700}
.list{display:flex;flex-direction:column;gap:6px}
.it{display:flex;align-items:center;gap:10px;background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:7px 10px;min-height:44px;text-align:left;width:100%}
button.it:hover{border-color:#3a404c;background:#1e222a}
.it.cur{border-color:#2E5C4E;background:#16241f}
.it .mid{flex:1;min-width:0;display:flex;flex-direction:column}
.it .nm{font-size:13px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.it .ti{font-size:11px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.it .vw{font-size:11px;color:var(--mut);white-space:nowrap;flex:none}
.it .acts{display:flex;gap:4px;flex:none}
.it input.inp{height:30px}
.empty{font-size:12px;color:var(--mut);padding:10px 12px;background:var(--card);border:1px dashed var(--bd);border-radius:8px}
kbd{font-family:inherit;font-size:12px;color:var(--tx);background:var(--hd);border:1px solid var(--bd2);border-radius:6px;padding:4px 10px;white-space:nowrap}
kbd.sm{font-size:11px;color:var(--sub);padding:2px 6px;border-radius:5px;min-width:74px;text-align:center}
kbd.cap{border-color:#b08900;background:#2b2410;color:#ffd970}
kbd.bad{border-color:#8a3a33;color:var(--warn)}
.krow{display:flex;align-items:center;gap:10px;background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:8px 12px;min-height:46px}
.krow .kl{flex:1}
select.inp{flex:none;width:auto;height:32px;padding:0 8px}
.rng{display:flex;flex-direction:column;gap:6px}
.rng label{display:flex;justify-content:space-between;font-size:12px;color:var(--sub)}
input[type=range]{accent-color:var(--cz);width:100%;margin:0}
.sw{position:relative;width:46px;height:26px;border-radius:999px;border:0;padding:0;flex:none;background:var(--bd2);transition:background .15s}
.sw::after{content:'';position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:50%;background:#fff;transition:left .15s}
.sw.on{background:var(--cz)}.sw.on::after{left:23px}
.swrow{display:flex;align-items:center;justify-content:space-between;gap:12px}
.swrow .t{display:flex;flex-direction:column;gap:2px}.swrow .t b{font-size:13px;font-weight:500}.swrow .t span{font-size:11px;color:var(--mut)}
.chk{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--sub);cursor:pointer}
.chk input{width:16px;height:16px;accent-color:var(--cz);margin:0}
.grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.grid4 label{display:flex;flex-direction:column;gap:4px;font-size:11px;color:var(--mut)}
.grid4 .inp{width:100%;height:32px;text-align:center;padding:0 6px}
.box.acc{flex-direction:row;align-items:center;gap:12px}
.acc .mid{flex:1;display:flex;flex-direction:column;gap:2px}
.acc .mid b{font-size:13px;font-weight:500}.acc .mid span{font-size:12px}
.box.warnb{border-color:#5C2E2A}
.seg{display:grid;grid-template-columns:repeat(5,1fr);gap:6px}
.seg button{background:#23272F;border:1px solid var(--bd2);border-radius:8px;height:56px;font-size:12px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;padding:0 4px}
.seg button:hover{background:#2B303A}
.seg button.on{border-color:var(--cz);background:#16241f;color:var(--tx);font-weight:700}
.seg i{display:flex;gap:2px;width:30px;height:18px}
.seg i b{flex:1;border-radius:2px}
.seg i.col{flex-direction:column}
.seg.st4{grid-template-columns:repeat(4,1fr)}
.seg.nc2{grid-template-columns:repeat(2,1fr)}.seg.nc2 button{height:46px;flex-direction:row;gap:8px}
.seg.nc3{grid-template-columns:repeat(3,1fr)}.seg.nc3 button{height:40px}
.seg i.nc{width:auto;height:auto;gap:4px;align-items:center;font-style:normal;font-size:11px;font-weight:700}
.seg i.nc em{display:inline-block;width:14px;height:14px;line-height:14px;border-radius:4px;font-size:9px;text-align:center;font-style:normal}
.seg i.pv{flex-direction:column;align-items:flex-start;gap:3px;width:44px;height:20px}
.seg i.pv u{display:block;height:8px;border-radius:2px}
.seg i.pv u.l1{width:40px;height:3px;margin-top:3px;background:#cfd3da}.seg i.pv u.l2{width:28px;height:3px;margin-top:3px;background:#cfd3da}
.seg i.pv u.ba{width:40px;background:#0c0e12;border:1px solid #3a404a}.seg i.pv u.ba.s{width:26px}
.seg i.pv u.bb{width:38px;background:#f2f3f5;border-radius:1px 5px 5px 5px}.seg i.pv u.bb.s{width:24px}
.seg i.pv u.bc{width:40px;background:#0c0e12;border:1px solid var(--cz);border-radius:9px}.seg i.pv u.bc.s{width:26px}.seg i.pv u.bc.yt{border-color:var(--yt)}
.seg i b.cz{background:var(--cz)}.seg i b.yt{background:var(--yt)}.seg i b.mx{background:linear-gradient(180deg,var(--cz) 0 33%,var(--yt) 33% 50%,var(--cz) 50% 66%,var(--yt) 66%)}
#bugmsg{word-break:break-all}
.msg a{color:var(--ok);cursor:pointer;text-decoration:underline;margin-left:6px}
.obsurl{font-family:Consolas,'Malgun Gothic',monospace;font-size:12px;height:32px;color:var(--ok)}
ol.steps{margin:0;padding-left:20px;font-size:12px;color:var(--sub);line-height:1.75}
ol.steps b{color:var(--tx);font-weight:600}
code{font-family:Consolas,monospace;font-size:11px;color:var(--tx);background:var(--hd);border:1px solid var(--bd2);border-radius:4px;padding:1px 5px}
table.qp{border-collapse:collapse;font-size:12px;color:var(--sub)}table.qp td{padding:3px 10px 3px 0;vertical-align:top}
.box.bug{flex-direction:row;align-items:center;gap:12px}
.bug .mid{flex:1;display:flex;flex-direction:column;gap:2px}.bug .mid b{font-size:13px;font-weight:500}.bug .mid span{font-size:11px;color:var(--mut)}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{display:inline-flex;align-items:center;gap:4px;background:#23272F;border:1px solid var(--bd2);border-radius:999px;padding:2px 4px 2px 10px;font-size:12px;max-width:100%}
.chip span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.chip button{background:transparent;border:0;color:var(--mut);width:20px;height:20px;border-radius:50%;padding:0;line-height:20px}
.chip button:hover{background:#3a2020;color:var(--warn)}
.chips .none{font-size:12px;color:var(--mut)}
.it .tx{font-size:11px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.it.blk{opacity:.6}
.donpv{display:flex;align-items:center;gap:8px;padding:6px 10px;border-left:4px solid #1DE9B6;border-radius:3px 8px 8px 3px;background:#16302b;font-weight:700;font-size:13px}
.donpv em{font-style:normal;background:#1DE9B6;color:#111;border-radius:5px;padding:0 6px;font-size:12px}
footer{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 18px;border-top:1px solid var(--bd);background:var(--hd);font-size:11px;color:var(--mut);flex:none}
footer a{color:var(--ok);cursor:pointer;text-decoration:underline}
footer .new{color:var(--amber);font-weight:700}
</style></head><body>
<header>
 <div class="brand">
  <div class="logo"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#0B0D10" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg></div>
  <h1>채팅 오버레이</h1><span class="pill" id="ver">v-</span>
 </div>
 <button class="btn pri" id="tgl" onclick="api().toggle(); setTimeout(poll,150)">오버레이 보이기 · Alt+Q</button>
</header>
<div class="cards">
 <div class="card"><div class="ch"><span class="bdg cz">치지직</span><span class="cn" id="ncz">-</span></div><div class="cs"><span id="scz" class="c-mut">-</span><span id="lcz" class="c-mut"></span></div></div>
 <div class="card"><div class="ch"><span class="bdg yt">유튜브</span><span class="cn" id="nyt">-</span></div><div class="cs"><span id="syt" class="c-mut">-</span><span id="lyt" class="c-mut"></span></div></div>
</div>
<nav role="tablist">
 <button role="tab" data-t="connect" class="on">방송 연결</button>
 <button role="tab" data-t="quick">빠른 전환</button>
 <button role="tab" data-t="keys">단축키</button>
 <button role="tab" data-t="view">보기</button>
 <button role="tab" data-t="filter">필터</button>
 <button role="tab" data-t="acct">계정</button>
 <button role="tab" data-t="obs">방송 송출</button>
</nav>
<main>
<!-- 방송 연결 -->
<section class="pane on" id="p-connect">
 <div class="fld">
  <label class="lbl" for="cz">치지직 방송 주소 또는 채널 ID</label>
  <div class="row"><input class="inp" id="cz" type="text" placeholder="https://chzzk.naver.com/live/…" spellcheck="false"><button class="btn" onclick="setSrc('cz')">적용</button><button class="btn off" id="offcz" onclick="disc('cz')">연결 해제</button></div>
  <div class="msg" id="czmsg"></div>
 </div>
 <div class="fld">
  <label class="lbl" for="yt">유튜브 라이브 주소, 영상 ID 또는 @채널핸들</label>
  <div class="row"><input class="inp" id="yt" type="text" placeholder="@채널핸들 또는 https://youtube.com/watch?v=…" spellcheck="false"><button class="btn" onclick="setSrc('yt')">적용</button><button class="btn off" id="offyt" onclick="disc('yt')">연결 해제</button></div>
  <div class="msg" id="ytmsg"></div>
  <p class="note">@핸들을 넣으면 지금 방송 중인 영상을 1분마다 자동으로 찾아요. [연결 해제]를 누르면 그 플랫폼 채팅만 오버레이에서 빠지고, 주소는 남아 있어서 [적용]으로 다시 켤 수 있어요.</p>
 </div>
 <div class="row"><button class="btn sm" id="sbcz" onclick="showSrc('cz')">치지직 원본 보기</button><button class="btn sm" id="sbyt" onclick="showSrc('yt')">유튜브 원본 보기</button><button class="btn sm" onclick="api().reload()">채팅 새로고침</button></div>
 <div class="box dash"><span style="font-size:12px;color:var(--sub)">자주 보는 방송은 [빠른 전환] 탭에서 프리셋으로 저장하세요.</span><button class="btn sm ghost" onclick="tab('quick')">빠른 전환 열기</button></div>
 <div class="box bug"><span class="mid"><b>채팅이 이상하게 나왔나요?</b><span>중복·순서 뒤바뀜·빠진 줄이 보이면 바로 누르세요. 최근 2분 채팅 기록을 저장해요 (로그인 정보는 빼고). 게임 중엔 <span id="bughk">Ctrl+Alt+B</span></span></span><button class="btn sm" id="bugbtn" onclick="bugReport()">🐞 방금 이상했어</button></div>
 <div class="msg" id="bugmsg"></div>
</section>
<!-- 빠른 전환 -->
<section class="pane" id="p-quick">
 <div class="sec"><h2>지금 방송 중</h2><button class="btn plain sm" id="lvbtn" onclick="refreshLive()">↻ 새로고침 · <span id="lvtime">2분마다 자동</span></button></div>
 <div class="list" id="lv"></div>
 <div class="msg hint" id="lvmsg">누르면 바로 그 채팅으로 연결돼요 (다른 쪽 채팅은 그대로).</div>
 <div class="sec" style="margin-top:4px"><h2>프리셋</h2></div>
 <div class="row"><input class="inp" id="pname" maxlength="40" placeholder="이름 (비우면 채널 이름으로)" style="height:32px"><button class="btn sm" onclick="savePreset()">＋ 지금 설정 저장</button></div>
 <div class="list" id="plist"></div>
 <div class="msg" id="pmsg"></div>
 <div class="sec" style="margin-top:4px"><h2>최근 본 방송</h2></div>
 <div class="list" id="rlist"></div>
</section>
<!-- 단축키 -->
<section class="pane" id="p-keys">
 <div class="list">
  <div class="krow"><span class="kl">오버레이 보이기 / 숨기기</span><kbd id="k_toggle_hotkey"></kbd><button class="btn sm" onclick="cap('toggle_hotkey')">변경</button></div>
  <div class="krow"><span class="kl">치지직 채팅 입력</span><kbd id="k_chat_cz_hotkey"></kbd><button class="btn sm" onclick="cap('chat_cz_hotkey')">변경</button></div>
  <div class="krow"><span class="kl">유튜브 채팅 입력</span><kbd id="k_chat_yt_hotkey"></kbd><button class="btn sm" onclick="cap('chat_yt_hotkey')">변경</button></div>
  <div class="krow"><span class="kl">보기 모드 바꾸기 <span style="font-size:11px;color:var(--mut)">(혼합 → 위아래 → 좌우 → 치지직만 → 유튜브만)</span></span><kbd id="k_view_hotkey"></kbd><button class="btn sm" onclick="cap('view_hotkey')">변경</button></div>
  <div class="krow"><span class="kl">링크 보관함 열기 / 닫기</span><kbd id="k_link_hotkey"></kbd><button class="btn sm" onclick="cap('link_hotkey')">변경</button></div>
  <div class="krow"><span class="kl">방금 이상했어 (기록 저장)</span><kbd id="k_bug_hotkey"></kbd><button class="btn sm" onclick="cap('bug_hotkey')">변경</button></div>
  <div class="krow"><span class="kl">프리셋 1~9 전환</span><select class="inp" id="preset_hk_mod"></select><span style="font-size:12px;color:var(--sub)">+ 1~9</span><button class="sw" id="preset_hotkeys" aria-label="프리셋 단축키 켜기/끄기"></button></div>
 </div>
 <div class="row"><button class="btn sm" onclick="resetKeys()">기본값으로</button><span class="msg" id="kmsg"></span></div>
 <p class="note">입력 단축키를 누르면 오버레이에 입력창이 나타나요. Enter로 보내고, Esc를 누르면 게임으로 돌아가요. 다른 프로그램과 겹치는 키는 빨간색으로 표시돼요.</p>
</section>
<!-- 보기 -->
<section class="pane" id="p-view">
 <div class="fld"><span class="lbl">보기 모드 <span style="color:var(--mut);font-weight:400" id="vhk"></span></span>
  <div class="seg" id="vseg">
   <button data-v="mix"><i class="col"><b class="mx"></b></i>혼합</button>
   <button data-v="tb"><i class="col"><b class="cz"></b><b class="yt"></b></i>위아래 분할</button>
   <button data-v="lr"><i><b class="cz"></b><b class="yt"></b></i>좌우 분할</button>
   <button data-v="cz"><i><b class="cz"></b></i>치지직만</button>
   <button data-v="yt"><i><b class="yt"></b></i>유튜브만</button>
  </div>
 </div>
 <div class="box"><div class="swrow"><span class="t"><b>혼합 보기에서 공평하게 나누기</b><span>한쪽 채팅이 몰려도, 최근 2분 안에 채팅이 있는 다른 쪽 줄을 최소 30%는 남겨요.</span></span><button class="sw" id="fair_share" aria-label="공평하게 나누기 켜기/끄기"></button></div></div>
 <div class="fld"><span class="lbl">채팅 모양</span>
  <div class="seg st4" id="stseg">
   <button data-st="basic"><i class="pv"><u class="l1"></u><u class="l2"></u></i>기본</button>
   <button data-st="a"><i class="pv"><u class="ba"></u><u class="ba s"></u></i>A 반투명 상자</button>
   <button data-st="b"><i class="pv"><u class="bb"></u><u class="bb s"></u></i>B 꼬리 말풍선</button>
   <button data-st="c"><i class="pv"><u class="bc"></u><u class="bc s yt"></u></i>C 캡슐 테두리</button>
  </div>
 </div>
 <div class="fld"><span class="lbl">닉네임 색</span>
  <div class="seg nc2" id="ncseg">
   <button data-nc="user"><i class="nc"><em style="background:#3BE0A0;color:#0b1f17">치</em><span style="color:#FFB86B">하늘</span><span style="color:#7CC7FF">별빛</span><span style="color:#C9A7FF">도토리</span></i>유저별 색</button>
   <button data-nc="platform"><i class="nc"><span style="color:#3BE0A0">하늘</span><span style="color:#3BE0A0">별빛</span><span style="color:#FF7A72">도토리</span></i>플랫폼 색</button>
  </div>
 </div>
 <div class="rng"><label for="opacity"><span>불투명도 <span style="color:var(--mut)">(글자 · 상자 전체)</span></span><span id="v_opacity"></span></label><input type="range" min="20" max="100" id="opacity"></div>
 <div class="rng" id="bgrow"><label for="bg_opacity"><span>상자 배경 불투명도 <span style="color:var(--mut)" id="bghint">(A·B·C 모양에서)</span></span><span id="v_bg_opacity"></span></label><input type="range" min="0" max="100" step="5" id="bg_opacity"></div>
 <div class="rng"><label for="font_scale"><span>글자 크기</span><span id="v_font_scale"></span></label><input type="range" min="60" max="200" step="5" id="font_scale"></div>
 <div class="rng"><label for="max_lines"><span>보여줄 채팅 줄 수</span><span id="v_max_lines"></span></label><input type="range" min="1" max="50" id="max_lines"></div>
 <label class="chk"><input type="checkbox" id="show_badge"> 닉네임 앞에 플랫폼 배지(치 / 유) 표시</label>
 <div class="box">
  <div class="swrow"><span class="t"><b>채팅 없으면 자동 숨김</b><span>새 채팅이 오면 다시 나타나요. 입력·위치 조정 중엔 숨기지 않아요.</span></span><button class="sw" id="auto_hide" aria-label="자동 숨김 켜기/끄기"></button></div>
  <div class="row" id="ahrow" style="font-size:12px;color:var(--sub)"><label for="auto_hide_sec">숨기기까지</label><input class="inp num" type="number" id="auto_hide_sec" min="5" max="600"><span>초 (5~600)</span></div>
 </div>
 <div class="box">
  <div class="swrow"><span class="t"><b>오래된 줄 서서히 사라지기</b><span>정한 시간이 지난 줄은 1초 동안 흐려지며 사라져요. 입력창을 열거나 위치를 조정할 땐 모두 다시 보여요.</span></span><button class="sw" id="fade_old" aria-label="오래된 줄 사라지기 켜기/끄기"></button></div>
  <div class="row" id="fdrow" style="font-size:12px;color:var(--sub)"><label for="fade_sec">사라지기까지</label><input class="inp num" type="number" id="fade_sec" min="5" max="120"><span>초 (5~120)</span></div>
 </div>
 <div class="box">
  <div class="swrow"><span class="t"><b>링크 보관 개수</b><span>채팅에 올라온 링크를 모아 둬요. 다 차면 가장 오래된 링크부터 지워져요.</span></span>
   <span class="row"><button class="btn sm" onclick="stepLink(-1)" aria-label="하나 줄이기">−</button><input class="inp num" type="number" id="link_max" min="1" max="30" aria-label="링크 보관 개수"><button class="btn sm" onclick="stepLink(1)" aria-label="하나 늘리기">+</button></span></div>
  <div class="row"><button class="btn sm" onclick="clearLinks()">모은 링크 모두 지우기</button><span class="msg" id="lkmsg"></span></div>
  <p class="note">평소에는 숨어 있어요. 채팅 입력 중에 맨 위에 나오는 🔗를 누르거나 <b id="lkhk"></b>로 열어요.</p>
 </div>
 <div class="box">
  <div class="sec"><h2>위치 · 크기</h2><button class="btn sm" id="editbtn" onclick="toggleEdit()">위치·크기 조정 시작</button></div>
  <p class="note" id="edithint">조정 중엔 초록 막대를 끌어 옮기고 오른쪽 아래 모서리로 크기를 바꾼 뒤 [조정 끝]을 누르세요.</p>
  <div class="grid4"><label>X<input class="inp" type="number" id="rx"></label><label>Y<input class="inp" type="number" id="ry"></label><label>너비<input class="inp" type="number" id="rw"></label><label>높이<input class="inp" type="number" id="rh"></label></div>
  <div class="row"><button class="btn sm" onclick="applyRect()">숫자로 적용</button><button class="btn sm" onclick="loadRect()">현재 값</button></div>
  <div class="fld" style="margin-top:10px"><span class="lbl">투명 방식 <span id="trst" style="color:var(--mut);font-weight:400"></span></span>
   <div class="seg" id="trseg" style="grid-template-columns:repeat(4,1fr)"><button data-tr="auto">자동 (추천)</button><button data-tr="alpha">알파</button><button data-tr="compat">호환</button><button data-tr="key">색 키 (예전)</button></div>
   <p class="note">배경이 검게 나오면 다른 방식을 골라 보세요.</p></div>
 </div>
 <p class="note">게임은 '창 전체화면(테두리 없는 창)' 모드여야 오버레이가 위에 보여요.</p>
</section>
<!-- 필터 (후원 강조 / 강조 단어 / 차단) -->
<section class="pane" id="p-filter">
 <div class="box">
  <div class="swrow"><span class="t"><b>후원 · 슈퍼챗 강조</b><span>치지직 후원, 유튜브 슈퍼챗 · 슈퍼 스티커 · 멤버십을 색 띠로 강조하고 잠깐 고정해요 (오버레이 + 송출 화면).</span></span><button class="sw" id="don_hl" aria-label="후원 강조 켜기/끄기"></button></div>
  <div class="donpv"><em>5,000원</em>후원 강조는 이렇게 보여요</div>
  <div class="row" id="donrow" style="font-size:12px;color:var(--sub);flex-wrap:wrap">
   <label for="don_min">최소 금액</label><input class="inp num" type="number" id="don_min" min="0" step="1000" style="width:96px"><span>원 이상</span>
   <span style="width:14px"></span>
   <label for="don_hold">고정 시간</label><input class="inp num" type="number" id="don_hold" min="5" max="300"><span>초 (5~300)</span>
  </div>
  <p class="note">고정 시간 동안은 채팅이 많아도 밀려 지워지지 않아요 (한 번에 최대 3줄). 외화 슈퍼챗은 대략 원으로 바꿔서 최소 금액과 비교해요. 멤버십은 금액과 상관없이 강조해요.</p>
 </div>
 <div class="box">
  <h2>강조 단어 <span style="font-weight:400;color:var(--mut);font-size:12px">· 들어간 채팅을 노란 테두리로</span></h2>
  <div class="swrow"><span class="t"><b>내 닉네임 자동 강조</b><span id="mehint">로그인한 계정 닉네임이 들어간 채팅을 강조해요 (닉네임은 저장하지 않아요).</span></span><button class="sw" id="kw_self" aria-label="내 닉네임 강조 켜기/끄기"></button></div>
  <div class="chips" id="c_kw_words"></div>
  <div class="row"><input class="inp" id="i_kw_words" maxlength="40" placeholder="단어 넣고 Enter (대소문자 구분 없음)" style="height:32px"><button class="btn sm" onclick="addWord('kw_words')">추가</button></div>
 </div>
 <div class="box">
  <h2>숨기기 (차단)</h2>
  <span class="lbl">이 단어가 들어간 채팅</span>
  <div class="chips" id="c_bl_words"></div>
  <div class="row"><input class="inp" id="i_bl_words" maxlength="40" placeholder="단어 넣고 Enter" style="height:32px"><button class="btn sm" onclick="addWord('bl_words')">추가</button></div>
  <span class="lbl">봇 닉네임</span>
  <div class="chips" id="c_bl_bots"></div>
  <div class="row"><input class="inp" id="i_bl_bots" maxlength="40" placeholder="봇 닉네임 넣고 Enter" style="height:32px"><button class="btn sm" onclick="addWord('bl_bots')">추가</button></div>
  <div class="swrow"><span class="t"><b>! 명령어 숨기기</b><span>!로 시작하는 채팅(봇 명령어)을 숨겨요.</span></span><button class="sw" id="bl_cmd" aria-label="명령어 숨기기 켜기/끄기"></button></div>
  <span class="lbl">숨긴 사람</span>
  <div class="chips" id="c_bl_users"></div>
  <div class="msg hint" id="fltmsg"></div>
 </div>
 <div class="sec"><h2>최근 채팅한 사람 <span style="font-weight:400;color:var(--mut);font-size:12px">(최근 50명)</span></h2><button class="btn plain sm" onclick="loadFlt()">↻ 새로고침</button></div>
 <div class="list" id="sndlist"></div>
</section>
<!-- 계정 -->
<section class="pane" id="p-acct">
 <div class="box acc" id="acz"><span class="bdg cz">치지직</span><span class="mid"><b>네이버 계정</b><span id="acz_t" class="c-mut">확인 중…</span></span><span id="acz_b"></span></div>
 <div class="box acc" id="ayt"><span class="bdg yt">유튜브</span><span class="mid"><b>구글 계정</b><span id="ayt_t" class="c-mut">확인 중…</span></span><span id="ayt_b"></span></div>
 <div class="msg" id="amsg"></div>
 <p class="note">로그인은 껐다 켜도 유지돼요 (네이버 '로그인 상태 유지'를 안 켜도 돼요). 로그인이 풀리면 오버레이 위에도 알림이 떠요.</p>
 <label class="chk"><input type="checkbox" id="edge_ua_login"> 구글 로그인이 막히면 켜고 다시 로그인 (Edge 식별자 사용)</label>
</section>
<!-- 방송 송출 (OBS) -->
<section class="pane" id="p-obs">
 <div class="box">
  <div class="swrow"><span class="t"><b>게임 위 오버레이를 방송에서 숨기기</b><span>내 모니터에는 그대로 보이고, OBS 화면 캡처 · 녹화 · 화면 공유 · 스크린샷에는 안 찍혀요. 아래 'OBS로 채팅 송출'은 그대로 나가요. 캡처보드로 모니터 화면을 그대로 받는 방송에는 보여요.</span></span><button class="sw" id="hide_capture" aria-label="오버레이를 방송에서 숨기기 켜기/끄기"></button></div>
  <div class="msg" id="capmsg"></div>
 </div>
 <div class="box">
  <div class="swrow"><span class="t"><b>OBS로 채팅 송출</b><span>내 컴퓨터 안에서만 열리는 채팅 페이지를 켜요. 다른 기기나 인터넷에선 열 수 없어요.</span></span><button class="sw" id="obs_enabled" aria-label="방송 송출 켜기/끄기"></button></div>
  <div class="row" style="font-size:12px"><span id="obsst" class="c-mut">○ 꺼짐</span><span id="obscl" class="c-mut"></span></div>
  <div class="row"><input class="inp obsurl" id="obsurl" readonly aria-label="송출 주소"><button class="btn sm pri" id="obscopy" onclick="obsCopy()">주소 복사</button><button class="btn sm" id="obsopen" onclick="obsOpen(false)">브라우저로 열기</button></div>
  <div class="row" style="font-size:12px;color:var(--sub)"><label for="obs_port">포트</label><input class="inp num" type="number" id="obs_port" min="1024" max="65535"><span>1024~65535 · 기본 18765</span><button class="btn plain sm" onclick="obsOpen(true)">예시 화면 열기</button></div>
  <div class="msg" id="obsmsg"></div>
 </div>
 <div class="fld"><span class="lbl">송출 채팅 모양</span>
  <div class="seg" id="obsstseg">
   <button data-st="follow"><i class="pv"><u class="l1"></u><u class="ba s"></u></i>오버레이 따라</button>
   <button data-st="basic"><i class="pv"><u class="l1"></u><u class="l2"></u></i>기본</button>
   <button data-st="a"><i class="pv"><u class="ba"></u><u class="ba s"></u></i>A 상자</button>
   <button data-st="b"><i class="pv"><u class="bb"></u><u class="bb s"></u></i>B 말풍선</button>
   <button data-st="c"><i class="pv"><u class="bc"></u><u class="bc s yt"></u></i>C 캡슐</button>
  </div>
 </div>
 <div class="fld"><span class="lbl">송출할 채팅</span>
  <div class="seg st4" id="obsvseg">
   <button data-v="follow"><i class="col"><b class="mx"></b></i>오버레이 따라</button>
   <button data-v="mix"><i class="col"><b class="mx"></b></i>혼합</button>
   <button data-v="cz"><i><b class="cz"></b></i>치지직만</button>
   <button data-v="yt"><i><b class="yt"></b></i>유튜브만</button>
  </div>
 </div>
 <div class="rng"><label for="obs_lines"><span>송출 채팅 줄 수</span><span id="v_obs_lines"></span></label><input type="range" min="1" max="50" id="obs_lines"></div>
 <div class="box">
  <div class="swrow"><span class="t"><b>오래된 줄 사라지기 (송출 화면)</b><span>오버레이 설정과 따로예요. 오버레이를 숨기거나 자동 숨김돼도 송출 화면은 그대로 보여요.</span></span><button class="sw" id="obs_fade" aria-label="송출 화면 오래된 줄 사라지기 켜기/끄기"></button></div>
  <div class="row" id="ofdrow" style="font-size:12px;color:var(--sub)"><label for="obs_fade_sec">사라지기까지</label><input class="inp num" type="number" id="obs_fade_sec" min="5" max="120"><span>초 (5~120)</span></div>
 </div>
 <div class="fld"><span class="lbl">가로 정렬</span>
  <div class="seg nc3" id="obsalseg">
   <button data-al="left">왼쪽</button><button data-al="center">가운데</button><button data-al="right">오른쪽</button>
  </div>
 </div>
 <div class="fld"><span class="lbl">쌓는 방향</span>
  <div class="seg nc2" id="obsvaseg">
   <button data-va="bottom">아래부터 (새 줄이 맨 아래)</button><button data-va="top">위부터 (맨 위에서 시작)</button>
  </div>
 </div>
 <div class="box">
  <div class="swrow"><span class="t"><b>선명한 글자</b><span>번지는 그림자 없이 또렷한 테두리만 그려요. OBS 화면에서 글자가 흐릿하면 켜 두세요.</span></span><button class="sw" id="obs_sharp" aria-label="송출 화면 선명한 글자 켜기/끄기"></button></div>
 </div>
 <div class="rng"><label for="obs_opacity"><span>송출 불투명도 (오버레이와 따로)</span><span id="v_obs_opacity"></span></label><input type="range" min="10" max="100" id="obs_opacity"></div>
 <p class="note">글자 크기 · 배지 · 닉네임 색 · 상자 배경 불투명도는 [보기] 탭 설정을 따라요.</p>
 <div class="box">
  <h2>OBS에 넣는 방법</h2>
  <ol class="steps">
   <li>위에서 송출을 켜고 <b>[주소 복사]</b>를 눌러요.</li>
   <li>OBS <b>소스 목록 ＋ → 브라우저</b>를 고르고 이름을 정해요.</li>
   <li><b>URL</b>에 붙여넣고 <b>너비 400 · 높이 600</b>(원하는 크기로) → 확인. 배경은 저절로 투명해요.</li>
  </ol>
  <p class="note">'OBS를 통해 오디오 제어'는 켜든 끄든 상관없어요 (소리 없음). 이 프로그램을 OBS보다 늦게 켰다면 소스 속성의 [현재 페이지 새로고침]을 눌러 주세요. 프로그램을 다시 켜면 송출 화면은 알아서 다시 연결돼요. 포트를 바꾸면 주소도 바뀌니 OBS URL도 바꿔 주세요.</p>
  <h2>주소 뒤에 붙이는 옵션 (선택)</h2>
  <table class="qp">
   <tr><td><code>?lines=10</code></td><td>줄 수 (1~100)</td></tr>
   <tr><td><code>?fade=30</code></td><td>30초 지난 줄 사라짐 (0 = 안 사라짐)</td></tr>
   <tr><td><code>?style=a</code></td><td>모양: basic · a · b · c</td></tr>
   <tr><td><code>?mode=chzzk</code></td><td>mixed · chzzk · youtube</td></tr>
   <tr><td><code>?font=120</code></td><td>글자 크기 %</td></tr>
   <tr><td><code>?bg=60</code> <code>?op=90</code></td><td>상자 배경 / 전체 불투명도 %</td></tr>
   <tr><td><code>?badge=0</code> <code>?nick=platform</code></td><td>배지 숨김 / 닉네임 플랫폼 색</td></tr>
   <tr><td><code>?align=right</code></td><td>가로 정렬: left · center · right</td></tr>
   <tr><td><code>?valign=top</code></td><td>쌓는 방향: bottom(아래부터) · top(위부터)</td></tr>
   <tr><td><code>?sharp=0</code></td><td>선명한 글자 끄기 (예전 번지는 테두리)</td></tr>
  </table>
  <p class="note">여러 개는 &amp;로 이어요. 주소 옵션이 위 설정보다 우선해요. 예: <code id="obsex">…/obs?lines=10&amp;style=a&amp;align=right</code></p>
 </div>
</section>
</main>
<footer><span>창을 닫아도 트레이에서 계속 실행돼요</span><span id="upd">새 버전 확인 중…</span></footer>
<script>
function api(){ return window.pywebview.api; }
const HK=['toggle_hotkey','chat_cz_hotkey','chat_yt_hotkey','view_hotkey','bug_hotkey','link_hotkey'];
const PN={cz:'치지직',yt:'유튜브'};
let state=null, capKey=null, editing=false, stat=null;
function $(id){ return document.getElementById(id); }
function el(t,c,x){ const e=document.createElement(t); if(c) e.className=c; if(x!=null) e.textContent=x; return e; }
function setMsg(id,t,ok){ const m=$(id); m.className='msg '+(ok===null?'hint':ok?'ok':'err'); m.textContent=t||''; }
// ---- 탭
function tab(t){ document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));
 document.querySelectorAll('.pane').forEach(p=>p.classList.toggle('on',p.id==='p-'+t));
 if(t==='quick'){ try{ api().live_touch(); }catch(e){} } if(t==='view') loadRect(); if(t==='filter') loadFlt(); }
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>tab(b.dataset.t));
// ---- 단축키 이름
const CODE={Enter:'Enter',Space:'Space',Tab:'Tab',Backspace:'Backspace',Insert:'Insert',Delete:'Delete',Home:'Home',End:'End',PageUp:'PageUp',PageDown:'PageDown',
 ArrowLeft:'Left',ArrowRight:'Right',ArrowUp:'Up',ArrowDown:'Down',Pause:'Pause',ScrollLock:'ScrollLock',Backquote:'`',Minus:'-',Equal:'=',BracketLeft:'[',BracketRight:']',
 Backslash:'\\',Semicolon:';',Quote:"'",Comma:',',Period:'.',Slash:'/',NumpadMultiply:'NumMul',NumpadAdd:'NumPlus',NumpadSubtract:'NumMinus',NumpadDecimal:'NumDot',NumpadDivide:'NumDiv',NumpadEnter:'Enter'};
function keyName(e){ const c=e.code; if(/^Key[A-Z]$/.test(c)) return c.slice(3); if(/^Digit\d$/.test(c)) return c.slice(5);
 if(/^Numpad\d$/.test(c)) return 'Num'+c.slice(6); if(/^F\d{1,2}$/.test(c)) return c; return CODE[c]||null; }
// ---- 전체 그리기
function render(){ const c=state.cfg;
 $('ver').textContent='v'+state.ver;
 const a=document.activeElement;
 if(a!==$('cz')) $('cz').value=c.chzzk_input||''; if(a!==$('yt')) $('yt').value=c.youtube_input||'';
 const errs=Object.keys(state.errors||{}).map(Number);
 HK.forEach((k,i)=>{ const e=$('k_'+k); e.textContent=c[k]; e.classList.remove('cap'); e.classList.toggle('bad',errs.includes(i+1)); });
 $('kmsg').className='msg err'; $('kmsg').textContent = errs.length ? '다른 프로그램(또는 v2)이 쓰고 있어요: '+errs.map(i=>c[HK[i-1]]).join(', ') : '';
 for(const k of ['opacity','max_lines','font_scale','bg_opacity']){ $(k).value=c[k]; showVal(k); }
 const st=c.chat_style||'basic'; document.querySelectorAll('#stseg button').forEach(b=>b.classList.toggle('on',b.dataset.st===st));
 const nc=c.nick_color==='platform'?'platform':'user'; document.querySelectorAll('#ncseg button').forEach(b=>b.classList.toggle('on',b.dataset.nc===nc));
 document.querySelectorAll('#trseg button').forEach(b=>b.classList.toggle('on',b.dataset.tr===(c.trans_method||'auto')));
 $('bgrow').style.opacity=st==='basic'?.45:1; $('bghint').textContent=st==='basic'?'(A·B·C 모양에서 쓰여요)':'(0%면 배경 없음)';
 $('fade_old').classList.toggle('on',!!c.fade_old); $('fdrow').style.opacity=c.fade_old?1:.45; $('fade_sec').value=c.fade_sec;
 for(const k of ['show_badge','edge_ua_login']) $(k).checked=!!c[k];
 document.querySelectorAll('#vseg button').forEach(b=>b.classList.toggle('on',b.dataset.v===(c.view_mode||'mix')));
 $('vhk').textContent='· '+c.view_hotkey+'로 바꾸기'; $('bughk').textContent=c.bug_hotkey;
 $('fair_share').classList.toggle('on',c.fair_share!==false);
 if(document.activeElement!==$('link_max')) $('link_max').value=c.link_max; $('lkhk').textContent=c.link_hotkey;
 $('auto_hide').classList.toggle('on',!!c.auto_hide); $('ahrow').style.opacity=c.auto_hide?1:.45; $('auto_hide_sec').value=c.auto_hide_sec;
 const sel=$('preset_hk_mod'); if(!sel.options.length) for(const m of state.mods){ const o=el('option',null,m); o.value=m; sel.appendChild(o); }
 sel.value=c.preset_hk_mod; $('preset_hotkeys').classList.toggle('on',!!c.preset_hotkeys);
 const pe=state.perr||[]; if(pe.length) setMsg('kmsg','이 프리셋 단축키는 다른 프로그램이 쓰고 있어요: '+pe.map(d=>c.preset_hk_mod+'+'+d).join(', '),false);
 renderPresets(); renderRecent(); if(live) renderLive(live); if(stat) renderSt(stat);
 renderObs(c); renderDon(c);
}
// ---- 필터
function renderDon(c){ $('don_hl').classList.toggle('on',!!c.don_hl); $('donrow').style.opacity=c.don_hl?1:.45;
 if(document.activeElement!==$('don_min')) $('don_min').value=c.don_min; if(document.activeElement!==$('don_hold')) $('don_hold').value=c.don_hold;
 $('kw_self').classList.toggle('on',!!c.kw_self); $('bl_cmd').classList.toggle('on',!!c.bl_cmd); }
let flt=null;
function chip(text,onx,title){ const c=el('span','chip'); const t=el('span',null,text); if(title) c.title=title; c.appendChild(t);
 const b=el('button',null,'×'); b.title='빼기'; b.onclick=onx; c.appendChild(b); return c; }
function renderChips(key){ const box=$('c_'+key); box.innerHTML=''; const L=flt[key]||[];
 if(!L.length){ box.appendChild(el('span','none',key==='kw_words'?'(없음)':'(없음)')); return; }
 L.forEach((w,i)=>box.appendChild(chip(w,()=>setList(key,L.filter((_,j)=>j!==i))))); }
function renderFlt(F){ flt=F; for(const k of ['kw_words','bl_words','bl_bots']) renderChips(k);
 const ub=$('c_bl_users'); ub.innerHTML='';
 if(!(F.bl_users||[]).length) ub.appendChild(el('span','none','(없음) — 아래 최근 채팅 목록에서 [숨기기]를 누르세요'));
 (F.bl_users||[]).forEach(x=>ub.appendChild(chip(PN[x.p]+' · '+(x.n||'(이름 모름)'),()=>blk(x.p,x.u,x.n,false), x.u?'고유값으로 숨김 (닉네임을 바꿔도 숨겨져요)':'닉네임으로 숨김')));
 const nm=Object.entries(F.me_names||{}).filter(([p,n])=>n).map(([p,n])=>PN[p]+' '+n);
 $('mehint').textContent = nm.length ? '지금 강조 중: '+nm.join(', ')+' (저장하지 않아요)' : '로그인한 계정 닉네임이 들어간 채팅을 강조해요. 로그인하면 자동으로 알아내요 (저장하지 않아요).';
 setMsg('fltmsg', F.hidden ? '이번 실행에서 숨긴 채팅 '+F.hidden+'개' : '', null);
 const box=$('sndlist'); box.innerHTML='';
 if(!(F.recent||[]).length){ box.appendChild(el('div','empty','아직 채팅이 없어요')); return; }
 F.recent.forEach(x=>{ const r=el('div','it'+(x.b?' blk':'')); r.appendChild(bdg(x.p)); const mid=el('span','mid'); mid.appendChild(el('span','nm',x.n)); mid.appendChild(el('span','tx',x.t||'')); r.appendChild(mid);
  const acts=el('span','acts'); acts.appendChild(x.b ? sbtn('숨김 해제',()=>blk(x.p,x.u,x.n,false),'ghost') : sbtn('숨기기',()=>blk(x.p,x.u,x.n,true),'off'));
  r.appendChild(acts); box.appendChild(r); }); }
async function loadFlt(){ try{ renderFlt(await api().filter_state()); }catch(e){} }
async function setList(key,L){ const r=await api().set_list(key,L); if(r){ flt[key]=r; state.cfg[key]=r; renderChips(key); } }
function addWord(key){ const i=$('i_'+key), v=i.value.trim(); if(!v) return; i.value=''; setList(key,[...(flt[key]||[]),v]); }
for(const k of ['kw_words','bl_words','bl_bots']) $('i_'+k).addEventListener('keydown',e=>{ if(e.key==='Enter'&&!e.isComposing) addWord(k); });
async function blk(p,u,n,on){ await api().block(p,u,n,on); loadFlt(); }
$('don_hl').onclick=async ()=>{ const v=!state.cfg.don_hl; await api().set_value('don_hl', v); state.cfg.don_hl=v; renderDon(state.cfg); };
$('kw_self').onclick=async ()=>{ const v=!state.cfg.kw_self; await api().set_value('kw_self', v); state.cfg.kw_self=v; renderDon(state.cfg); };
$('bl_cmd').onclick=async ()=>{ const v=!state.cfg.bl_cmd; await api().set_value('bl_cmd', v); state.cfg.bl_cmd=v; renderDon(state.cfg); };
for(const k of ['don_min','don_hold']) $(k).addEventListener('change', async e=>{ const v=await api().set_value(k, e.target.value); if(v!=null){ e.target.value=v; state.cfg[k]=v; } });
// ---- 방송 송출
$('hide_capture').onclick=async ()=>{ const r=await api().set_hide_capture(!state.cfg.hide_capture); if(!r) return; state.cfg.hide_capture=r.v; renderObs(state.cfg);
 setMsg('capmsg', r.err || (r.v ? '켰어요. 방송 전에 OBS 미리보기에서 안 보이는지 한 번 확인하세요.' : '껐어요. 이제 화면 캡처에 오버레이도 찍혀요.'), !r.err); };
function renderObs(c){ $('hide_capture').classList.toggle('on',!!c.hide_capture); $('obs_enabled').classList.toggle('on',!!c.obs_enabled);
 if(document.activeElement!==$('obs_port')) $('obs_port').value=c.obs_port;
 document.querySelectorAll('#obsstseg button').forEach(b=>b.classList.toggle('on',b.dataset.st===c.obs_style));
 document.querySelectorAll('#obsvseg button').forEach(b=>b.classList.toggle('on',b.dataset.v===c.obs_view));
 $('obs_lines').value=c.obs_lines; $('v_obs_lines').textContent=c.obs_lines+'줄';
 $('obs_fade').classList.toggle('on',!!c.obs_fade); $('ofdrow').style.opacity=c.obs_fade?1:.45; if(document.activeElement!==$('obs_fade_sec')) $('obs_fade_sec').value=c.obs_fade_sec;
 $('obs_sharp').classList.toggle('on',!!c.obs_sharp); $('obs_opacity').value=c.obs_opacity; $('v_obs_opacity').textContent=c.obs_opacity+'%';
 document.querySelectorAll('#obsalseg button').forEach(b=>b.classList.toggle('on',b.dataset.al===c.obs_align));
 document.querySelectorAll('#obsvaseg button').forEach(b=>b.classList.toggle('on',b.dataset.va===c.obs_valign)); }
function renderObsSt(o){ const e=$('obsst');
 if(o.on){ e.textContent='● 켜짐 · '+o.url; e.className='c-ok'; $('obscl').textContent = o.clients ? '· 보고 있는 화면 '+o.clients+'개' : '· 아직 연결된 화면 없음'; }
 else if(o.err){ e.textContent='▲ '+o.err; e.className='c-warn'; $('obscl').textContent=''; }
 else { e.textContent='○ 꺼짐'; e.className='c-mut'; $('obscl').textContent=''; }
 $('obsurl').value=o.url; $('obsex').textContent=o.url+'?lines=10&style=a&mode=chzzk';
 $('obscopy').disabled=$('obsopen').disabled=!o.on; }
async function obsSet(k,v){ const r=await api().obs_set(k,v); if(r){ state.cfg[k]=r.v; renderObs(state.cfg); renderObsSt(r.st);
  if(k==='obs_enabled'||k==='obs_port') setMsg('obsmsg', r.st.err ? '' : (r.st.on ? '켰어요. 주소를 복사해서 OBS 브라우저 소스에 넣으세요.' : '껐어요.'), r.st.err ? null : true); } return r; }
async function obsCopy(){ const r=await api().obs_copy(); setMsg('obsmsg', r.ok ? '복사했어요: '+r.url : '복사하지 못했어요. 주소를 직접 선택해서 복사해 주세요.', r.ok); }
async function obsOpen(demo){ const on=await api().obs_open(demo); if(!on) setMsg('obsmsg','먼저 송출을 켜 주세요.',false); }
$('obs_enabled').onclick=()=>obsSet('obs_enabled', !state.cfg.obs_enabled);
$('obs_fade').onclick=()=>obsSet('obs_fade', !state.cfg.obs_fade);
$('obs_port').addEventListener('change', e=>obsSet('obs_port', e.target.value));
$('obs_port').addEventListener('keydown', e=>{ if(e.key==='Enter') e.target.blur(); });
$('obs_fade_sec').addEventListener('change', e=>obsSet('obs_fade_sec', e.target.value));
$('obs_lines').addEventListener('input', e=>{ $('v_obs_lines').textContent=e.target.value+'줄'; });
$('obs_lines').addEventListener('change', e=>obsSet('obs_lines', e.target.value));
document.querySelectorAll('#obsstseg button').forEach(b=>b.onclick=()=>obsSet('obs_style', b.dataset.st));
document.querySelectorAll('#obsvseg button').forEach(b=>b.onclick=()=>obsSet('obs_view', b.dataset.v));
document.querySelectorAll('#obsalseg button').forEach(b=>b.onclick=()=>obsSet('obs_align', b.dataset.al));
document.querySelectorAll('#obsvaseg button').forEach(b=>b.onclick=()=>obsSet('obs_valign', b.dataset.va));
$('obs_sharp').onclick=()=>obsSet('obs_sharp', !state.cfg.obs_sharp);
$('obs_opacity').addEventListener('input', e=>{ $('v_obs_opacity').textContent=e.target.value+'%'; });
$('obs_opacity').addEventListener('change', e=>obsSet('obs_opacity', e.target.value));
// ---- 상태 (머리 카드 / 연결 해제 버튼 / 계정 / 아래 줄)
function connText(s){
 if(!s.enabled) return ['○ 연결 해제됨','c-mut'];
 if(!s.url) return s.input ? [s.msg ? '○ 방송 대기 중' : '○ 꺼짐','c-mut'] : ['○ 주소 없음','c-mut'];
 if(s.conn==='lost') return ['▲ 연결 끊김','c-warn'];
 if(s.conn==='ok') return ['● 채팅 연결됨','c-ok'];
 return ['… 연결 중','c-amb']; }
function loginText(s){ const v = s.acct!==null&&s.acct!==undefined ? s.acct : s.logged;
 if(v===true) return ['● 로그인됨','c-ok']; if(v===false) return ['▲ 로그인 필요','c-warn']; return ['… 로그인 확인 중','c-mut']; }
function renderSt(S){
 { const t=(S&&S.trans)||{}, n={alpha:'알파',compat:'호환',key:'색 키'}[t.now]; $('trst').textContent = !n ? '' : '· 지금 '+n+(t.v==='ok'?' (투명 확인됨)':t.v==='opaque'?' (⚠ 투명 안 됨)':''); } if(S&&S.cap_err&&state&&state.cfg.hide_capture) setMsg('capmsg','⚠ '+S.cap_err,false); stat=S;
 for(const p of ['cz','yt']){ const s=S.src[p]; const [t,c]=connText(s); const e=$('s'+p); e.textContent=t; e.className=c;
  e.title = s.conn==='lost' ? (s.reason||'')+' — 자동으로 다시 연결 중' : (s.msg||'');
  const [lt,lc]=loginText(s); $('l'+p).textContent=lt; $('l'+p).className=lc;
  $('n'+p).textContent = s.name || s.input || '주소를 넣어 주세요';
  $('off'+p).disabled = !s.enabled || !s.input;
  // 계정 탭
  const v = s.acct!==null&&s.acct!==undefined ? s.acct : s.logged;
  const at=$('a'+p+'_t'), ab=$('a'+p+'_b'), box=$('a'+p);
  const want = v===true ? 'out' : 'in';
  if(ab.dataset.k!==want){ ab.dataset.k=want; ab.innerHTML='';
   const b = want==='out' ? el('button','btn sm','로그아웃') : el('button','btn sm '+(p==='cz'?'pri':'ytp'),'로그인');
   b.onclick = want==='out' ? ()=>logout(p,b) : ()=>api().login(p); ab.appendChild(b); }
  if(v===true){ at.textContent = p==='cz' ? '● 로그인됨 · 껐다 켜도 유지돼요' : '● 로그인됨'; at.className='c-ok'; box.classList.remove('warnb'); }
  else if(v===false){ at.textContent='▲ 로그인하면 채팅을 보낼 수 있어요'; at.className='c-warn'; box.classList.add('warnb'); }
  else { at.textContent='… 확인 중'; at.className='c-mut'; box.classList.remove('warnb'); }
 }
 if(S.obs) renderObsSt(S.obs);
 $('tgl').textContent = (S.vis ? '오버레이 숨기기' : '오버레이 보이기')+' · '+S.hk;
 const u=S.upd||{}, ue=$('upd');
 if(u.state==='new'){ const sig='new|'+u.ver+'|'+(u.err||'')+'|'+u.can; if(ue.dataset.sig!==sig){ ue.dataset.sig=sig; ue.innerHTML='';
   ue.appendChild(el('span','new','새 버전 v'+u.ver+' 나왔어요 '));
   if(u.can){ const b=el('button','btn sm pri','지금 업데이트'); b.style.height='26px'; b.onclick=async()=>{ b.disabled=true; const r=await api().do_update(); if(!r.ok){ b.disabled=false; ue.title=r.msg; } poll(); }; ue.appendChild(b); ue.appendChild(document.createTextNode(' ')); }
   const a=el('a',null,'릴리즈 페이지'); a.onclick=()=>api().open_release(); ue.appendChild(a);
   if(u.err){ const e=el('div','c-warn',u.err); e.style.marginTop='3px'; ue.appendChild(e); } } }
 else if(u.state==='downloading'){ ue.dataset.sig=''; ue.textContent='v'+u.ver+' 내려받는 중… '+(u.msg||((u.pct||0)+'%')); }
 else if(u.state==='applying'){ ue.dataset.sig=''; ue.textContent='v'+u.ver+'로 바꾸는 중… 잠깐 꺼졌다가 다시 켜져요'; }
 else { const sig=(u.state||'')+'|'+(u.at||''); if(ue.dataset.sig!==sig){ ue.dataset.sig=sig;   // 같은 상태면 다시 그리지 않음 (버튼을 누르는 중에 바뀌지 않게)
  ue.textContent = u.state==='latest' ? '최신 버전이에요'+(u.at?' ('+u.at+' 확인) ':' ') : u.state==='error' ? '새 버전을 확인하지 못했어요 ' : '새 버전 확인 중… ';
  if(u.state==='latest'||u.state==='error'){ const b=el('button','btn sm','업데이트 확인'); b.style.height='26px'; b.onclick=async()=>{ b.disabled=true; await api().check_update(); poll(); }; ue.appendChild(b); } } }
}
async function poll(){ try{ renderSt(await api().get_status()); }catch(e){} }
// ---- 방송 연결
async function setSrc(p){ setMsg(p+'msg','확인 중…',null);
 const r=await api().set_source(p, $(p).value);
 setMsg(p+'msg', r.ok ? r.msg : r.msg, r.ok); state=await api().get_state(); render(); poll(); }
async function disc(p){ const r=await api().disconnect(p); setMsg(p+'msg',r.msg,r.ok?null:false); state=await api().get_state(); render(); poll(); }
async function showSrc(p){ const on=await api().show_source(p); $('sb'+p).textContent = PN[p]+(on ? ' 원본 다시 숨기기' : ' 원본 보기'); }
// ---- 빠른 전환
function sbtn(label,fn,cls){ const b=el('button','btn sm '+(cls||''),label); b.onclick=e=>{ e.stopPropagation(); fn(b); }; return b; }
function bdg(p){ return el('span','bdg '+p,PN[p]); }
function desc(x){ return [x.cz?'치지직 '+(x.czn||''):'', x.yt?'유튜브 '+(x.ytn||x.yt):''].filter(Boolean).join(' / '); }
function renderPresets(){ const c=state.cfg, box=$('plist'); box.innerHTML='';
 if(!(c.presets||[]).length){ box.appendChild(el('div','empty','저장된 프리셋이 없어요. 방송을 연결한 뒤 [＋ 지금 설정 저장]을 누르세요.')); return; }
 c.presets.forEach((pr,i)=>{ const r=el('div','it'); r.title=desc(pr);
  r.appendChild(el('kbd','sm', i<9&&c.preset_hotkeys ? c.preset_hk_mod+'+'+(i+1) : (i<9?String(i+1):'·')));
  const mid=el('span','mid'); const nm=el('span','nm',pr.name); mid.appendChild(nm); mid.appendChild(el('span','ti',desc(pr))); r.appendChild(mid);
  const acts=el('span','acts');
  acts.appendChild(sbtn('적용',()=>pop('apply',i),'ghost'));
  acts.appendChild(sbtn('이름',()=>{ const inp=el('input','inp'); inp.type='text'; inp.maxLength=40; inp.value=pr.name;
    let done=false; const fin=save=>{ if(done) return; done=true; if(save) pop('rename',i,inp.value); else load(); };
    inp.onkeydown=e=>{ e.stopPropagation(); if(e.key==='Enter') fin(true); else if(e.key==='Escape') fin(false); }; inp.onblur=()=>fin(true);
    nm.replaceWith(inp); inp.focus(); inp.select(); }));
  acts.appendChild(sbtn('▲',()=>pop('up',i))); acts.appendChild(sbtn('▼',()=>pop('down',i)));
  acts.appendChild(sbtn('삭제',b=>{ if(b.dataset.arm){ pop('delete',i); return; } b.dataset.arm='1'; b.textContent='정말?'; setTimeout(()=>{ b.dataset.arm=''; b.textContent='삭제'; },3000); },'off'));
  r.appendChild(acts); box.appendChild(r); }); }
function renderRecent(){ const c=state.cfg, box=$('rlist'); box.innerHTML='';
 if(!(c.recent||[]).length){ box.appendChild(el('div','empty','아직 없어요')); return; }
 c.recent.forEach((x,i)=>{ const r=el('div','it'); r.title=desc(x); const mid=el('span','mid'); mid.appendChild(el('span','nm',desc(x))); r.appendChild(mid);
  const acts=el('span','acts'); acts.appendChild(sbtn('연결',()=>rop('apply',i),'ghost')); acts.appendChild(sbtn('★ 프리셋으로',()=>rop('save',i)));
  r.appendChild(acts); box.appendChild(r); }); }
async function savePreset(){ const n=$('pname'); setMsg('pmsg','저장 중…',null); const r=await api().save_preset(n.value); setMsg('pmsg',r.msg,r.ok); if(r.ok) n.value=''; state=await api().get_state(); render(); }
async function pop(op,i,arg){ if(op==='apply') setMsg('pmsg','연결 중…',null); const r=await api().preset_op(op,i,arg===undefined?null:arg); if(r&&r.msg) setMsg('pmsg',r.msg,r.ok); state=await api().get_state(); render(); poll(); }
async function rop(op,i){ setMsg('pmsg',op==='save'?'저장 중…':'연결 중…',null); const r=await api().recent_op(op,i); if(r&&r.msg) setMsg('pmsg',r.msg,r.ok); state=await api().get_state(); render(); poll(); }
let live=null, liveT=-1, liveBusy=null;
function fmtV(v){ if(v==null||v==='') return ''; return typeof v==='number' ? v.toLocaleString()+'명' : String(v); }
function renderLive(L){ live=L; const box=$('lv'); box.innerHTML=''; const cur=L.cur||{};
 for(const p of ['cz','yt']){ const d=L[p]||{}, items=d.items||[];
  if(d.login===false){ const e=el('div','empty'); e.appendChild(bdg(p)); e.appendChild(document.createTextNode(' 로그인하면 '+(p==='cz'?'팔로우한':'구독한')+' 채널 방송이 보여요 → [계정] 탭')); box.appendChild(e); continue; }
  if(!d.t){ const e=el('div','empty'); e.appendChild(bdg(p)); e.appendChild(document.createTextNode(' 불러오는 중…')); box.appendChild(e); continue; }
  if(d.err && !items.length){ const e=el('div','empty'); e.appendChild(bdg(p)); e.appendChild(document.createTextNode(' 불러오지 못했어요: '+d.err)); box.appendChild(e); continue; }
  if(!items.length){ const e=el('div','empty'); e.appendChild(bdg(p)); e.appendChild(document.createTextNode(' 지금 방송 중인 '+(p==='cz'?'팔로우':'구독')+' 채널이 없어요')); box.appendChild(e); continue; }
  items.forEach((it,i)=>{ const r=el('button','it');
   if(p==='cz' ? cur.cz===it.cid : (it.vid ? cur.yt===it.vid : (cur.ytc && cur.ytc===it.handle))) r.classList.add('cur');
   r.appendChild(bdg(p)); const mid=el('span','mid'); mid.appendChild(el('span','nm',it.name||it.handle||it.cid));
   mid.appendChild(el('span','ti',it.title||(it.vid?'':'(방송 중 · 채널로 연결)'))); r.appendChild(mid);
   r.appendChild(el('span','vw',fmtV(it.viewers))); r.title=(it.name||'')+(it.title?' — '+it.title:'')+(it.cat?' ['+it.cat+']':'');
   r.onclick=()=>liveGo(p,i); box.appendChild(r); }); }
 $('lvtime').textContent = L.busy ? '불러오는 중…' : (L.t ? '마지막 '+new Date(L.t*1000).toLocaleTimeString()+' · 2분마다 자동' : '2분마다 자동');
}
async function liveGo(p,i){ const it=live[p].items[i]; setMsg('lvmsg',(it.name||'')+' 연결 중…',null); const r=await api().live_connect(p,it); setMsg('lvmsg',r.msg,r.ok); state=await api().get_state(); render(); renderLive(await api().get_live()); poll(); }
async function refreshLive(){ await api().refresh_live(); $('lvtime').textContent='불러오는 중…'; }
async function pollLive(){ try{ const L=await api().get_live(); if(L.t!==liveT||L.busy!==liveBusy){ liveT=L.t; liveBusy=L.busy; renderLive(L); } }catch(e){} }
// ---- 단축키
function cap(k){ if(capKey) return; capKey=k; api().capture(true); const e=$('k_'+k); e.textContent='키를 누르세요… (Esc 취소)'; e.classList.add('cap'); }
document.addEventListener('keydown', async e=>{ if(!capKey) return; e.preventDefault();
 if(e.key==='Escape'){ capKey=null; await api().capture(false); return load(); }
 const n=keyName(e); if(!n) return; const mods=[]; if(e.ctrlKey)mods.push('Ctrl'); if(e.shiftKey)mods.push('Shift'); if(e.altKey)mods.push('Alt'); if(e.metaKey)mods.push('Win');
 const k=capKey; capKey=null; await api().capture(false);
 const r=await api().set_hotkey(k,[...mods,n].join('+'));
 await load(); setMsg('kmsg', r.ok ? '변경됨' : r.msg, r.ok); });
async function resetKeys(){ state=await api().reset_hotkeys(); render(); }
$('preset_hotkeys').onclick=async ()=>{ await api().set_value('preset_hotkeys', !state.cfg.preset_hotkeys); state=await api().get_state(); render(); };
$('preset_hk_mod').addEventListener('change', async e=>{ await api().set_value('preset_hk_mod', e.target.value); state=await api().get_state(); render(); });
// ---- 보기
function showVal(k){ const v=$(k).value; $('v_'+k).textContent = k==='max_lines' ? v+'줄' : v+'%'; }
for(const k of ['opacity','max_lines','font_scale','bg_opacity']) $(k).addEventListener('input', e=>{ showVal(k); api().set_value(k, e.target.value); state.cfg[k]=+e.target.value; });
document.querySelectorAll('#stseg button').forEach(b=>b.onclick=async ()=>{ const v=await api().set_value('chat_style', b.dataset.st); if(v) state.cfg.chat_style=v; render(); });
document.querySelectorAll('#trseg button').forEach(b=>b.onclick=async ()=>{ const v=await api().set_value('trans_method', b.dataset.tr); if(v) state.cfg.trans_method=v; render(); });
document.querySelectorAll('#ncseg button').forEach(b=>b.onclick=async ()=>{ const v=await api().set_value('nick_color', b.dataset.nc); if(v) state.cfg.nick_color=v; render(); });
$('fade_old').onclick=async ()=>{ const v=!state.cfg.fade_old; await api().set_value('fade_old', v); state.cfg.fade_old=v; render(); };
$('fade_sec').addEventListener('change', async e=>{ const v=await api().set_value('fade_sec', e.target.value); if(v!=null){ e.target.value=v; state.cfg.fade_sec=v; } });
for(const k of ['show_badge','edge_ua_login']) $(k).addEventListener('change', e=>{ api().set_value(k, e.target.checked); state.cfg[k]=e.target.checked; });
document.querySelectorAll('#vseg button').forEach(b=>b.onclick=async ()=>{ const v=await api().set_value('view_mode', b.dataset.v); state.cfg.view_mode=v; render(); });
$('fair_share').onclick=async ()=>{ const v=!(state.cfg.fair_share!==false); await api().set_value('fair_share', v); state.cfg.fair_share=v; render(); };
async function setLink(n){ const v=await api().set_value('link_max', n); if(v!=null){ $('link_max').value=v; state.cfg.link_max=v; } }
function stepLink(d){ setLink(Math.max(1,Math.min(30,state.cfg.link_max+d))); }
$('link_max').addEventListener('change', e=>setLink(e.target.value));
async function clearLinks(){ await api().clear_links(); setMsg('lkmsg','지웠어요',true); setTimeout(()=>setMsg('lkmsg','',null),3000); }
async function bugReport(){ const b=$('bugbtn'); b.disabled=true; setMsg('bugmsg','저장 중…',null);
 try{ const r=await api().bug_report(); const m=$('bugmsg');
  if(r.ok){ m.className='msg ok'; m.textContent='저장했어요: '+r.path; const a=el('a',null,'열기'); a.onclick=()=>api().open_bug(r.path); m.appendChild(a); }
  else setMsg('bugmsg',r.msg||'저장 실패',false);
 }finally{ b.disabled=false; } }
$('auto_hide').onclick=async ()=>{ const v=!state.cfg.auto_hide; await api().set_value('auto_hide', v); state.cfg.auto_hide=v; render(); };
$('auto_hide_sec').addEventListener('change', async e=>{ const v=await api().set_value('auto_hide_sec', e.target.value); if(v!=null){ e.target.value=v; state.cfg.auto_hide_sec=v; } });
function fillRect(r){ if(!r) return; ['rx','ry','rw','rh'].forEach((id,i)=>$(id).value=r[i]); }
async function loadRect(){ try{ fillRect(await api().get_rect()); }catch(e){} }
async function applyRect(){ const v=['rx','ry','rw','rh'].map(id=>parseInt($(id).value,10)); if(v.some(isNaN)) return; fillRect(await api().set_rect(...v)); }
['rx','ry','rw','rh'].forEach(id=>$(id).addEventListener('keydown',e=>{ if(e.key==='Enter') applyRect(); }));
async function toggleEdit(){ editing=!editing; await api().set_edit(editing); const b=$('editbtn'); b.textContent = editing ? '조정 끝' : '위치·크기 조정 시작'; b.classList.toggle('pri',editing); loadRect(); }
// ---- 계정
async function logout(p,b){ if(!b.dataset.arm){ b.dataset.arm='1'; b.textContent='정말 로그아웃?'; setTimeout(()=>{ b.dataset.arm=''; b.textContent='로그아웃'; },3000); return; }
 b.disabled=true; setMsg('amsg','로그아웃 중…',null); const r=await api().logout(p); setMsg('amsg',r.msg,r.ok); poll(); }
async function load(){ state=await api().get_state(); render(); fillRect(state.rect); renderSt(state.st); }
window.addEventListener('focus', ()=>{ try{ api().live_touch(); }catch(e){} });
window.addEventListener('pywebviewready', () => { load(); setInterval(poll, 1500); setInterval(pollLive, 2000);
 setInterval(()=>{ if($('p-filter').classList.contains('on') && !document.querySelector('#sndlist:hover')) loadFlt(); }, 3000); });
</script></body></html>"""


BROWSER_ARGS = ("--disable-background-timer-throttling --disable-renderer-backgrounding "
                "--disable-backgrounding-occluded-windows --disable-features=CalculateNativeWinOcclusion "
                "--force-color-profile=srgb")      # 모니터 색 프로필·HDR에 따라 색이 바뀌지 않게


def wait_browser_exit(storage, sec=20):
    """앞서 켜 둔 내장 브라우저가 다 꺼질 때까지 기다림 (실행 인자가 다르면 같은 폴더를 함께 못 써서)."""
    p, end = os.path.join(storage, "EBWebView", "lockfile"), time.monotonic() + sec
    while time.monotonic() < end:
        try:
            os.close(os.open(p, os.O_RDWR))
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.3)
    log("이전 내장 브라우저가 아직 켜져 있음")


def main():
    _sig(kernel32.CloseHandle, wintypes.BOOL, wintypes.HANDLE)
    if len(sys.argv) >= 6 and sys.argv[1] == "--apply-update":     # 업데이트 도우미 (새 exe가 임시 폴더에서)
        try:
            pid = int(sys.argv[3])
        except ValueError:
            return
        sys.exit(apply_update(os.path.abspath(sys.argv[2]), pid, sys.argv[4], sys.argv[5]))
    if "--quit" in sys.argv[1:]:     # 실행 중인 것을 정상 종료 (업데이트할 때 강제 종료 대신)
        _sig(user32.FindWindowW, HWND, wintypes.LPCWSTR, wintypes.LPCWSTR)
        h = user32.FindWindowW("CCO3TrayWnd", None)
        if h:
            user32.PostMessageW(h, WM_APP_QUIT, 0, 0)
        return
    name = "Local\\" + APP_ID + ("-test" if os.environ.get("CCO3_DATA") else "")
    for _ in range(40):     # 스스로 다시 시작할 땐 이전 것이 꺼질 때까지 기다림
        h = kernel32.CreateMutexW(None, False, name)
        if ctypes.get_last_error() != 183:
            break
        if not (os.environ.get("CCO3_RESTARTED") or os.environ.get("CCO3_UPDATE_TOKEN") or os.environ.get("CCO3_UPDATE_FAILED")):
            ctypes.windll.user32.MessageBoxW(None, "이미 실행 중이에요. (트레이 아이콘을 확인하세요)", APP_NAME, 0x40)
            return
        kernel32.CloseHandle(h)
        time.sleep(0.5)
    else:
        return
    old = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
    if BROWSER_ARGS not in old:
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = f"{old} {BROWSER_ARGS}".strip()
    storage = os.path.join(data_dir(), "webview")
    wait_browser_exit(storage)
    copy_v2_login(storage)
    if os.environ.get("CCO3_DEBUG"):
        import faulthandler
        main._tb = open(os.path.join(data_dir(), "traceback.txt"), "w")
        faulthandler.dump_traceback_later(30, repeat=False, file=main._tb)
    app = App()
    webview.start(app.start, gui="edgechromium", private_mode=False, storage_path=storage)


if __name__ == "__main__":
    main()
