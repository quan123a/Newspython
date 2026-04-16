import tkinter as tk
from tkinter import messagebox, ttk
import requests, json, threading, time
from PIL import Image, ImageTk
from io import BytesIO
import webbrowser
from datetime import datetime
import os

# --- CẤU HÌNH ---
URL_FB_BASE = "https://bangtinlop10a1-default-rtdb.asia-southeast1.firebasedatabase.app/"
MK_ADMIN = "123"

# ═══════════════════════════════════════════════════════════════
#  MÀU SẮC SIDEBAR
# ═══════════════════════════════════════════════════════════════
SIDEBAR_W   = 220
SB_BG       = "#0F172A"   # nền sidebar
SB_ACTIVE   = "#1E3A5F"   # mục đang chọn
SB_HOVER    = "#1E293B"   # hover
SB_FG       = "#94A3B8"   # chữ thường
SB_FG_ACT   = "#38BDF8"   # chữ active
ACCENT      = "#38BDF8"
HEADER_BG   = "#0F172A"
CONTENT_BG  = "#F1F5F9"
CARD_BG     = "#FFFFFF"
CARD_BORDER = "#E2E8F0"

NAV_ITEMS = [
    ("📢",  "Thông Báo",   "tb"),
    ("📅",  "Trực Nhật",   "tn"),
    ("🕒",  "Thời Khóa Biểu", "tkb"),
    ("🏆",  "Thành Tích",  "tt"),
    ("🏅",  "Cá Nhân",     "cn"),
    ("📸",  "Kỷ Niệm",     "kn"),
    ("🗓",  "Lịch",        "lich"),
    ("❓",  "Hỏi Đáp",     "qa"),
    ("🔠",  "Cài Đặt",     "settings"),
]

class SmartBoard10A1:
    def __init__(self, root):
        self.root = root
        self.root.title("✨ 10A1 SMART BOARD")
        self.root.state('zoomed')
        self.root.configure(bg=CONTENT_BG)

        self.role        = "hocsinh"
        self.dark_mode   = False
        self.active_page = "tb"   # trang đang hiện
        self.marquee_text = ""
        self.text_objects = []
        self.gap = 100

        self.img_refs  = {}
        self.last_urls = {"tkb": ""}

        self.footer_data = {
            "contact": "Social Media 10A1",
            "madeby":  "Phương Thùy - Minh Tiến - Hữu Trí - Minh Triết - 10A1",
            "fb":             "https://www.facebook.com/share/1D3JZvKmic/",
            "tiktok_profile": "https://www.tiktok.com/@_10a1.weareone_?_r=1&_t=ZS-94XvXLzE7Ue",
            "tiktok_live":    "https://www.tiktok.com/@_10a1.weareone_live?_r=1&_t=ZS-94XvbFNuTbE",
        }

        self.slider_data = {
            "achievements": {"keys": [], "data": {}, "idx": 0},
            "memories":     {"keys": [], "data": {}, "idx": 0},
        }
        self.slider_ui = {}

        self.last_data = {
            "list_msg": {}, "list_duty": {},
            "list_achievements": {}, "list_memories": {}, "list_personal": {},
            "list_calendar": {},
        }

        # Calendar state
        self.cal_year  = datetime.now().year
        self.cal_month = datetime.now().month
        self.cal_events = {}   # key: "YYYY-MM-DD", value: dict of fb_id -> event
        self.cal_day_cells = {}  # key: "YYYY-MM-DD" -> frame widget

        self.notifications     = []
        self.notification_data = []
        self.unread_count      = 0
        self.noti_frame        = None
        self.noti_open         = False

        self.read_file   = "notifications_read.json"
        self.hidden_file = "notifications_hidden.json"
        self.read_ids    = set()
        self.hidden_ids  = set()
        self.load_local_status()

        self.scroll_debounce_id  = None
        self._page_frames        = {}   # cache frame từng trang
        self._sidebar_btns       = {}   # nút nav
        self._page_title_labels  = {}   # tiêu đề đầu mỗi trang

        # ── Q&A state ────────────────────────────────────
        self.qa_user         = None
        self.qa_users_data   = {}
        self.last_qa_data    = {}

        # ── Ghim nhanh ───────────────────────────────────
        self.pinned_items    = []
        self.pin_file        = "pins.json"
        self.load_pins()

        # ── Font / cỡ chữ ────────────────────────────────
        self.font_family     = "Segoe UI"
        self.font_size_base  = 11
        self.font_settings_file = "font_settings.json"
        self.load_font_settings()

        # ── Thời tiết ────────────────────────────────────
        self.weather_data    = {}
        self.weather_city    = "Can Tho"

        # Q&A widgets reference
        self.qa_entry = None
        self.qa_send_btn = None
        self.qa_subtitle_lbl = None
        self.qa_ask_label = None
        self.qa_list_icon_lbl = None
        self.qa_list_header_lbl = None
        self.qa_lbl_ask_row = None
        self.qa_entry_row = None
        self.qa_list_hdr = None
        self.qa_list_outer = None
        self.qa_canvas = None

        # Settings widgets reference
        self.settings_font_combo = None
        self.settings_size_var = None
        self.settings_weather_var = None
        self.settings_weather_entry = None
        self.settings_mem_lb = None
        self.settings_new_mem_entry = None
        self.settings_apply_btn = None
        self.settings_reset_btn = None
        self.settings_preview_lbl = None

        self.setup_ui()
        self.root.after(800,  self.apply_theme)
        threading.Thread(target=self.sync_engine, daemon=True).start()
        self.update_clock()
        self.root.after(1000, self.ask_admin)
        self.root.after(1500, self.fetch_weather)

    # ══════════════════════════════════════════════════════
    #  LOCAL STORAGE
    # ══════════════════════════════════════════════════════
    def load_local_status(self):
        try:
            if os.path.exists(self.read_file):
                with open(self.read_file, 'r', encoding='utf-8') as f:
                    self.read_ids = set(json.load(f))
        except: self.read_ids = set()
        try:
            if os.path.exists(self.hidden_file):
                with open(self.hidden_file, 'r', encoding='utf-8') as f:
                    self.hidden_ids = set(json.load(f))
        except: self.hidden_ids = set()

    def save_local_status(self):
        try:
            with open(self.read_file, 'w', encoding='utf-8') as f:
                json.dump(list(self.read_ids), f, ensure_ascii=False)
        except: pass
        try:
            with open(self.hidden_file, 'w', encoding='utf-8') as f:
                json.dump(list(self.hidden_ids), f, ensure_ascii=False)
        except: pass

    # ══════════════════════════════════════════════════════
    #  THEME / MÀU SẮC
    # ══════════════════════════════════════════════════════
    def toggle_dark_mode(self):
        if self.get_current_theme(): return
        self.dark_mode = not self.dark_mode
        self.dark_toggle_lbl.config(text="☀️" if self.dark_mode else "🌙")
        self.apply_theme()

    def get_base_colors(self):
        if self.dark_mode:
            return {
                "header_bg": "#0F172A", "header_fg": "#38BDF8",
                "header_clock_fg": "#F8FAFC", "header_status_fg": "#94A3B8",
                "header_switch_fg": "#60A5FA",
                "marquee_bg": "#1E293B", "marquee_fg": "#FDE047",
                "bg": "#0F172A", "sidebar_bg": "#020617",
                "sidebar_active": "#0F172A", "sidebar_fg": "#94A3B8",
                "sidebar_fg_act": "#38BDF8",
                "footer_bg": "#0F172A", "footer_fg": "white", "footer_sub_fg": "#94A3B8",
                "card_bg": "#1E293B", "card_border": "#334155",
                "text_primary": "#F8FAFC", "text_secondary": "#94A3B8",
                "qa_bg": "#1E3A5F", "qa_btn": "#1E293B",
                "section_colors": {
                    "msg": "#991B1B", "duty": "#059669",
                    "tkb": "#7C3AED", "ach": "#D97706",
                    "per": "#7C3AED", "mem": "#2563EB",
                    "lich": "#5B21B6", "qa": "#1D4ED8",
                },
            }
        else:
            return {
                "header_bg": "#0F172A", "header_fg": "#38BDF8",
                "header_clock_fg": "#F8FAFC", "header_status_fg": "#94A3B8",
                "header_switch_fg": "#60A5FA",
                "marquee_bg": "#1E293B", "marquee_fg": "#FDE047",
                "bg": "#F1F5F9", "sidebar_bg": "#0F172A",
                "sidebar_active": "#1E3A5F", "sidebar_fg": "#94A3B8",
                "sidebar_fg_act": "#38BDF8",
                "footer_bg": "#0F172A", "footer_fg": "white", "footer_sub_fg": "#94A3B8",
                "card_bg": "white", "card_border": "#CBD5E1",
                "text_primary": "#0F172A", "text_secondary": "#334155",
                "qa_bg": "#1D4ED8", "qa_btn": "#374151",
                "section_colors": {
                    "msg": "#991B1B", "duty": "#059669",
                    "tkb": "#7C3AED", "ach": "#D97706",
                    "per": "#7C3AED", "mem": "#2563EB",
                    "lich": "#6D28D9", "qa": "#1D4ED8",
                },
            }

    def get_card_colors(self):
        t = self.get_current_theme()
        b = self.get_base_colors()
        card    = t.get("card_bg",       b["card_bg"])       if t else b["card_bg"]
        txt_pri = t.get("text_primary",  b["text_primary"])  if t else b["text_primary"]
        txt_sec = t.get("text_secondary",b["text_secondary"]) if t else b["text_secondary"]
        return card, txt_pri, txt_sec

    def get_current_theme(self):
        now = datetime.now()
        m, d = now.month, now.day
        if m == 3 and 7 <= d <= 9:
            return {
                "name": "Quốc tế Phụ nữ 💐",
                "header_bg":  "#C65C69",
                "header_fg":  "#FFE5EC",
                "header_title": "💐 BẢNG TIN 10A1 💐",
                "marquee_bg": "#FB6F92",
                "marquee_fg": "#FFE5EC",
                "footer_bg":  "#C65C69",
                "footer_fg":  "#FFE5EC",
                "footer_sub_fg": "#FFC2D1",
                "header_clock_fg":  "#FFE5EC",
                "header_status_fg": "#FFC2D1",
                "header_switch_fg": "#FFB3C6",
                "bell_fg":   "#FFE5EC",
                "social_fg": "#FFC2D1",
                "bg":        "#FFE5EC",
                "card_bg":   "#FFFFFF",
                "card_border":"#FFC2D1",
                "text_primary":   "#C65C69",
                "text_secondary": "#FB6F92",
                "sidebar_bg":    "#C65C69",
                "sidebar_active":"#FB6F92",
                "sidebar_fg":    "#FFC2D1",
                "sidebar_fg_act":"#FFE5EC",
                "section_colors": {
                    "msg":  "#C65C69",
                    "duty": "#CE6F79",
                    "tkb":  "#FB6F92",
                    "ach":  "#C65C69",
                    "per":  "#CE6F79",
                    "mem":  "#FB6F92",
                    "lich": "#CE6F79",
                    "qa":   "#C65C69",
                },
                "qa_bg": "#C65C69", "qa_btn": "#FB6F92",
            }
        if m == 3 and 25 <= d <= 27:
            return {
                "name": "Ngày Thanh Niên 🌟",
                "header_bg": "#0F2A5E",
                "header_fg": "#FDE047",
                "header_title": "🌟 BẢNG TIN 10A1 🌟",
                "marquee_bg": "#0A1F4A",
                "marquee_fg": "#FDE047",
                "footer_bg":  "#0A1F4A",
                "footer_fg":  "#BFDBFE",
                "footer_sub_fg": "#60A5FA",
                "header_clock_fg":  "#FDE047",
                "header_status_fg": "#7DB3F5",
                "header_switch_fg": "#93C5FD",
                "bell_fg":   "#FDE047",
                "social_fg": "#93C5FD",
                "bg":        "#E8F0FE",
                "card_bg":   "#FFFFFF",
                "card_border":"#BFDBFE",
                "text_primary":   "#0F2A5E",
                "text_secondary": "#1E40AF",
                "sidebar_bg":    "#0A1F4A",
                "sidebar_active":"#0F2A5E",
                "sidebar_fg":    "#7DB3F5",
                "sidebar_fg_act":"#FDE047",
                "section_colors": {
                    "msg": "#0F2A5E", "duty": "#0A1F4A",
                    "tkb": "#1E3A8A", "ach": "#0F2A5E",
                    "per": "#0A1F4A", "mem": "#1E3A8A",
                    "lich": "#0F2A5E", "qa": "#1E3A8A",
                },
                "qa_bg": "#1E3A8A", "qa_btn": "#0F2A5E",
            }
        # 27/2 - Ngày Thầy Thuốc Việt Nam
        if m == 2 and 25 <= d <= 27:
            return {
                "name": "Ngày Thầy Thuốc Việt Nam 🏥",
                "header_bg":  "#B91C1C",
                "header_fg":  "#FFFFFF",
                "header_title": "🏥 BẢNG TIN 10A1 🏥",
                "marquee_bg": "#991B1B",
                "marquee_fg": "#FFFFFF",
                "footer_bg":  "#991B1B",
                "footer_fg":  "#FFFFFF",
                "footer_sub_fg": "#FCA5A5",
                "header_clock_fg":  "#FFFFFF",
                "header_status_fg": "#FCA5A5",
                "header_switch_fg": "#FCA5A5",
                "bell_fg":   "#FFFFFF",
                "social_fg": "#FCA5A5",
                "bg":        "#FFF1F2",
                "card_bg":   "#FFFFFF",
                "card_border":"#FECACA",
                "text_primary":   "#B91C1C",
                "text_secondary": "#DC2626",
                "sidebar_bg":    "#991B1B",
                "sidebar_active":"#B91C1C",
                "sidebar_fg":    "#FCA5A5",
                "sidebar_fg_act":"#FFFFFF",
                "section_colors": {
                    "msg": "#B91C1C", "duty": "#DC2626",
                    "tkb": "#B91C1C", "ach": "#DC2626",
                    "per": "#B91C1C", "mem": "#DC2626",
                    "lich": "#B91C1C", "qa": "#B91C1C",
                },
                "qa_bg": "#B91C1C", "qa_btn": "#991B1B",
            }
        # 27/7 - Ngày Thương Binh Liệt Sĩ
        if m == 7 and 25 <= d <= 27:
            return {
                "name": "Ngày Thương Binh Liệt Sĩ 🎖️",
                "header_bg":  "#3B4A2F",
                "header_fg":  "#D4E6A5",
                "header_title": "🎖️ BẢNG TIN 10A1 🎖️",
                "marquee_bg": "#2D3A22",
                "marquee_fg": "#D4E6A5",
                "footer_bg":  "#2D3A22",
                "footer_fg":  "#D4E6A5",
                "footer_sub_fg": "#8FAD5A",
                "header_clock_fg":  "#D4E6A5",
                "header_status_fg": "#8FAD5A",
                "header_switch_fg": "#A8C46A",
                "bell_fg":   "#D4E6A5",
                "social_fg": "#8FAD5A",
                "bg":        "#EEF3E7",
                "card_bg":   "#FFFFFF",
                "card_border":"#C5D9A0",
                "text_primary":   "#2D3A22",
                "text_secondary": "#3B4A2F",
                "sidebar_bg":    "#2D3A22",
                "sidebar_active":"#3B4A2F",
                "sidebar_fg":    "#8FAD5A",
                "sidebar_fg_act":"#D4E6A5",
                "section_colors": {
                    "msg": "#3B4A2F", "duty": "#2D3A22",
                    "tkb": "#4A5E38", "ach": "#3B4A2F",
                    "per": "#2D3A22", "mem": "#4A5E38",
                    "lich": "#3B4A2F", "qa": "#3B4A2F",
                },
                "qa_bg": "#3B4A2F", "qa_btn": "#2D3A22",
            }
        # 2/9 - Ngày Quốc Khánh
        if m == 9 and 1 <= d <= 3:
            return {
                "name": "Quốc Khánh 2/9 🇻🇳",
                "header_bg":  "#C8102E",
                "header_fg":  "#FFD700",
                "header_title": "🇻🇳 BẢNG TIN 10A1 🇻🇳",
                "marquee_bg": "#A50D25",
                "marquee_fg": "#FFD700",
                "footer_bg":  "#A50D25",
                "footer_fg":  "#FFD700",
                "footer_sub_fg": "#FFC107",
                "header_clock_fg":  "#FFD700",
                "header_status_fg": "#FFC107",
                "header_switch_fg": "#FFD700",
                "bell_fg":   "#FFD700",
                "social_fg": "#FFC107",
                "bg":        "#FFF8E1",
                "card_bg":   "#FFFFFF",
                "card_border":"#FFD700",
                "text_primary":   "#C8102E",
                "text_secondary": "#A50D25",
                "sidebar_bg":    "#A50D25",
                "sidebar_active":"#C8102E",
                "sidebar_fg":    "#FFC107",
                "sidebar_fg_act":"#FFD700",
                "section_colors": {
                    "msg": "#C8102E", "duty": "#A50D25",
                    "tkb": "#C8102E", "ach": "#A50D25",
                    "per": "#C8102E", "mem": "#A50D25",
                    "lich": "#C8102E", "qa": "#C8102E",
                },
                "qa_bg": "#C8102E", "qa_btn": "#A50D25",
            }
        return None

    def apply_theme(self):
        try: self._apply_theme_inner()
        except Exception: import traceback; traceback.print_exc()

    def _apply_theme_inner(self):
        t    = self.get_current_theme()
        base = self.get_base_colors()
        src  = t if t else base

        hbg = src["header_bg"]; hfg = src["header_fg"]
        mbg = src["marquee_bg"]; mfg = src["marquee_fg"]
        fbg = src["footer_bg"];  bg  = src["bg"]
        sbg = src.get("sidebar_bg", base["sidebar_bg"])
        sact= src.get("sidebar_active", base["sidebar_active"])
        sfg = src.get("sidebar_fg", base["sidebar_fg"])
        sfga= src.get("sidebar_fg_act", base["sidebar_fg_act"])
        sc  = src["section_colors"]

        card_bg  = src.get("card_bg",       base["card_bg"])
        card_brd = src.get("card_border",   base["card_border"])
        text_pri = src.get("text_primary",  base["text_primary"])
        text_sec = src.get("text_secondary",base["text_secondary"])
        clock_fg   = src.get("header_clock_fg",  "#F8FAFC")
        status_fg  = src.get("header_status_fg", "#94A3B8")
        switch_fg  = src.get("header_switch_fg", "#60A5FA")
        footer_fg  = src.get("footer_fg", "white")
        footer_sub = src.get("footer_sub_fg", "#94A3B8")

        # Header
        self.header_frame.config(bg=hbg)
        self.lbl_title.config(bg=hbg, fg=hfg,
                              text=t["header_title"] if t else "✨ BẢNG TIN 10A1")
        for w in [self.right_header, self.top_right, self.clock_container,
                  self.bell_frame, self.status_frame]:
            w.config(bg=hbg)
        self.bell_lbl.config(bg=hbg, fg=src.get("bell_fg", "#FBBF24"))
        if t:
            self.dark_toggle_lbl.config(fg=hbg, bg=hbg, cursor="")
        else:
            icon = "☀️" if self.dark_mode else "🌙"
            self.dark_toggle_lbl.config(fg="white", bg=hbg, cursor="hand2", text=icon)
        self.badge_canvas.config(bg=hbg)
        self.badge_canvas.itemconfig(self.badge_circle, outline=hbg)
        self.lbl_clock.config(bg=hbg, fg=clock_fg)
        self.status_lbl.config(bg=hbg, fg=status_fg)
        self.switch_lbl.config(bg=hbg, fg=switch_fg)
        # Pin icon & weather — đồng bộ màu header
        pin_fg = src.get("bell_fg", "#FCD34D")   # dùng cùng màu accent với chuông
        self.pin_icon_lbl.config(bg=hbg, fg=pin_fg)
        self.weather_lbl.config(bg=hbg, fg=clock_fg)
        # Force toàn bộ header frame
        self.root.after(50, lambda: self._force_header_bg(hbg))
        self.root.after(80, lambda: [
            self.weather_lbl.config(bg=hbg, fg=clock_fg),
            self.pin_icon_lbl.config(bg=hbg, fg=pin_fg)
        ] if self.weather_lbl.winfo_exists() else None)

        # Sidebar
        self.sidebar.config(bg=sbg)
        self.sidebar_logo_frame.config(bg=sbg)
        self.sidebar_logo_lbl.config(bg=sbg, fg=sfga)
        self.sidebar_sub_lbl.config(bg=sbg, fg=sfg)
        self.sidebar_divider.config(bg=sact)
        self.sidebar_sep.config(bg=sact)
        self.sidebar_bottom.config(bg=sbg)
        self.sidebar_role_lbl.config(bg=sbg, fg=sfg)

        for key, (icon_lbl, text_lbl, btn_frame) in self._sidebar_btns.items():
            is_active = (key == self.active_page)
            fr_bg = sact if is_active else sbg
            fg_c  = sfga if is_active else sfg
            btn_frame.config(bg=fr_bg)
            icon_lbl.config(bg=fr_bg, fg=fg_c)
            text_lbl.config(bg=fr_bg, fg=fg_c)

        # Marquee
        self.marquee_frame.config(bg=mbg)
        self.marquee_canvas.config(bg=mbg)
        mq_font = getattr(self, "_marquee_font", ("Segoe UI Emoji", 13, "bold"))
        for obj in self.text_objects:
            self.marquee_canvas.itemconfig(obj, fill=mfg, font=mq_font)

        # Content area
        self.root.config(bg=bg)
        self.content_wrapper.config(bg=bg)
        self.scroll_canvas.config(bg=bg)
        self.pages_container.config(bg=bg)
        for page_key, frame in self._page_frames.items():
            frame.config(bg=bg)
        # Tiêu đề trang
        for pg_key, lbl in self._page_title_labels.items():
            lbl.config(bg=bg, fg=text_pri)

        # Section headers màu
        section_map = {
            "tb":  (self.h_msg,  self.lbl_h_msg,  "msg"),
            "tn":  (self.h_duty, self.lbl_h_duty,  "duty"),
            "tt":  (self.h_achievements, self.lbl_h_achievements, "ach"),
            "cn":  (self.h_personal, self.lbl_h_personal, "per"),
            "kn":  (self.h_memories, self.lbl_h_memories,  "mem"),
        }
        if hasattr(self, "cal_h_frame"):
            cal_clr = sc.get("lich", "#6D28D9")
            self.cal_h_frame.config(bg=cal_clr)
            self.cal_h_lbl.config(bg=cal_clr)
            is_admin = self.role == "admin"
            self.cal_btn_add.config(bg=cal_clr, fg="white" if is_admin else cal_clr)
            # Refresh calendar nav + grid with new theme colors
            self.root.after(0, self._cal_apply_theme_colors)
        for pg, (hf, lbl, sc_key) in section_map.items():
            clr = sc.get(sc_key, "#334155")
            hf.config(bg=clr)
            lbl.config(bg=clr)

        tkb_clr = sc.get("tkb", "#7C3AED")
        self.lbl_h_tkb.config(bg=tkb_clr, fg="white")

        # Nút ➕ đổi màu theo section header (ẩn = bg section, hiện = white)
        add_btn_map = [
            (self.btn_add_msg,      sc.get("msg", "#991B1B")),
            (self.btn_add_duty,     sc.get("duty", "#059669")),
            (self.btn_add_personal, sc.get("per", "#7C3AED")),
        ]
        for btn, clr in add_btn_map:
            is_admin = self.role == "admin"
            btn.config(bg=clr, fg="white" if is_admin else clr)
        for k_sl, sc_key in [("achievements", "ach"), ("memories", "mem")]:
            ui = self.slider_ui.get(k_sl, {})
            clr = sc.get(sc_key, "#D97706")
            btn_add = ui.get("btn_add")
            if btn_add:
                is_admin = self.role == "admin"
                btn_add.config(bg=clr, fg="white" if is_admin else clr)

        # Cards
        brd = src.get("card_border", "#334155" if self.dark_mode else "#E2E8F0")
        cal_boxes = [self.box_msg, self.f_duty, self.f_tkb,
                      self.box_achievements, self.box_personal, self.box_memories]
        if hasattr(self, "cal_box"):      cal_boxes.append(self.cal_box)
        if hasattr(self, "qa_box"):       cal_boxes.append(self.qa_box)
        if hasattr(self, "settings_box"): cal_boxes.append(self.settings_box)
        for w in cal_boxes:
            w.config(bg=card_bg, highlightbackground=brd)

        # Force inner bg cho calendar nav + grid
        if hasattr(self, "cal_nav_frame"):
            self._force_bg(self.cal_nav_frame, card_bg)
        if hasattr(self, "cal_grid_frame"):
            self._force_bg(self.cal_grid_frame, card_bg)

        # Cập nhật giao diện Q&A (thay thế phần cũ)
        if hasattr(self, 'qa_box'):
            self._update_qa_theme()

        # Cập nhật màu cho trang Settings nếu đang hiển thị
        if self.active_page == "settings":
            self._update_settings_theme()

        self.msg_container.config(bg=card_bg)
        self.duty_container.config(bg=card_bg)
        self.personal_container.config(bg=card_bg)
        self.lbl_tkb.config(bg=card_bg)

        # Re-render các card list ngay lập tức để cập nhật màu dark/light mode
        d_msg      = self.last_data.get("list_msg", {})
        d_duty     = self.last_data.get("list_duty", {})
        d_personal = self.last_data.get("list_personal", {})
        if d_msg:
            self.root.after(0, lambda: self.render_list(d_msg, self.msg_container, "list_msg"))
        if d_duty:
            self.root.after(0, lambda: self.render_list(d_duty, self.duty_container, "list_duty"))
        if d_personal:
            self.root.after(0, lambda: self.render_personal_achievements(d_personal))
        # Force bg cho container phòng khi chưa có data
        self._force_bg(self.msg_container, card_bg)
        self._force_bg(self.duty_container, card_bg)
        self._force_bg(self.personal_container, card_bg)

        # Calendar: re-render với màu theme mới
        if hasattr(self, "cal_grid_frame"):
            self.root.after(0, self._cal_apply_theme_colors)

        # Search frame
        self.search_frame.config(bg=bg)
        self.lbl_search.config(bg=bg, fg=text_pri)
        self.search_entry.config(bg=card_bg, fg=text_pri, insertbackground=text_pri)

        for k in ["achievements", "memories"]:
            ui = self.slider_ui.get(k, {})
            if ui.get("img_area"):
                ui["img_area"].config(bg=card_bg)
                ui["lbl_img"].config(bg=card_bg)
            if ui.get("btn_prev"):
                ui["btn_prev"].config(bg=card_bg, fg=text_sec)
                ui["btn_next"].config(bg=card_bg, fg=text_sec)
            if ui.get("desc_area"):
                ui["desc_area"].config(bg=card_bg)
                ui["lbl_desc"].config(bg=card_bg, fg=text_sec)
            # btn_edit / btn_del: ẩn = bg card, hiện (admin) = màu riêng
            is_admin = self.role == "admin"
            if ui.get("btn_edit"):
                ui["btn_edit"].config(bg=card_bg, fg="#3B82F6" if is_admin else card_bg)
            if ui.get("btn_del"):
                ui["btn_del"].config(bg=card_bg, fg="#EF4444" if is_admin else card_bg)
            if ui.get("desc_area"):
                for child in ui["desc_area"].winfo_children():
                    if isinstance(child, __import__('tkinter').Frame):
                        child.config(bg=card_bg)

        # Footer
        self.footer.config(bg=fbg)
        self.footer_left.config(bg=fbg)
        self.footer_right.config(bg=fbg)
        self.lbl_contact.config(bg=fbg, fg=footer_fg)
        self.lbl_madeby.config(bg=fbg, fg=footer_sub)
        social_fg = src.get("social_fg", "#38BDF8")
        for lbl in self.social_labels.values():
            lbl.config(bg=fbg, fg=social_fg)

        # Theme banner
        if t and t.get("name"):
            self._show_theme_banner(t["name"])

    def _show_theme_banner(self, name):
        if hasattr(self, '_theme_banner') and self._theme_banner.winfo_exists():
            return
        banner = tk.Label(self.root, text=f"🎉 Chủ đề: {name}", bg="#FDE047",
                          fg="#1E293B", font=("Segoe UI", 13, "bold"), padx=20, pady=8,
                          relief="flat", bd=0)
        banner.place(relx=0.5, rely=0.0, anchor="n", y=82)
        self._theme_banner = banner
        self.root.after(4000, lambda: banner.destroy() if banner.winfo_exists() else None)

    # ══════════════════════════════════════════════════════
    #  BUILD UI
    # ══════════════════════════════════════════════════════
    def setup_ui(self):
        # ── HEADER ────────────────────────────────────────
        header = tk.Frame(self.root, bg="#0F172A", height=64)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)
        self.header_frame = header

        self.lbl_title = tk.Label(header, text="✨ BẢNG TIN 10A1",
                                  font=("Segoe UI", 20, "bold"), fg="#38BDF8", bg="#0F172A")
        self.lbl_title.pack(side="left", padx=24)

        self.dark_toggle_lbl = tk.Label(header, text="🌙", font=("Segoe UI", 16),
                                        bg="#0F172A", cursor="hand2")
        self.dark_toggle_lbl.pack(side="left", padx=(0, 8))
        self.dark_toggle_lbl.bind("<Button-1>", lambda e: self.toggle_dark_mode())

        right_header = tk.Frame(header, bg="#0F172A")
        right_header.pack(side="right", padx=24)
        self.right_header = right_header

        top_right = tk.Frame(right_header, bg="#0F172A")
        top_right.pack(side="top", anchor="e")
        self.top_right = top_right

        clock_container = tk.Frame(top_right, bg="#0F172A")
        clock_container.pack(side="top", anchor="e")
        self.clock_container = clock_container

        bell_frame = tk.Frame(clock_container, bg="#0F172A")
        bell_frame.pack(side="left", padx=(0, 8))
        self.bell_frame = bell_frame

        self.bell_lbl = tk.Label(bell_frame, text="🔔", font=("Segoe UI", 18),
                                 fg="#FBBF24", bg="#0F172A", cursor="hand2")
        self.bell_lbl.pack(side="left")
        self.bell_lbl.bind("<Button-1>", self.toggle_notifications)

        self.badge_canvas = tk.Canvas(bell_frame, width=26, height=26,
                                      bg="#0F172A", highlightthickness=0)
        self.badge_circle = self.badge_canvas.create_oval(2, 2, 24, 24, fill="#EF4444",
                                                           outline="#0F172A", width=2)
        self.badge_text = self.badge_canvas.create_text(13, 13, text="",
                                                         fill="white",
                                                         font=("Segoe UI", 8, "bold"))

        self.lbl_clock = tk.Label(clock_container, text="", font=("Segoe UI", 12, "bold"),
                                  fg="#F8FAFC", bg="#0F172A")
        self.lbl_clock.pack(side="left")

        # ── WIDGET THỜI TIẾT ─────────────────────────────
        self.weather_lbl = tk.Label(clock_container, text="🌤 --°C",
                                    font=("Segoe UI", 11), fg="#7DD3FC", bg="#0F172A",
                                    cursor="hand2")
        self.weather_lbl.pack(side="left", padx=(14, 0))
        self.weather_lbl.bind("<Button-1>", lambda e: self.show_weather_detail())

        status_frame = tk.Frame(top_right, bg="#0F172A")
        status_frame.pack(side="top", pady=(2, 0), anchor="e")
        self.status_frame = status_frame

        self.status_lbl = tk.Label(status_frame, text="CHẾ ĐỘ: HỌC SINH",
                                   font=("Segoe UI", 9, "bold"), fg="#94A3B8", bg="#0F172A")
        self.status_lbl.pack(side="left")

        self.switch_lbl = tk.Label(status_frame, text="↔ Đổi chế độ",
                                   font=("Segoe UI", 9, "underline"),
                                   fg="#60A5FA", bg="#0F172A", cursor="hand2")
        self.switch_lbl.pack(side="left", padx=(12, 0))
        self.switch_lbl.bind("<Button-1>", lambda e: self.switch_mode())

        # ── NÚT GHIM NHANH ──────────────────────────────
        self.pin_icon_lbl = tk.Label(status_frame, text="📌",
                                     font=("Segoe UI", 13), fg="#FCD34D",
                                     bg=HEADER_BG, cursor="hand2")
        self.pin_icon_lbl.pack(side="left", padx=(14, 0))
        self.pin_icon_lbl.bind("<Button-1>", lambda e: self.show_pinned_popup())

        # ── MARQUEE ───────────────────────────────────────
        self.marquee_frame = tk.Frame(self.root, bg="#1E293B", height=40)
        self.marquee_frame.pack(fill="x")
        self.marquee_frame.pack_propagate(False)
        self.marquee_canvas = tk.Canvas(self.marquee_frame, bg="#1E293B", highlightthickness=0)
        self.marquee_canvas.pack(fill="both", expand=True)
        self.marquee_canvas.bind("<Button-1>",
            lambda e: self.show_edit_overlay("link_tt", "CẬP NHẬT TUYÊN TRUYỀN",
                                             is_single_line=True))

        # ── BODY (sidebar + content) ──────────────────────
        body = tk.Frame(self.root, bg=CONTENT_BG)
        body.pack(fill="both", expand=True, pady=(0, 50))

        # SIDEBAR
        self.sidebar = tk.Frame(body, bg=SB_BG, width=SIDEBAR_W)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self._build_sidebar()

        # CONTENT AREA
        self.content_wrapper = tk.Frame(body, bg=CONTENT_BG)
        self.content_wrapper.pack(side="left", fill="both", expand=True)
        self._build_content_area()

        # ── FOOTER ────────────────────────────────────────
        self.footer = tk.Frame(self.root, bg="#0F172A", height=50)
        self.footer.place(relx=0, rely=1, anchor="sw", relwidth=1)

        left = tk.Frame(self.footer, bg="#0F172A")
        left.pack(side="left", padx=30, pady=8)
        self.footer_left = left
        self.lbl_contact = tk.Label(left, text=self.footer_data["contact"],
                                    fg="white", bg="#0F172A", font=("Segoe UI", 11, "bold"))
        self.lbl_contact.pack(side="left", padx=(0, 15))

        socials = [
            ("fb",            self.footer_data["fb"],             "📘"),
            ("tiktok_profile",self.footer_data["tiktok_profile"], "🎵"),
            ("tiktok_live",   self.footer_data["tiktok_live"],    "📹"),
        ]
        self.social_labels = {}
        for key, url, emoji in socials:
            lbl = tk.Label(left, text=emoji, fg="#38BDF8", bg="#0F172A",
                           font=("Segoe UI", 18), cursor="hand2")
            lbl.pack(side="left", padx=12)
            lbl.bind("<Button-1>", lambda e, u=url: webbrowser.open(u) if u else None)
            self.social_labels[key] = lbl

        right = tk.Frame(self.footer, bg="#0F172A")
        right.pack(side="right", padx=30, pady=8)
        self.footer_right = right
        self.lbl_madeby = tk.Label(right, text=self.footer_data["madeby"],
                                   fg="#94A3B8", bg="#0F172A",
                                   font=("Segoe UI", 10, "italic"))
        self.lbl_madeby.pack(anchor="e")
        self.footer.bind("<Button-3>", self.edit_footer)

        # Hiện trang đầu tiên
        self.show_page("tb")

    # ── BUILD SIDEBAR ──────────────────────────────────────
    def _build_sidebar(self):
        # Logo area (placeholder để giữ tương thích apply_theme)
        logo_frame = tk.Frame(self.sidebar, bg=SB_BG, pady=0)
        logo_frame.pack(fill="x")
        self.sidebar_logo_frame = logo_frame
        self.sidebar_logo_lbl = tk.Label(logo_frame, text="", font=("Segoe UI", 1),
                                          fg=ACCENT, bg=SB_BG)
        self.sidebar_logo_lbl.pack()
        self.sidebar_sub_lbl = tk.Label(logo_frame, text="", font=("Segoe UI", 1),
                                         fg=SB_FG, bg=SB_BG)
        self.sidebar_sub_lbl.pack()

        # Divider mỏng trên cùng sidebar
        divider = tk.Frame(self.sidebar, bg=SB_ACTIVE, height=1)
        divider.pack(fill="x", padx=0, pady=(10, 6))
        self.sidebar_divider = divider

        # Nav buttons — padding thoáng hơn, bo góc nhẹ
        for nav_key, nav_label, page_key in NAV_ITEMS:
            btn_frame = tk.Frame(self.sidebar, bg=SB_BG, cursor="hand2")
            btn_frame.pack(fill="x", pady=1, padx=8)

            icon_lbl = tk.Label(btn_frame, text=nav_key, font=("Segoe UI", 14),
                                bg=SB_BG, fg=SB_FG, width=3, anchor="center")
            icon_lbl.pack(side="left", padx=(6, 2), pady=11)

            text_lbl = tk.Label(btn_frame, text=nav_label, font=("Segoe UI", 11, "bold"),
                                bg=SB_BG, fg=SB_FG, anchor="w")
            text_lbl.pack(side="left", fill="x", expand=True, pady=11)

            self._sidebar_btns[page_key] = (icon_lbl, text_lbl, btn_frame)

            for w in [btn_frame, icon_lbl, text_lbl]:
                w.bind("<Button-1>", lambda e, k=page_key: self.show_page(k))
                w.bind("<Enter>",    lambda e, k=page_key: self._on_nav_hover(k, True))
                w.bind("<Leave>",    lambda e, k=page_key: self._on_nav_hover(k, False))

        # Bottom: role indicator
        bottom = tk.Frame(self.sidebar, bg=SB_BG)
        bottom.pack(side="bottom", fill="x", padx=16, pady=14)
        self.sidebar_bottom = bottom

        sep = tk.Frame(self.sidebar, bg=SB_ACTIVE, height=1)
        sep.pack(side="bottom", fill="x")
        self.sidebar_sep = sep

        self.sidebar_role_lbl = tk.Label(bottom, text="👤 Học Sinh",
                                          font=("Segoe UI", 10), fg=SB_FG, bg=SB_BG)
        self.sidebar_role_lbl.pack(anchor="w")

    def _on_nav_hover(self, page_key, entering):
        if page_key == self.active_page: return
        t    = self.get_current_theme()
        base = self.get_base_colors()
        src  = t if t else base
        sbg  = src.get("sidebar_bg",    base["sidebar_bg"])
        sact = src.get("sidebar_active",base["sidebar_active"])
        sfg  = src.get("sidebar_fg",    base["sidebar_fg"])

        icon_lbl, text_lbl, btn_frame = self._sidebar_btns[page_key]
        bg = sact if entering else sbg
        btn_frame.config(bg=bg)
        icon_lbl.config(bg=bg, fg=sfg)
        text_lbl.config(bg=bg, fg=sfg)

    # ── BUILD CONTENT AREA ─────────────────────────────────
    def _build_content_area(self):
        # Canvas + scrollbar cho toàn bộ content
        canvas = tk.Canvas(self.content_wrapper, bg=CONTENT_BG, highlightthickness=0)
        sb = ttk.Scrollbar(self.content_wrapper, orient="vertical", command=canvas.yview)
        self.scroll_canvas = canvas

        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        canvas.bind_all("<MouseWheel>", self.on_mousewheel)

        # Inner frame chứa tất cả page
        self.pages_container = tk.Frame(canvas, bg=CONTENT_BG)
        self._canvas_window = canvas.create_window(
            (0, 0), window=self.pages_container, anchor="nw"
        )
        self.pages_container.bind("<Configure>", self.on_tab_configure)
        canvas.bind("<Configure>", self._on_canvas_resize)

        self._build_all_pages()

    def _on_canvas_resize(self, event):
        self.scroll_canvas.itemconfig(self._canvas_window, width=event.width)

    def _build_all_pages(self):
        """Tạo trước tất cả page, ẩn hết, chỉ hiện page active"""
        pc = self.pages_container

        # ── PAGE: THÔNG BÁO ──────────────────────────────
        p_tb = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["tb"] = p_tb
        self._build_page_thoongbao(p_tb)

        # ── PAGE: TRỰC NHẬT ──────────────────────────────
        p_tn = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["tn"] = p_tn
        self._build_page_trucnhat(p_tn)

        # ── PAGE: THỜI KHÓA BIỂU ─────────────────────────
        p_tkb = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["tkb"] = p_tkb
        self._build_page_tkb(p_tkb)

        # ── PAGE: THÀNH TÍCH ─────────────────────────────
        p_tt = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["tt"] = p_tt
        self._build_page_thanhtich(p_tt)

        # ── PAGE: CÁ NHÂN ────────────────────────────────
        p_cn = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["cn"] = p_cn
        self._build_page_canhan(p_cn)

        # ── PAGE: KỶ NIỆM ────────────────────────────────
        p_kn = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["kn"] = p_kn
        self._build_page_kyNiem(p_kn)

        # ── PAGE: LỊCH ──────────────────────────────────────
        p_lich = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["lich"] = p_lich
        self._build_page_lich(p_lich)

        # ── PAGE: HỎI ĐÁP Q&A ────────────────────────────
        p_qa = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["qa"] = p_qa
        self._build_page_qa(p_qa)

        # ── PAGE: CÀI ĐẶT ────────────────────────────────
        p_settings = tk.Frame(pc, bg=CONTENT_BG)
        self._page_frames["settings"] = p_settings
        self._build_page_settings(p_settings)

    # ─── Từng trang ────────────────────────────────────────
    def _build_page_thoongbao(self, parent):
        self._page_title(parent, "📢 Thông Báo Mới")

        # ── KHU VỰC GHIM NHANH (đầu trang) ─────────────
        pinned_frame = tk.Frame(parent, bg=self.get_card_colors()[0],
                                highlightbackground="#D97706", highlightthickness=0)
        self.pinned_section_frame = pinned_frame
        # Không pack ngay — _render_pinned_section sẽ tự pack khi có ghim
        box_msg = tk.Frame(parent, bg=self.get_card_colors()[0], highlightbackground=CARD_BORDER,
                           highlightthickness=1)
        box_msg.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.box_msg = box_msg

        h_msg = tk.Frame(box_msg, bg="#991B1B", pady=12)
        h_msg.pack(fill="x")
        self.h_msg = h_msg

        self.lbl_h_msg = tk.Label(h_msg, text="📢 THÔNG BÁO MỚI",
                                  bg="#991B1B", fg="white", font=("Segoe UI", 13, "bold"))
        self.lbl_h_msg.pack(side="left", padx=20)

        self.btn_add_msg = tk.Label(h_msg, text=" ➕ ", bg="#991B1B", fg="#991B1B",
                                    font=("bold", 18))
        self.btn_add_msg.pack(side="right", padx=20)
        self.btn_add_msg.bind("<Button-1>",
            lambda e: self.show_add_item_window("list_msg", "THÊM THÔNG BÁO", has_body=True))

        self.msg_container = tk.Frame(box_msg, bg=self.get_card_colors()[0], padx=15, pady=15)
        self.msg_container.pack(fill="both", expand=True)

    def _build_page_trucnhat(self, parent):
        self._page_title(parent, "📅 Lịch Trực Nhật")
        f_duty = tk.Frame(parent, bg=self.get_card_colors()[0], highlightbackground=CARD_BORDER,
                          highlightthickness=1)
        f_duty.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.f_duty = f_duty

        h_duty = tk.Frame(f_duty, bg="#059669", pady=10)
        h_duty.pack(fill="x")
        self.h_duty = h_duty

        self.lbl_h_duty = tk.Label(h_duty, text="📅 LỊCH TRỰC NHẬT",
                                   bg="#059669", fg="white", font=("bold", 11))
        self.lbl_h_duty.pack(side="left", padx=20)

        self.btn_add_duty = tk.Label(h_duty, text=" ➕ ", bg="#059669", fg="#059669",
                                     font=("bold", 14))
        self.btn_add_duty.pack(side="right", padx=20)
        self.btn_add_duty.bind("<Button-1>",
            lambda e: self.show_add_item_window("list_duty", "THÊM LỊCH TRỰC NHẬT", has_body=True))

        self.duty_container = tk.Frame(f_duty, bg=self.get_card_colors()[0], padx=10, pady=10)
        self.duty_container.pack(fill="both", expand=True)

    def _build_page_tkb(self, parent):
        self._page_title(parent, "🕒 Thời Khóa Biểu")
        f_tkb = tk.Frame(parent, bg=self.get_card_colors()[0], highlightbackground=CARD_BORDER,
                         highlightthickness=1)
        f_tkb.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.f_tkb = f_tkb

        self.lbl_h_tkb = tk.Label(f_tkb, text="🕒 THỜI KHÓA BIỂU",
                                  bg="#7C3AED", fg="white", font=("bold", 11), pady=10)
        self.lbl_h_tkb.pack(fill="x")

        self.lbl_tkb = tk.Label(f_tkb, bg=self.get_card_colors()[0], text="Đang tải...")
        self.lbl_tkb.pack(fill="both", expand=True)
        self.lbl_tkb.bind("<Button-1>",
            lambda e: self.show_edit_overlay("link_tkb", "LINK ẢNH TKB", is_single_line=True))

    def _build_page_thanhtich(self, parent):
        self._page_title(parent, "🏆 Thành Tích Lớp")
        box_achievements = tk.Frame(parent, bg=self.get_card_colors()[0], highlightbackground=CARD_BORDER,
                                    highlightthickness=1)
        box_achievements.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.box_achievements = box_achievements
        self.create_slider_ui(box_achievements, "achievements",
                               "🏆 THÀNH TÍCH LỚP 10A1 ĐẠT ĐƯỢC", "#D97706",
                               "list_achievements")

    def _build_page_canhan(self, parent):
        self._page_title(parent, "🏅 Thành Tích Cá Nhân")
        box_personal = tk.Frame(parent, bg=self.get_card_colors()[0], highlightbackground=CARD_BORDER,
                                highlightthickness=1)
        box_personal.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.box_personal = box_personal
        self.create_personal_achievements_ui(box_personal)

    def _build_page_kyNiem(self, parent):
        self._page_title(parent, "📸 Kỷ Niệm 10A1")

        search_frame = tk.Frame(parent, bg=CONTENT_BG)
        search_frame.pack(fill="x", padx=24, pady=(0, 8))
        self.search_frame = search_frame

        self.lbl_search = tk.Label(search_frame, text="🔍 Tìm theo mô tả:",
                                   bg=CONTENT_BG, font=("Segoe UI", 11))
        self.lbl_search.pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(search_frame, textvariable=self.search_var,
                                     font=("Segoe UI", 12), width=50)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=10)
        self.search_entry.bind("<KeyRelease>", lambda e: self.filter_memories())

        box_memories = tk.Frame(parent, bg=self.get_card_colors()[0], highlightbackground=CARD_BORDER,
                                highlightthickness=1)
        box_memories.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.box_memories = box_memories
        self.create_slider_ui(box_memories, "memories", "📸 KỶ NIỆM 10A1",
                               "#2563EB", "list_memories")

    def _page_title(self, parent, text):
        """Tiêu đề đầu trang nội dung"""
        lbl = tk.Label(parent, text=text, font=("Segoe UI", 18, "bold"),
                       fg="#1E293B", bg=CONTENT_BG, anchor="w")
        lbl.pack(fill="x", padx=24, pady=(20, 12))
        # Lưu ref theo page key (dựa theo text)
        key_map = {
            "📢 Thông Báo Mới": "tb", "📅 Lịch Trực Nhật": "tn",
            "🕒 Thời Khóa Biểu": "tkb", "🏆 Thành Tích Lớp": "tt",
            "🏅 Thành Tích Cá Nhân": "cn", "📸 Kỷ Niệm 10A1": "kn",
            "🗓 Lịch Sự Kiện": "lich", "❓ Hỏi Đáp Q&A": "qa",
            "🔠 Cài Đặt Hiển Thị": "settings",
        }
        if text in key_map:
            self._page_title_labels[key_map[text]] = lbl

    # ── ĐIỀU HƯỚNG ─────────────────────────────────────────
    def show_page(self, page_key):
        # Ẩn tất cả trang
        for k, f in self._page_frames.items():
            f.pack_forget()

        # Hiện trang chọn
        self._page_frames[page_key].pack(fill="both", expand=True)
        self.active_page = page_key

        # Reset scroll lên đầu
        self.scroll_canvas.yview_moveto(0)

        # Cập nhật sidebar highlight
        t    = self.get_current_theme()
        base = self.get_base_colors()
        src  = t if t else base
        sbg  = src.get("sidebar_bg",    base["sidebar_bg"])
        sact = src.get("sidebar_active",base["sidebar_active"])
        sfg  = src.get("sidebar_fg",    base["sidebar_fg"])
        sfga = src.get("sidebar_fg_act",base["sidebar_fg_act"])

        for k, (icon_lbl, text_lbl, btn_frame) in self._sidebar_btns.items():
            is_active = (k == page_key)
            bg_c = sact if is_active else sbg
            fg_c = sfga if is_active else sfg
            btn_frame.config(bg=bg_c)
            icon_lbl.config(bg=bg_c, fg=fg_c)
            text_lbl.config(bg=bg_c, fg=fg_c)

    # ══════════════════════════════════════════════════════
    #  SCROLL / CANVAS
    # ══════════════════════════════════════════════════════
    def on_tab_configure(self, event=None):
        if self.scroll_debounce_id:
            self.root.after_cancel(self.scroll_debounce_id)
        self.scroll_debounce_id = self.root.after(30, self._update_scrollregion)

    def _update_scrollregion(self):
        was_at_bottom = self.scroll_canvas.yview()[1] >= 0.98
        self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox("all"))
        if was_at_bottom:
            self.scroll_canvas.yview_moveto(1.0)
        self.scroll_debounce_id = None

    def on_mousewheel(self, event):
        if self.scroll_debounce_id:
            self.root.after_cancel(self.scroll_debounce_id)
        self.scroll_debounce_id = self.root.after(80, lambda: self._apply_scroll(event))

    def _apply_scroll(self, event):
        self.scroll_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.scroll_debounce_id = None

    # ══════════════════════════════════════════════════════
    #  MARQUEE
    # ══════════════════════════════════════════════════════
    def get_special_day_marquee(self):
        """Trả về text marquee đặc biệt nếu hôm nay là ngày lễ, else None."""
        now = datetime.now()
        m, d = now.month, now.day
        SPECIAL_DAYS = [
            # (tháng, ngày_bắt_đầu, ngày_kết_thúc, icon, tên ngày)
            (1,  1,  2,  "🎆", "Tết Dương Lịch", "01/01"),
            (2, 14, 14,  "💝", "Valentine", "14/02"),
            (2, 25, 27,  "🏥", "Ngày Thầy Thuốc Việt Nam", "27/02"),
            (3,  7,  9,  "💐", "Quốc Tế Phụ Nữ", "08/03"),
            (3, 25, 27,  "🌟", "Ngày Thành Lập Đoàn TNCS HCM", "26/03"),
            (4, 30, 30,  "🎉", "Giải Phóng Miền Nam", "30/04"),
            (5,  1,  1,  "✊", "Quốc Tế Lao Động", "01/05"),
            (5, 19, 19,  "🌸", "Ngày Sinh Chủ Tịch Hồ Chí Minh", "19/05"),
            (6,  1,  1,  "🧒", "Ngày Quốc Tế Thiếu Nhi", "01/06"),
            (6, 28, 28,  "🏳️‍🌈", "Ngày Gia Đình Việt Nam", "28/06"),
            (7, 25, 27,  "🎖️", "Ngày Thương Binh Liệt Sĩ", "27/07"),
            (9,  1,  3,  "🇻🇳", "Quốc Khánh", "02/09"),
            (10, 20, 20, "🌹", "Ngày Phụ Nữ Việt Nam", "20/10"),
            (11, 19, 20, "📚", "Ngày Nhà Giáo Việt Nam", "20/11"),
            (12, 22, 22, "⭐", "Ngày Thành Lập QĐND Việt Nam", "22/12"),
            (12, 24, 26, "🎄", "Giáng Sinh", "25/12"),
        ]
        for (sm, sd, ed, icon, name, date_str) in SPECIAL_DAYS:
            if m == sm and sd <= d <= ed:
                return f"  {icon}  Chúc mừng {name} {date_str}  {icon}  "
        return None

    def init_marquee_objects(self):
        self._marquee_active = False
        for obj in self.text_objects:
            self.marquee_canvas.delete(obj)
        self.text_objects = []

        # Nếu hôm nay là ngày đặc biệt → thay text marquee
        special = self.get_special_day_marquee()
        display_text = special if special else (self.marquee_text or "  ✨ 10A1 — We Are One!  ")

        import sys
        if sys.platform == "win32":
            marquee_font = ("Segoe UI Emoji", 13, "bold")
        else:
            marquee_font = ("Segoe UI", 13, "bold")

        temp = self.marquee_canvas.create_text(0, -100, text=display_text,
                                               font=marquee_font)
        bbox = self.marquee_canvas.bbox(temp)
        text_width = (bbox[2] - bbox[0]) if bbox else 300
        self.marquee_canvas.delete(temp)
        screen_w = self.root.winfo_screenwidth()
        num_copies = (screen_w // (text_width + self.gap)) + 2
        t = self.get_current_theme()
        base = self.get_base_colors()
        mfg = (t if t else base)["marquee_fg"]
        for i in range(num_copies):
            start_x = i * (text_width + self.gap)
            obj = self.marquee_canvas.create_text(
                start_x, 20, text=display_text,
                fill=mfg, font=marquee_font, anchor="w")
            self.text_objects.append(obj)
        self._marquee_font = marquee_font
        self._marquee_active = True
        self.root.after(40, self.scroll_marquee)

    def scroll_marquee(self):
        if not getattr(self, "_marquee_active", True):
            return
        speed = 1.5
        if self.text_objects:
            for obj in self.text_objects:
                self.marquee_canvas.move(obj, -speed, 0)
            first_obj = self.text_objects[0]
            pos = self.marquee_canvas.bbox(first_obj)
            if pos and pos[2] < 0:
                last_pos = self.marquee_canvas.bbox(self.text_objects[-1])
                self.marquee_canvas.coords(first_obj, last_pos[2] + self.gap, 20)
                self.text_objects.append(self.text_objects.pop(0))
        self.root.after(40, self.scroll_marquee)

    # ══════════════════════════════════════════════════════
    #  NOTIFICATIONS
    # ══════════════════════════════════════════════════════
    def toggle_notifications(self, event=None):
        if self.noti_open:
            if self.noti_frame: self.noti_frame.destroy(); self.noti_frame = None
            self.noti_open = False
        else:
            self.mark_all_read(silent=True)
            self.show_notifications_list()

    def show_notifications_list(self):
        self.update_badge()
        self.noti_frame = tk.Toplevel(self.root)
        self.noti_frame.overrideredirect(True)
        self.noti_frame.attributes('-alpha', 0.98)
        self.noti_frame.configure(bg="#1E293B")
        x = self.root.winfo_x() + self.root.winfo_width() - 340
        y = self.root.winfo_y() + 90
        self.noti_frame.geometry(f"320x460+{x}+{y}")
        tk.Label(self.noti_frame, text="📢 THÔNG BÁO GẦN ĐÂY", bg="#1E293B",
                 fg="#38BDF8", font=("Segoe UI", 13, "bold")).pack(pady=8)
        canvas = tk.Canvas(self.noti_frame, bg="#1E293B", highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.noti_frame, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg="#1E293B")
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(10, 0))
        scrollbar.pack(side="right", fill="y")
        if not self.notification_data:
            tk.Label(scroll_frame, text="Chưa có thông báo nào", bg="#1E293B",
                     fg="#94A3B8", font=("Segoe UI", 10)).pack(pady=20)
        else:
            for noti in self.notification_data[:15]:
                frame = tk.Frame(scroll_frame, bg="#334155", pady=8, padx=12)
                frame.pack(fill="x", pady=4, padx=8)
                txt = tk.Label(frame, text=noti["msg"], bg="#334155", fg="#E2E8F0",
                               font=("Segoe UI", 10), justify="left", wraplength=250)
                txt.pack(anchor="w", pady=(0, 4))
                btn_frame = tk.Frame(frame, bg="#334155")
                btn_frame.pack(fill="x")
                if not noti["read"]:
                    rb = tk.Label(btn_frame, text="✓ Đã đọc", bg="#334155", fg="#34D399",
                                  font=("Segoe UI", 9, "bold"), cursor="hand2")
                    rb.pack(side="left")
                    rb.bind("<Button-1>", lambda e, nid=noti["id"]: self.mark_as_read(nid))
                db = tk.Label(btn_frame, text="🗑 Xóa", bg="#334155", fg="#EF4444",
                              font=("Segoe UI", 9, "bold"), cursor="hand2")
                db.pack(side="right")
                db.bind("<Button-1>", lambda e, nid=noti["id"]: self.delete_notification(nid))
        self.noti_open = True
        # Thêm nút đóng — KHÔNG bind click lên Toplevel vì sẽ đóng ngay khi click nút bên trong
        close_btn = tk.Label(self.noti_frame, text="✕ Đóng", bg="#0F172A", fg="#94A3B8",
                             font=("Segoe UI", 9, "bold"), cursor="hand2", padx=10, pady=5)
        close_btn.pack(side="bottom", fill="x")
        close_btn.bind("<Button-1>", lambda e: self.toggle_notifications())

    def mark_as_read(self, noti_id):
        if noti_id not in self.read_ids:
            self.read_ids.add(noti_id); self.save_local_status()
        for n in self.notification_data:
            if n["id"] == noti_id: n["read"] = True; break
        self.unread_count = sum(1 for n in self.notification_data if not n["read"])
        self.update_badge()
        if self.noti_open: self.root.after(50, self.show_notifications_list)

    def delete_notification(self, noti_id):
        if messagebox.askyesno("Xác nhận", "Ẩn thông báo này khỏi máy của bạn?"):
            self.hidden_ids.add(noti_id); self.save_local_status()
            self.notification_data = [n for n in self.notification_data if n["id"] != noti_id]
            self.unread_count = sum(1 for n in self.notification_data if not n["read"])
            self.update_badge()
            if self.noti_open: self.root.after(50, self.show_notifications_list)

    def mark_all_read(self, silent=False):
        updated = False
        for n in self.notification_data:
            if not n["read"]:
                self.read_ids.add(n["id"]); n["read"] = True; updated = True
        if updated:
            self.save_local_status(); self.unread_count = 0; self.update_badge()
            if self.noti_open and not silent:
                self.root.after(50, self.show_notifications_list)

    def update_badge(self):
        if self.unread_count == 0:
            self.badge_canvas.place_forget(); return
        # Đồng bộ màu nền badge với header hiện tại
        t = self.get_current_theme()
        hbg = (t["header_bg"] if t else self.get_base_colors()["header_bg"])
        self.badge_canvas.config(bg=hbg)
        self.badge_canvas.itemconfig(self.badge_circle, outline=hbg)
        if not self.badge_canvas.winfo_ismapped():
            self.badge_canvas.place(in_=self.bell_lbl, relx=1.0, rely=0.0,
                                    anchor="ne", x=-3, y=3)
        txt = str(self.unread_count) if self.unread_count <= 99 else "99+"
        fs = 8 if len(txt) <= 2 else 7
        self.badge_canvas.itemconfig(self.badge_text, text=txt, font=("Segoe UI", fs, "bold"))
        self.badge_canvas.itemconfig(self.badge_circle, state="normal")

    # ══════════════════════════════════════════════════════
    #  ROLE
    # ══════════════════════════════════════════════════════
    def refresh_ui_for_role(self):
        is_admin = self.role == "admin"
        self.sidebar_role_lbl.config(
            text="🔑 Quản Trị Viên" if is_admin else "👤 Học Sinh")

        # Lấy màu section hiện tại (theo theme dịp hoặc base)
        t    = self.get_current_theme()
        base = self.get_base_colors()
        src  = t if t else base
        sc   = src["section_colors"]

        btn_configs = [
            (self.btn_add_msg,      sc.get("msg",  "#991B1B")),
            (self.btn_add_duty,     sc.get("duty", "#059669")),
            (self.btn_add_personal, sc.get("per",  "#7C3AED")),
        ]
        for btn, clr in btn_configs:
            btn.config(bg=clr, fg="white" if is_admin else clr,
                       cursor="hand2" if is_admin else "")
        for k in ["achievements", "memories"]:
            ui = self.slider_ui.get(k, {})
            sc_key = "ach" if k == "achievements" else "mem"
            clr = sc.get(sc_key, "#D97706")
            btn_add = ui.get("btn_add")
            if btn_add:
                btn_add.config(bg=clr, fg="white" if is_admin else clr,
                               cursor="hand2" if is_admin else "")
            for btn_key, fg_show in [("btn_edit", "#3B82F6"), ("btn_del", "#EF4444")]:
                btn = ui.get(btn_key)
                if btn:
                    btn.config(fg=fg_show if is_admin else btn.cget("bg"),
                               cursor="hand2" if is_admin else "")
        d_msg      = self.last_data.get("list_msg", {})
        d_duty     = self.last_data.get("list_duty", {})
        d_personal = self.last_data.get("list_personal", {})
        self.root.after(0, lambda: self.render_list(d_msg, self.msg_container, "list_msg"))
        self.root.after(0, lambda: self.render_list(d_duty, self.duty_container, "list_duty"))
        self.root.after(0, lambda: self.render_personal_achievements(d_personal))
        # Nút quản lý thành viên Q&A — chỉ admin thấy
        if hasattr(self, "qa_manage_btn"):
            self.qa_manage_btn.config(
                fg="white" if is_admin else "#7C3AED",
                cursor="hand2" if is_admin else "")
        
        # Cập nhật lại danh sách Q&A để hiển thị nút xóa ngay lập tức
        if hasattr(self, "qa_list_frame") and self.qa_list_frame.winfo_exists():
            self.render_qa_list(self.last_qa_data)

    def switch_mode(self):
        if self.role == "hocsinh":
            self.show_edit_overlay("LOGIN", "XÁC THỰC ADMIN", is_login=True)
        else:
            if messagebox.askyesno("Đổi chế độ", "Chuyển về chế độ Học sinh?"):
                self.role = "hocsinh"
                self.status_lbl.config(text="CHẾ ĐỘ: HỌC SINH", fg="#94A3B8")
                self.refresh_ui_for_role()

    # ══════════════════════════════════════════════════════
    #  RENDER
    # ══════════════════════════════════════════════════════
    def _force_header_bg(self, hbg):
        """Đệ quy đổi bg toàn bộ widget trong header — chỉ đổi bg, giữ nguyên fg."""
        skip_widgets = (self.badge_canvas, self.weather_lbl, self.lbl_clock,
                        self.pin_icon_lbl, self.bell_lbl, self.status_lbl,
                        self.switch_lbl, self.dark_toggle_lbl, self.lbl_title)
        def _apply(w):
            if w in skip_widgets:
                return
            try:
                w.config(bg=hbg)
            except Exception:
                pass
            for ch in w.winfo_children():
                _apply(ch)
        _apply(self.header_frame)

    def _force_bg_text(self, widget, bg, fg):
        """Đệ quy set bg+fg cho Label/Frame/Button theo theme."""
        ACCENT_COLORS = {"#EF4444","#3B82F6","#7C3AED","#38BDF8",
                         "#FDE047","#10B981","#F59E0B","#CBD5E1",
                         "#A78BFA","#60A5FA"}
        try:
            if isinstance(widget, (tk.Label, tk.Frame)):
                widget.config(bg=bg)
            if isinstance(widget, tk.Label):
                cur_fg = widget.cget("fg")
                if cur_fg not in ACCENT_COLORS:
                    widget.config(fg=fg)
            if isinstance(widget, tk.Button):
                # Nút: chỉ đổi nếu màu hiện tại là màu card/neutral
                cur_bg = widget.cget("bg")
                if cur_bg in ("#F8FAFC", "#E2E8F0", "#FFFFFF", "white",
                               "#1E293B", "#0F172A", "SystemButtonFace"):
                    widget.config(bg=bg, fg=fg)
        except: pass
        for ch in widget.winfo_children():
            self._force_bg_text(ch, bg, fg)

    def _force_bg(self, widget, bg, depth=0):
        """Đệ quy set bg cho tất cả widget con, dùng after để chắc chắn apply sau khi Tkinter vẽ"""
        def _apply(w, c):
            try: w.config(bg=c)
            except: pass
            for ch in w.winfo_children():
                _apply(ch, c)
        # Chạy ngay + sau 10ms để override system color trên Windows
        _apply(widget, bg)
        widget.after(10, lambda: _apply(widget, bg))
        widget.after(100, lambda: _apply(widget, bg))

    def render_list(self, data, container, fb_node):
        for w in container.winfo_children(): w.destroy()
        card, txt_pri, txt_sec = self.get_card_colors()
        t = self.get_current_theme()
        base = self.get_base_colors()
        src = t if t else base
        brd = src.get("card_border", "#334155" if self.dark_mode else "#E2E8F0")
        container.config(bg=card)
        if not data: return
        keys = sorted(data.keys(), key=lambda k: data[k].get('time', 0), reverse=True)
        for k in keys:
            m = data[k]
            # outer: chỉ làm border
            outer = tk.Frame(container, bg=brd, padx=1, pady=1)
            outer.pack(fill="x", pady=4)
            # inner: bg thật sự
            f = tk.Frame(outer, bg=card, pady=8, padx=12)
            f.pack(fill="both", expand=True)

            t_f = tk.Frame(f, bg=card); t_f.pack(fill="x")
            tk.Label(t_f, text=f"● {m.get('h','')}", font=("Segoe UI", 12, "bold"),
                     bg=card, fg=txt_pri).pack(side="left", padx=(0, 10))
            btn_frame = tk.Frame(t_f, bg=card); btn_frame.pack(side="right")
            edit_lbl = tk.Label(btn_frame, text="[Sửa]",
                                fg="#3B82F6" if self.role == "admin" else card,
                                bg=card, font=("Segoe UI", 10, "bold"),
                                cursor="hand2" if self.role == "admin" else "")
            edit_lbl.pack(side="left", padx=8)
            edit_lbl.bind("<Button-1>",
                lambda e, key=k, node=fb_node, head=m.get('h',''), body=m.get('b',''):
                self.show_edit_item_window(node, key, head, body))
            del_lbl = tk.Label(btn_frame, text="[Xóa]",
                               fg="#EF4444" if self.role == "admin" else card,
                               bg=card, font=("Segoe UI", 10, "bold"),
                               cursor="hand2" if self.role == "admin" else "")
            del_lbl.pack(side="left", padx=5)
            del_lbl.bind("<Button-1>",
                lambda e, key=k, node=fb_node:
                self._delete_item(node, key))
            # Nút ghim nhanh
            pin_lbl = tk.Label(btn_frame, text="📌",
                               bg=card, fg="#94A3B8", font=("Segoe UI", 10),
                               cursor="hand2")
            pin_lbl.pack(side="left", padx=(6, 0))
            pin_lbl.bind("<Button-1>",
                lambda e, key=k, ttl=m.get('h','')[:40], bd=m.get('b',''), node=fb_node:
                self.pin_item(node.replace("list_",""), key, ttl, node, bd))
            if m.get('b'):
                tk.Label(f, text=m.get('b',''), font=("Segoe UI", 11), fg=txt_sec,
                         bg=card, justify="left", wraplength=800).pack(anchor="w",
                                                                        padx=15, pady=(4, 0))
        container.config(bg=card)

    def create_personal_achievements_ui(self, parent):
        h_frame = tk.Frame(parent, bg="#7C3AED", pady=12); h_frame.pack(fill="x")
        self.h_personal = h_frame
        self.lbl_h_personal = tk.Label(h_frame, text="🏅 THÀNH TÍCH CÁ NHÂN",
                                       bg="#7C3AED", fg="white",
                                       font=("Segoe UI", 13, "bold"))
        self.lbl_h_personal.pack(side="left", padx=20)
        self.btn_add_personal = tk.Label(h_frame, text=" ➕ ", bg="#7C3AED", fg="#7C3AED",
                                         font=("bold", 18))
        self.btn_add_personal.pack(side="right", padx=20)
        self.btn_add_personal.bind("<Button-1>",
            lambda e: self.show_add_personal_achievement())
        card_init, _, _ = self.get_card_colors()
        self.personal_container = tk.Frame(parent, bg=card_init, padx=15, pady=15)
        self.personal_container.pack(fill="both", expand=True)

    def render_personal_achievements(self, data):
        for w in self.personal_container.winfo_children(): w.destroy()
        card, txt_pri, txt_sec = self.get_card_colors()
        t = self.get_current_theme()
        base = self.get_base_colors()
        src = t if t else base
        brd = src.get("card_border", "#334155" if self.dark_mode else "#E2E8F0")
        self.personal_container.config(bg=card)
        if not data:
            tk.Label(self.personal_container, text="Chưa có thành tích cá nhân nào",
                     font=("Segoe UI", 11), bg=card, fg=txt_sec).pack(pady=20)
            return
        sorted_keys = sorted(data.keys(), key=lambda k: data[k].get('time', 0), reverse=True)
        for k in sorted_keys:
            item = data[k]
            # outer: border
            outer = tk.Frame(self.personal_container, bg=brd, padx=1, pady=1)
            outer.pack(fill="x", pady=6, padx=10)
            # inner: bg thật
            frame = tk.Frame(outer, bg=card, pady=10, padx=15)
            frame.pack(fill="both", expand=True)

            name_frame = tk.Frame(frame, bg=card); name_frame.pack(fill="x")
            tk.Label(name_frame, text=item.get("name", "Không tên"),
                     font=("Segoe UI", 13, "bold"), bg=card, fg=txt_pri).pack(side="left")
            btn_frame = tk.Frame(name_frame, bg=card); btn_frame.pack(side="right")
            el = tk.Label(btn_frame, text="[Sửa]",
                          fg="#3B82F6" if self.role == "admin" else card,
                          bg=card, font=("Segoe UI", 10, "bold"),
                          cursor="hand2" if self.role == "admin" else "")
            el.pack(side="left", padx=8)
            el.bind("<Button-1>",
                lambda e, key=k, n=item.get("name",""), a=item.get("achievement",""):
                self.show_edit_personal_window(key, n, a))
            dl = tk.Label(btn_frame, text="[Xóa]",
                          fg="#EF4444" if self.role == "admin" else card,
                          bg=card, font=("Segoe UI", 10, "bold"),
                          cursor="hand2" if self.role == "admin" else "")
            dl.pack(side="left")
            dl.bind("<Button-1>",
                lambda e, key=k:
                self._delete_item("list_personal", key))
            ach_lbl = tk.Label(frame, text=item.get("achievement", ""),
                               font=("Segoe UI", 11), bg=card, fg=txt_sec,
                               justify="left", wraplength=900)
            ach_lbl.pack(anchor="w")
        self.personal_container.config(bg=card)

    def create_slider_ui(self, parent, slider_key, title, color, fb_node):
        h_frame = tk.Frame(parent, bg=color, pady=12); h_frame.pack(fill="x")
        lbl_h = tk.Label(h_frame, text=title, bg=color, fg="white",
                         font=("Segoe UI", 13, "bold"))
        lbl_h.pack(side="left", padx=20)
        if slider_key == "achievements":
            self.h_achievements = h_frame; self.lbl_h_achievements = lbl_h
        elif slider_key == "memories":
            self.h_memories = h_frame; self.lbl_h_memories = lbl_h

        btn_add = tk.Label(h_frame, text=" ➕ ", bg=color, fg=color, font=("bold", 16))
        btn_add.pack(side="right", padx=20)
        btn_add.bind("<Button-1>",
            lambda e: self.show_add_slider_window(fb_node, f"THÊM {title[2:]}"))

        card_bg, txt_pri, txt_sec = self.get_card_colors()

        img_area = tk.Frame(parent, bg=card_bg, height=320)
        img_area.pack(fill="both", expand=True)
        img_area.pack_propagate(False)

        btn_prev = tk.Label(img_area, text=" ❮ ", bg=card_bg, fg=txt_sec,
                            font=("Segoe UI", 24, "bold"), cursor="hand2")
        btn_prev.pack(side="left", fill="y", padx=5)
        btn_prev.bind("<Button-1>", lambda e: self.change_slide(slider_key, -1))

        btn_next = tk.Label(img_area, text=" ❯ ", bg=card_bg, fg=txt_sec,
                            font=("Segoe UI", 24, "bold"), cursor="hand2")
        btn_next.pack(side="right", fill="y", padx=5)
        btn_next.bind("<Button-1>", lambda e: self.change_slide(slider_key, 1))

        lbl_img = tk.Label(img_area, bg=card_bg, text="Chưa có dữ liệu", fg=txt_sec)
        lbl_img.pack(fill="both", expand=True)
        lbl_img.bind("<Button-1>", lambda e: self.show_fullscreen_zoom(slider_key))

        desc_area = tk.Frame(parent, bg=card_bg, pady=10)
        desc_area.pack(fill="x")
        lbl_desc = tk.Label(desc_area, text="", font=("Segoe UI", 11, "italic"),
                            bg=card_bg, fg=txt_sec, wraplength=600)
        lbl_desc.pack(side="left", padx=20, fill="x", expand=True)
        btn_frame = tk.Frame(desc_area, bg=card_bg); btn_frame.pack(side="right", padx=20)
        edit_lbl = tk.Label(btn_frame, text="[Sửa]", fg=card_bg, bg=card_bg,
                            font=("Segoe UI", 10, "bold"))
        edit_lbl.pack(side="left", padx=(0, 12))
        edit_lbl.bind("<Button-1>", lambda e: self.show_edit_desc_window(slider_key, fb_node))
        del_lbl = tk.Label(btn_frame, text="[Xóa]", fg=card_bg, bg=card_bg,
                           font=("Segoe UI", 10, "bold"))
        del_lbl.pack(side="left")
        del_lbl.bind("<Button-1>", lambda e: self.delete_current_slide(slider_key, fb_node))
        self.slider_ui[slider_key] = {
            "lbl_img": lbl_img, "lbl_desc": lbl_desc,
            "current_url": "", "current_desc": "", "current_key": "",
            "btn_add": btn_add, "btn_edit": edit_lbl, "btn_del": del_lbl,
            "img_area": img_area, "desc_area": desc_area,
            "btn_prev": btn_prev, "btn_next": btn_next,
        }

    # ══════════════════════════════════════════════════════
    #  SLIDE / IMG
    # ══════════════════════════════════════════════════════
    def update_slider_data(self, key, new_data):
        keys = sorted(new_data.keys(), key=lambda k: new_data[k].get('time', 0), reverse=True)
        self.slider_data[key]["data"] = new_data
        if self.slider_data[key]["keys"] != keys:
            self.slider_data[key]["keys"] = keys
            self.slider_data[key]["idx"] = 0
        self.render_slide(key)

    def render_slide(self, key):
        ui = self.slider_ui[key]
        data_keys = self.slider_data[key]["keys"]
        data_dict = self.slider_data[key]["data"]
        idx       = self.slider_data[key]["idx"]
        if not data_keys:
            ui["lbl_img"].config(image='', text="Chưa có dữ liệu")
            ui["lbl_desc"].config(text="")
            ui["current_url"] = ""; ui["current_desc"] = ""; ui["current_key"] = ""
            return
        current_id = data_keys[idx]
        item = data_dict[current_id]
        desc_text = item.get("desc", "")
        ui["lbl_desc"].config(text=f"({idx+1}/{len(data_keys)}) " + desc_text)
        url = item.get("img", "")
        ui["current_url"] = url; ui["current_desc"] = desc_text; ui["current_key"] = current_id
        self.load_slider_img_async(url, ui["lbl_img"], key, current_id)

    def change_slide(self, key, direction):
        keys = self.slider_data[key]["keys"]
        if not keys: return
        self.slider_data[key]["idx"] = (self.slider_data[key]["idx"] + direction) % len(keys)
        self.render_slide(key)

    def delete_current_slide(self, key, fb_node):
        if self.role != "admin": return
        keys = self.slider_data[key]["keys"]
        if not keys: return
        idx = self.slider_data[key]["idx"]
        current_id = keys[idx]
        if messagebox.askyesno("Xác nhận", "Bạn có chắc muốn xóa mục này?"):
            requests.delete(f"{URL_FB_BASE}{fb_node}/{current_id}.json")
            del self.slider_data[key]["data"][current_id]
            self.slider_data[key]["keys"].remove(current_id)
            if self.slider_data[key]["idx"] >= len(self.slider_data[key]["keys"]) and \
               self.slider_data[key]["idx"] > 0:
                self.slider_data[key]["idx"] -= 1
            self.render_slide(key)
            self.add_notification("xóa tin ở", fb_node.replace("list_", "").replace("_", " "))

    def load_slider_img_async(self, url, lbl, cache_prefix, uid):
        cache_key = f"{cache_prefix}_{uid}"
        if cache_key in self.img_refs:
            lbl.config(image=self.img_refs[cache_key], text=""); return
        lbl.config(image='', text="Đang tải ảnh...")
        def load():
            try:
                res = requests.get(url, timeout=10)
                img = Image.open(BytesIO(res.content))
                w_percent = (320 / float(img.size[1]))
                h_size = int((float(img.size[0]) * float(w_percent)))
                img = img.resize((h_size, 320), Image.Resampling.LANCZOS)
                ph = ImageTk.PhotoImage(img)
                self.img_refs[cache_key] = ph
                lbl.after(0, lambda: lbl.config(image=ph, text=""))
            except:
                lbl.after(0, lambda: lbl.config(image='', text="Lỗi tải ảnh"))
        threading.Thread(target=load, daemon=True).start()

    # ══════════════════════════════════════════════════════
    #  SYNC ENGINE
    # ══════════════════════════════════════════════════════
    def sync_engine(self):
        while True:
            try:
                r = requests.get(f"{URL_FB_BASE}.json", timeout=5).json()
                if r:
                    new_promo = r.get("link_tt", self.marquee_text)
                    if new_promo != self.marquee_text:
                        self.marquee_text = new_promo
                        self.root.after(0, self.init_marquee_objects)

                    for node, container in [("list_msg", self.msg_container),
                                             ("list_duty", self.duty_container)]:
                        new_d = r.get(node, {})
                        if new_d != self.last_data[node]:
                            self.last_data[node] = dict(new_d)
                            self.root.after(0,
                                lambda d=new_d, c=container, n=node:
                                self.render_list(d, c, n))

                    self.update_img(r.get("link_tkb"), self.lbl_tkb, 0.60, "tkb")

                    for key in ["list_achievements", "list_memories"]:
                        new_d = r.get(key, {})
                        if new_d != self.last_data[key]:
                            self.last_data[key] = dict(new_d)
                            self.root.after(0,
                                lambda d=new_d, k=key.replace("list_", ""):
                                self.update_slider_data(k, d))

                    personal_d = r.get("list_personal", {})
                    if personal_d != self.last_data["list_personal"]:
                        self.last_data["list_personal"] = dict(personal_d)
                        self.root.after(0,
                            lambda d=personal_d: self.render_personal_achievements(d))

                    current_theme_name = (self.get_current_theme() or {}).get("name", "")
                    if current_theme_name != getattr(self, "_last_applied_theme", ""):
                        self._last_applied_theme = current_theme_name
                        self.root.after(200, self.apply_theme)
                        for _node, _cont in [("list_msg", self.msg_container),
                                             ("list_duty", self.duty_container)]:
                            _cached = dict(self.last_data.get(_node, {}))
                            self.root.after(500,
                                lambda d=_cached, c=_cont, n=_node:
                                self.render_list(d, c, n))

                    if "footer_contact" in r:
                        self.footer_data["contact"] = r["footer_contact"]
                        self.lbl_contact.config(text=r["footer_contact"])
                    if "footer_madeby" in r:
                        self.footer_data["madeby"] = r["footer_madeby"]
                        self.lbl_madeby.config(text=r["footer_madeby"])
                    for key in ["fb", "tiktok_profile", "tiktok_live"]:
                        fb_key = f"footer_{key}"
                        if fb_key in r:
                            url = r[fb_key]
                            self.footer_data[key] = url
                            lbl = self.social_labels.get(key)
                            if lbl:
                                lbl.bind("<Button-1>",
                                    lambda e, u=url: webbrowser.open(u) if u else None)

                    noti_data = r.get("notifications", {}) or {}
                    sorted_notis = sorted(noti_data.items(),
                                          key=lambda x: x[1].get("time", 0), reverse=True)
                    self.notification_data = []
                    for fb_id, v in sorted_notis:
                        if fb_id in self.hidden_ids: continue
                        self.notification_data.append({
                            "id": fb_id, "msg": v.get("msg", ""),
                            "time": v.get("time", 0),
                            "read": fb_id in self.read_ids,
                        })
                    self.unread_count = sum(1 for n in self.notification_data if not n["read"])
                    self.root.after(0, self.update_badge)

                    cal_d = r.get("list_calendar", {}) or {}
                    if cal_d != self.last_data["list_calendar"]:
                        self.last_data["list_calendar"] = dict(cal_d)
                        self.root.after(0, lambda d=cal_d: self._update_calendar_events(d))

                    # Sync Q&A
                    qa_users = r.get("qa_users", {}) or {}
                    self.qa_users_data = qa_users
                    qa_q = r.get("qa_questions", {}) or {}
                    if qa_q != self.last_qa_data:
                        self.root.after(0, lambda d=qa_q: self.render_qa_list(d))
            except: pass
            time.sleep(5)

    def update_img(self, url, lbl, scale, k):
        if not url or self.last_urls.get(k) == url: return
        def load():
            try:
                self.last_urls[k] = url
                res = requests.get(url, timeout=10)
                img = Image.open(BytesIO(res.content))
                w = int(self.root.winfo_screenwidth() * scale)
                h = int(img.size[1] * (w / img.size[0]))
                img = img.resize((w, h), Image.Resampling.LANCZOS)
                ph = ImageTk.PhotoImage(img)
                lbl.after(0, lambda: lbl.config(image=ph, text=""))
                self.img_refs[k] = ph
            except: self.last_urls[k] = ""
        threading.Thread(target=load, daemon=True).start()

    # ══════════════════════════════════════════════════════
    #  CLOCK / ADMIN ASK
    # ══════════════════════════════════════════════════════
    def update_clock(self):
        self.lbl_clock.config(text=time.strftime("%H:%M:%S | %d/%m/%Y"))
        self.root.after(1000, self.update_clock)

    def ask_admin(self):
        if messagebox.askyesno("Admin", "Đăng nhập quyền Quản trị?"):
            self.show_edit_overlay("LOGIN", "XÁC THỰC ADMIN", is_login=True)

    # ══════════════════════════════════════════════════════
    #  OVERLAY / EDIT WINDOWS
    # ══════════════════════════════════════════════════════
    def create_overlay_base(self, height_ratio=0.7):
        ovl = tk.Toplevel(self.root)
        ovl.attributes('-alpha', 0.98)
        ovl.overrideredirect(True)
        ovl.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
        ovl.configure(bg="#020617")
        editor = tk.Frame(ovl, bg="#16213E", padx=40, pady=30,
                          highlightbackground="#38BDF8", highlightthickness=1)
        editor.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.45,
                     relheight=height_ratio)
        return ovl, editor

    def add_overlay_buttons(self, parent, ovl, save_func):
        btns_fm = tk.Frame(parent, bg="#16213E")
        btns_fm.pack(side="bottom", fill="x", pady=(15, 0))
        tk.Button(btns_fm, text="HỦY BỎ", bg="#475569", fg="white",
                  font=("Segoe UI", 11, "bold"), bd=0, padx=25, pady=10,
                  command=ovl.destroy).pack(side="left", expand=True, padx=10)
        tk.Button(btns_fm, text="CẬP NHẬT", bg="#38BDF8", fg="#0F172A",
                  font=("Segoe UI", 11, "bold"), bd=0, padx=25, pady=10,
                  command=save_func).pack(side="right", expand=True, padx=10)

    def show_edit_overlay(self, key, title, is_login=False, is_single_line=False):
        if self.role != "admin" and not is_login: return
        h_ratio = 0.32 if is_single_line or is_login else 0.65
        ovl, editor = self.create_overlay_base(height_ratio=h_ratio)
        tk.Label(editor, text=title.upper(), fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        input_box = tk.Entry(editor, font=("Segoe UI", 14), bg="#0F172A",
                             fg="white", bd=0, insertbackground="white")
        if is_login: input_box.config(show="*")
        elif key == "link_tt": input_box.insert(0, self.marquee_text)
        input_box.pack(fill="x", pady=10, ipady=8); input_box.focus_force()
        def save():
            val = input_box.get()
            if is_login:
                if val == MK_ADMIN:
                    self.role = "admin"
                    t = self.get_current_theme()
                    sfg = t.get("header_status_fg", "#10B981") if t else "#10B981"
                    self.status_lbl.config(text="CHẾ ĐỘ: QUẢN TRỊ VIÊN", fg=sfg)
                    ovl.destroy()
                    self.refresh_ui_for_role()
                else:
                    messagebox.showerror("Lỗi", "Sai mật khẩu!")
            else:
                requests.patch(f"{URL_FB_BASE}.json", data=json.dumps({key: val}))
                self.add_notification("chỉnh sửa tin ở", "Tuyên truyền (marquee)")
                ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def show_add_item_window(self, fb_node, title, has_body=True):
        if self.role != "admin": return
        h_ratio = 0.72 if has_body else 0.4
        ovl, editor = self.create_overlay_base(h_ratio)
        tk.Label(editor, text=title, fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        tk.Label(editor, text="Tiêu đề / Nội dung ngắn:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        eh = tk.Entry(editor, font=("Segoe UI", 13), bg="#0F172A", fg="white",
                      bd=0, insertbackground="white")
        eh.pack(fill="x", pady=(5, 10), ipady=7); eh.focus_force()
        tb = None
        if has_body:
            tk.Label(editor, text="Chi tiết:", bg="#16213E", fg="white",
                     font=("Segoe UI", 10)).pack(anchor="w")
            tb = tk.Text(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                         bd=0, height=7, padx=12, pady=12, insertbackground="white")
            tb.pack(fill="both", expand=True)
        def save():
            h = eh.get()
            b = tb.get("1.0", "end-1c") if tb else ""
            if h:
                requests.post(f"{URL_FB_BASE}{fb_node}.json",
                              data=json.dumps({"h": h, "b": b, "time": time.time()}))
                self.add_notification("thêm tin vào", title.lower())
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def show_add_slider_window(self, fb_node, title):
        if self.role != "admin": return
        ovl, editor = self.create_overlay_base(0.6)
        tk.Label(editor, text=title, fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        tk.Label(editor, text="Link ảnh:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        e_img = tk.Entry(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                         bd=0, insertbackground="white")
        e_img.pack(fill="x", pady=(5, 15), ipady=7); e_img.focus_force()
        tk.Label(editor, text="Tiêu đề ảnh:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        e_desc = tk.Entry(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                          bd=0, insertbackground="white")
        e_desc.pack(fill="x", pady=(5, 10), ipady=7)
        def save():
            img, desc = e_img.get(), e_desc.get()
            if img:
                requests.post(f"{URL_FB_BASE}{fb_node}.json",
                              data=json.dumps({"img": img, "desc": desc,
                                               "time": time.time()}))
                self.add_notification("thêm tin vào", "Ảnh slider mới")
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def show_add_personal_achievement(self):
        if self.role != "admin": return
        ovl, editor = self.create_overlay_base(height_ratio=0.65)
        tk.Label(editor, text="THÊM THÀNH TÍCH CÁ NHÂN", fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        tk.Label(editor, text="Tên học sinh:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        e_name = tk.Entry(editor, font=("Segoe UI", 13), bg="#0F172A", fg="white",
                          bd=0, insertbackground="white")
        e_name.pack(fill="x", pady=5, ipady=7); e_name.focus_force()
        tk.Label(editor, text="Thành tích đạt được:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w", pady=(10, 0))
        e_ach = tk.Text(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                        bd=0, height=5, padx=12, pady=12, insertbackground="white")
        e_ach.pack(fill="both", expand=True, pady=5)
        def save():
            name = e_name.get().strip()
            ach  = e_ach.get("1.0", "end-1c").strip()
            if name and ach:
                requests.post(f"{URL_FB_BASE}list_personal.json",
                              data=json.dumps({"name": name, "achievement": ach,
                                               "time": time.time()}))
                self.add_notification("thêm tin vào", "Thành tích cá nhân")
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def show_edit_personal_window(self, key, current_name, current_ach):
        if self.role != "admin": return
        ovl, editor = self.create_overlay_base(height_ratio=0.65)
        tk.Label(editor, text="CHỈNH SỬA THÀNH TÍCH CÁ NHÂN", fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        tk.Label(editor, text="Tên học sinh:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        e_name = tk.Entry(editor, font=("Segoe UI", 13), bg="#0F172A", fg="white",
                          bd=0, insertbackground="white")
        e_name.insert(0, current_name)
        e_name.pack(fill="x", pady=5, ipady=7); e_name.focus_force()
        tk.Label(editor, text="Thành tích đạt được:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w", pady=(10, 0))
        e_ach = tk.Text(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                        bd=0, height=5, padx=12, pady=12, insertbackground="white")
        e_ach.insert("1.0", current_ach)
        e_ach.pack(fill="both", expand=True, pady=5)
        def save():
            name = e_name.get().strip()
            ach  = e_ach.get("1.0", "end-1c").strip()
            if name and ach:
                requests.patch(f"{URL_FB_BASE}list_personal/{key}.json",
                               data=json.dumps({"name": name, "achievement": ach,
                                                "time": time.time()}))
                self.add_notification("chỉnh sửa tin ở", "Thành tích cá nhân")
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def show_edit_desc_window(self, slider_key, fb_node):
        ui = self.slider_ui[slider_key]
        if not ui["current_key"]: return
        current_desc = ui["current_desc"]
        current_id   = ui["current_key"]
        ovl, editor = self.create_overlay_base(height_ratio=0.45)
        tk.Label(editor, text="CHỈNH SỬA TIÊU ĐỀ ẢNH", fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        tk.Label(editor, text="Tiêu đề ảnh:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        e_desc = tk.Entry(editor, font=("Segoe UI", 13), bg="#0F172A", fg="white",
                          bd=0, insertbackground="white")
        e_desc.insert(0, current_desc)
        e_desc.pack(fill="x", pady=8, ipady=8); e_desc.focus_force()
        def save():
            new_desc = e_desc.get().strip()
            if new_desc != current_desc:
                requests.patch(f"{URL_FB_BASE}{fb_node}/{current_id}.json",
                               data=json.dumps({"desc": new_desc, "time": time.time()}))
                self.add_notification("chỉnh sửa tin ở", "Tiêu đề ảnh slider")
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def show_edit_item_window(self, fb_node, key, current_head, current_body):
        if self.role != "admin": return
        ovl, editor = self.create_overlay_base(height_ratio=0.72)
        tk.Label(editor, text="CHỈNH SỬA TIN", fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        tk.Label(editor, text="Tiêu đề / Nội dung ngắn:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        eh = tk.Entry(editor, font=("Segoe UI", 13), bg="#0F172A", fg="white",
                      bd=0, insertbackground="white")
        eh.insert(0, current_head)
        eh.pack(fill="x", pady=(5, 10), ipady=7); eh.focus_force()
        tk.Label(editor, text="Chi tiết:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        tb = tk.Text(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                     bd=0, height=8, padx=12, pady=12, insertbackground="white")
        tb.insert("1.0", current_body)
        tb.pack(fill="both", expand=True)
        def save_edit():
            h = eh.get().strip(); b = tb.get("1.0", "end-1c").strip()
            if h:
                requests.patch(f"{URL_FB_BASE}{fb_node}/{key}.json",
                               data=json.dumps({"h": h, "b": b, "time": time.time()}))
                self.add_notification("chỉnh sửa tin ở",
                                      fb_node.replace("list_", "").replace("_", " "))
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save_edit)

    def show_fullscreen_zoom(self, slider_key):
        ui = self.slider_ui[slider_key]
        if not ui["current_url"]: return
        url = ui["current_url"]
        zoom_win = tk.Toplevel(self.root)
        zoom_win.attributes('-fullscreen', True)
        zoom_win.configure(bg="#000000")
        canvas = tk.Canvas(zoom_win, bg="#000000", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        zoom_scale    = tk.DoubleVar(value=1.0)
        img_offset_x  = tk.IntVar(value=0)
        img_offset_y  = tk.IntVar(value=0)
        drag_data     = {"x": 0, "y": 0, "dragging": False}
        update_pending = False
        def load_and_show():
            try:
                res = requests.get(url, timeout=10)
                original_img = Image.open(BytesIO(res.content))
                photo = None
                def update_image(force=False):
                    nonlocal photo, update_pending
                    if not force and update_pending: return
                    update_pending = True
                    w, h = original_img.size
                    new_w = int(w * zoom_scale.get())
                    new_h = int(h * zoom_scale.get())
                    resample = Image.NEAREST if drag_data["dragging"] else Image.LANCZOS
                    resized = original_img.resize((new_w, new_h), resample)
                    photo = ImageTk.PhotoImage(resized)
                    canvas.delete("all")
                    cx = (canvas.winfo_width() // 2) + img_offset_x.get()
                    cy = (canvas.winfo_height() // 2) + img_offset_y.get()
                    canvas.create_image(cx, cy, image=photo, anchor="center")
                    canvas.photo = photo
                    update_pending = False
                update_image()
                btn_frame = tk.Frame(zoom_win, bg="#000000")
                btn_frame.place(relx=1.0, rely=0.0, anchor="ne", x=-80, y=30)
                tk.Button(btn_frame, text="+", font=("Segoe UI", 20, "bold"),
                          bg="#1E293B", fg="white", width=3,
                          command=lambda: [zoom_scale.set(min(zoom_scale.get()*1.3,4.0)),
                                           update_image()]).pack(side="left", padx=5)
                tk.Button(btn_frame, text="-", font=("Segoe UI", 20, "bold"),
                          bg="#1E293B", fg="white", width=3,
                          command=lambda: [zoom_scale.set(max(zoom_scale.get()/1.3,0.5)),
                                           update_image()]).pack(side="left", padx=5)
                tk.Button(zoom_win, text="X", font=("Segoe UI", 18, "bold"),
                          bg="#EF4444", fg="white", width=3,
                          command=zoom_win.destroy).place(relx=1.0, rely=0.0,
                                                          anchor="ne", x=-30, y=30)
                def start_drag(event):
                    if zoom_scale.get() > 1.0:
                        drag_data["x"] = event.x; drag_data["y"] = event.y
                        drag_data["dragging"] = True
                def drag(event):
                    if drag_data["dragging"]:
                        dx = event.x - drag_data["x"]; dy = event.y - drag_data["y"]
                        img_offset_x.set(img_offset_x.get() + dx)
                        img_offset_y.set(img_offset_y.get() + dy)
                        drag_data["x"] = event.x; drag_data["y"] = event.y
                        update_image()
                def stop_drag(event):
                    drag_data["dragging"] = False; update_image(force=True)
                canvas.bind("<Button-1>", start_drag)
                canvas.bind("<B1-Motion>", drag)
                canvas.bind("<ButtonRelease-1>", stop_drag)
                zoom_win.bind("<Escape>", lambda e: zoom_win.destroy())
            except:
                tk.Label(zoom_win, text="Không tải được ảnh", fg="white",
                         bg="#000000", font=("Segoe UI", 28)).place(relx=0.5, rely=0.5,
                                                                      anchor="center")
        threading.Thread(target=load_and_show, daemon=True).start()

    # ══════════════════════════════════════════════════════
    #  FOOTER EDIT
    # ══════════════════════════════════════════════════════
    def edit_footer(self, event):
        if self.role != "admin": return
        ovl, editor = self.create_overlay_base(height_ratio=0.55)
        tk.Label(editor, text="CHỈNH SỬA FOOTER", fg="#38BDF8", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 15))
        fields = [
            ("Contact us text:", "contact"),
            ("Made by (tên nhóm):", "madeby"),
            ("Link Facebook:", "fb"),
            ("Link TikTok Profile:", "tiktok_profile"),
            ("Link TikTok Live:", "tiktok_live"),
        ]
        entries = {}
        for label, key in fields:
            tk.Label(editor, text=label, bg="#16213E", fg="white",
                     font=("Segoe UI", 10)).pack(anchor="w", pady=(8, 0))
            e = tk.Entry(editor, font=("Segoe UI", 13), bg="#0F172A", fg="white",
                         bd=0, insertbackground="white")
            e.insert(0, self.footer_data[key])
            e.pack(fill="x", pady=(3, 0), ipady=7)
            entries[key] = e
        def save():
            updates = {
                "footer_contact":       entries["contact"].get(),
                "footer_madeby":        entries["madeby"].get(),
                "footer_fb":            entries["fb"].get(),
                "footer_tiktok_profile":entries["tiktok_profile"].get(),
                "footer_tiktok_live":   entries["tiktok_live"].get(),
            }
            requests.patch(f"{URL_FB_BASE}.json", data=json.dumps(updates))
            self.add_notification("chỉnh sửa tin ở", "Footer")
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)


    # ══════════════════════════════════════════════════════
    #  XÓA ITEM (có xác nhận + thông báo)
    # ══════════════════════════════════════════════════════
    _NODE_NAMES = {
        "list_msg":          "thông báo",
        "list_duty":         "lịch trực nhật",
        "list_personal":     "thành tích cá nhân",
        "list_achievements": "thành tích lớp",
        "list_memories":     "kỷ niệm",
        "list_calendar":     "sự kiện lịch",
    }

    def _delete_item(self, fb_node, key, confirm=True):
        if self.role != "admin": return
        section = self._NODE_NAMES.get(fb_node, fb_node.replace("list_", "").replace("_", " "))
        if confirm:
            if not messagebox.askyesno("Xác nhận xóa",
                                       f"Bạn có chắc muốn xóa mục này khỏi\n'{section}'?"):
                return
        requests.delete(f"{URL_FB_BASE}{fb_node}/{key}.json")
        self.add_notification("xóa tin ở", section)

    def add_notification(self, action, part):
        now = datetime.now()
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%d/%m/%Y")
        msg = f"Quản trị viên đã {action} phần {part} vào lúc {time_str} ngày {date_str}"
        self.notifications.append(msg)
        requests.post(f"{URL_FB_BASE}notifications.json",
                      data=json.dumps({"msg": msg, "time": time.time()}))


    # ══════════════════════════════════════════════════════
    #  LỊCH
    # ══════════════════════════════════════════════════════
    def _build_page_lich(self, parent):
        import calendar as cal_mod
        self._page_title(parent, "🗓 Lịch Sự Kiện")
        card_bg = self.get_card_colors()[0]

        # Outer card
        box = tk.Frame(parent, bg=card_bg, highlightbackground=CARD_BORDER, highlightthickness=1)
        box.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.cal_box = box

        # Header bar (màu tím)
        h_frame = tk.Frame(box, bg="#6D28D9", pady=10)
        h_frame.pack(fill="x")
        self.cal_h_frame = h_frame

        self.cal_h_lbl = tk.Label(h_frame, text="🗓 LỊCH SỰ KIỆN LỚP 10A1",
                                   bg="#6D28D9", fg="white", font=("Segoe UI", 13, "bold"))
        self.cal_h_lbl.pack(side="left", padx=20)

        # Nút thêm sự kiện (chỉ admin mới thấy)
        self.cal_btn_add = tk.Label(h_frame, text=" ➕ ", bg="#6D28D9", fg="#6D28D9",
                                    font=("bold", 18), cursor="hand2")
        self.cal_btn_add.pack(side="right", padx=20)
        self.cal_btn_add.bind("<Button-1>", lambda e: self._cal_add_event_pick_date())

        # Navigation tháng
        nav = tk.Frame(box, bg=card_bg, pady=8)
        nav.pack(fill="x")
        self.cal_nav_frame = nav

        self.cal_btn_prev = tk.Label(nav, text="◀", bg=card_bg, fg="#6D28D9",
                                      font=("Segoe UI", 14, "bold"), cursor="hand2")
        self.cal_btn_prev.pack(side="left", padx=20)
        self.cal_btn_prev.bind("<Button-1>", lambda e: self._cal_change_month(-1))

        self.cal_lbl_month = tk.Label(nav, text="", bg=card_bg, fg="#1E293B",
                                       font=("Segoe UI", 14, "bold"))
        self.cal_lbl_month.pack(side="left", expand=True)

        self.cal_btn_today = tk.Label(nav, text="Hôm nay", bg="#EDE9FE", fg="#6D28D9",
                                       font=("Segoe UI", 10, "bold"), cursor="hand2",
                                       padx=10, pady=4)
        self.cal_btn_today.pack(side="left", padx=8)
        self.cal_btn_today.bind("<Button-1>", lambda e: self._cal_goto_today())

        self.cal_btn_next = tk.Label(nav, text="▶", bg=card_bg, fg="#6D28D9",
                                      font=("Segoe UI", 14, "bold"), cursor="hand2")
        self.cal_btn_next.pack(side="right", padx=20)
        self.cal_btn_next.bind("<Button-1>", lambda e: self._cal_change_month(1))

        # Grid lịch
        self.cal_grid_frame = tk.Frame(box, bg=card_bg)
        self.cal_grid_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.root.after(50, self._cal_apply_theme_colors)


    def _cal_get_accent(self):
        """Lấy màu accent của lịch theo theme hiện tại."""
        t    = self.get_current_theme()
        base = self.get_base_colors()
        sc   = (t if t else base)["section_colors"]
        return sc.get("lich", "#6D28D9")

    def _cal_apply_theme_colors(self):
        """Cập nhật màu nav + re-render grid theo theme/dark mode."""
        if not hasattr(self, "cal_nav_frame"): return
        card_bg, txt_pri, txt_sec = self.get_card_colors()
        accent = self._cal_get_accent()
        # Chọn màu nền nút "Hôm nay" nhạt hơn accent
        import colorsys
        def lighten(hex_clr, factor=0.85):
            h = hex_clr.lstrip("#")
            r, g, b = int(h[0:2],16)/255, int(h[2:4],16)/255, int(h[4:6],16)/255
            r2 = min(1, r + (1-r)*factor)
            g2 = min(1, g + (1-g)*factor)
            b2 = min(1, b + (1-b)*factor)
            return "#{:02x}{:02x}{:02x}".format(int(r2*255),int(g2*255),int(b2*255))
        today_bg = lighten(accent)

        self.cal_nav_frame.config(bg=card_bg)
        self.cal_lbl_month.config(bg=card_bg, fg=txt_pri)
        self.cal_btn_prev.config(bg=card_bg, fg=accent)
        self.cal_btn_next.config(bg=card_bg, fg=accent)
        self.cal_btn_today.config(bg=today_bg, fg=accent)
        self.cal_grid_frame.config(bg=card_bg)
        self._cal_render_month()

    def _cal_render_month(self):
        import calendar as cal_mod
        card_bg, txt_pri, txt_sec = self.get_card_colors()
        accent = self._cal_get_accent()

        # Tính màu nhạt hơn accent cho "hôm nay"
        def lighten(hex_clr, factor=0.82):
            h = hex_clr.lstrip("#")
            r, g, b = int(h[0:2],16)/255, int(h[2:4],16)/255, int(h[4:6],16)/255
            r2 = min(1, r+(1-r)*factor); g2 = min(1, g+(1-g)*factor); b2 = min(1, b+(1-b)*factor)
            return "#{:02x}{:02x}{:02x}".format(int(r2*255),int(g2*255),int(b2*255))
        today_bg  = lighten(accent)
        # Ô trống: dùng card_bg (theo theme), ô thường: dùng card_bg
        # Dark mode: tối hơn card_bg một chút
        if self.dark_mode:
            empty_bg = "#263045"
            brd_def  = "#334155"
        else:
            empty_bg = card_bg   # theo theme (hồng thì hồng nhạt, v.v.)
            brd_def  = "#E2E8F0"
            # Nếu có theme đặc biệt thì làm ô trống tối hơn card_bg 1 chút
            t = self.get_current_theme()
            if t:
                brd_def = t.get("card_border", "#E2E8F0")

        for w in self.cal_grid_frame.winfo_children():
            w.destroy()
        self.cal_day_cells = {}

        DAYS_VN = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
        MONTH_VN = ["", "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4",
                    "Tháng 5", "Tháng 6", "Tháng 7", "Tháng 8",
                    "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12"]

        self.cal_lbl_month.config(
            text=f"{MONTH_VN[self.cal_month]} {self.cal_year}",
            bg=card_bg, fg=txt_pri)
        self.cal_nav_frame.config(bg=card_bg)
        self.cal_btn_prev.config(bg=card_bg, fg=accent)
        self.cal_btn_next.config(bg=card_bg, fg=accent)
        self.cal_btn_today.config(bg=today_bg, fg=accent)

        # Header ngày trong tuần
        for col, day_name in enumerate(DAYS_VN):
            lbl = tk.Label(self.cal_grid_frame, text=day_name,
                           bg=accent, fg="white",
                           font=("Segoe UI", 10, "bold"),
                           width=8, pady=6)
            lbl.grid(row=0, column=col, padx=2, pady=(0, 2), sticky="nsew")
            self.cal_grid_frame.columnconfigure(col, weight=1)

        today = datetime.now()
        cal_mod.setfirstweekday(0)
        weeks = cal_mod.monthcalendar(self.cal_year, self.cal_month)

        for row_i, week in enumerate(weeks):
            self.cal_grid_frame.rowconfigure(row_i + 1, weight=1)
            for col_i, day_num in enumerate(week):
                date_str = (f"{self.cal_year}-{self.cal_month:02d}-{day_num:02d}"
                            if day_num != 0 else "")
                events_today = self.cal_events.get(date_str, {}) if date_str else {}
                has_event = bool(events_today)
                is_today = (date_str and today.year == self.cal_year and
                            today.month == self.cal_month and today.day == day_num)

                # Chọn màu ô
                if day_num == 0:
                    cell_bg = empty_bg
                elif is_today:
                    cell_bg = today_bg
                elif has_event:
                    first_ev = next(iter(events_today.values()))
                    cell_bg = first_ev.get("color", "#FEF3C7")
                else:
                    cell_bg = card_bg

                border_clr = accent if is_today else brd_def

                cell = tk.Frame(self.cal_grid_frame, bg=cell_bg,
                                highlightbackground=border_clr, highlightthickness=1)
                cell.grid(row=row_i + 1, column=col_i, padx=2, pady=2, sticky="nsew")

                if day_num != 0:
                    day_lbl = tk.Label(cell, text=str(day_num), bg=cell_bg,
                                       font=("Segoe UI", 10, "bold"),
                                       fg=accent if is_today else txt_pri,
                                       anchor="nw")
                    day_lbl.pack(anchor="nw", padx=4, pady=(3, 0))

                    if has_event:
                        n_events = len(events_today)
                        dot_text = "●" * min(n_events, 3)
                        dot_lbl = tk.Label(cell, text=dot_text, bg=cell_bg,
                                           fg=accent, font=("Segoe UI", 8))
                        dot_lbl.pack(anchor="sw", padx=4)

                    cell.bind("<Button-1>",
                              lambda e, ds=date_str, dn=day_num: self._cal_click_day(ds, dn))
                    day_lbl.bind("<Button-1>",
                                  lambda e, ds=date_str, dn=day_num: self._cal_click_day(ds, dn))
                    if has_event:
                        for child in cell.winfo_children():
                            child.bind("<Button-1>",
                                        lambda e, ds=date_str, dn=day_num: self._cal_click_day(ds, dn))

                    self.cal_day_cells[date_str] = cell

        self.cal_grid_frame.config(bg=card_bg)

    def _cal_change_month(self, delta):
        import calendar as cal_mod
        self.cal_month += delta
        if self.cal_month > 12:
            self.cal_month = 1; self.cal_year += 1
        elif self.cal_month < 1:
            self.cal_month = 12; self.cal_year -= 1
        self._cal_render_month()

    def _cal_goto_today(self):
        now = datetime.now()
        self.cal_year = now.year; self.cal_month = now.month
        self._cal_render_month()

    def _update_calendar_events(self, fb_data):
        """Nhận data từ Firebase và phân loại theo ngày."""
        self.cal_events = {}
        for fb_id, ev in (fb_data or {}).items():
            date_key = ev.get("date", "")
            if date_key:
                if date_key not in self.cal_events:
                    self.cal_events[date_key] = {}
                self.cal_events[date_key][fb_id] = ev
        if hasattr(self, "cal_grid_frame") and self.cal_grid_frame.winfo_exists():
            self._cal_render_month()

    def _cal_click_day(self, date_str, day_num):
        """Hiển thị popup chi tiết ngày khi click."""
        events = self.cal_events.get(date_str, {})
        date_display = f"{day_num}/{self.cal_month}/{self.cal_year}"
        accent = self._cal_get_accent()

        ovl = tk.Toplevel(self.root)
        ovl.attributes("-alpha", 0.98)
        ovl.overrideredirect(True)
        ovl.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")
        ovl.configure(bg="#020617")
        ovl.bind("<Button-1>", lambda e: ovl.destroy() if e.widget == ovl else None)

        panel = tk.Frame(ovl, bg="#16213E", padx=30, pady=25,
                         highlightbackground=accent, highlightthickness=2)
        panel.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.50, relheight=0.60)

        # Tiêu đề
        tk.Label(panel, text=f"📅 {date_display}", bg="#16213E", fg=accent,
                 font=("Segoe UI", 16, "bold")).pack(pady=(0, 10))
        tk.Frame(panel, bg="#334155", height=1).pack(fill="x", pady=(0, 10))

        # Scroll area cho sự kiện
        scroll_frame_outer = tk.Frame(panel, bg="#16213E")
        scroll_frame_outer.pack(fill="both", expand=True)

        canvas2 = tk.Canvas(scroll_frame_outer, bg="#16213E", highlightthickness=0)
        sb2 = ttk.Scrollbar(scroll_frame_outer, orient="vertical", command=canvas2.yview)
        inner = tk.Frame(canvas2, bg="#16213E")
        win_id = canvas2.create_window((0, 0), window=inner, anchor="nw")
        canvas2.configure(yscrollcommand=sb2.set)
        canvas2.pack(side="left", fill="both", expand=True)
        sb2.pack(side="right", fill="y")

        def _resize_inner(e):
            canvas2.itemconfig(win_id, width=e.width)
        canvas2.bind("<Configure>", _resize_inner)
        inner.bind("<Configure>", lambda e: canvas2.configure(scrollregion=canvas2.bbox("all")))

        if not events:
            tk.Label(inner, text="Không có sự kiện nào vào ngày này.",
                     bg="#16213E", fg="#94A3B8", font=("Segoe UI", 12)).pack(pady=20)
        else:
            for fb_id, ev in events.items():
                ev_color = ev.get("color", "#334155")
                # Row ngang: màu nền = màu sự kiện, nội dung trái / nút phải
                row = tk.Frame(inner, bg=ev_color, pady=12, padx=16)
                row.pack(fill="x", pady=5, padx=4)

                desc_lbl = tk.Label(row,
                                    text=ev.get("desc", "(Không có mô tả)"),
                                    bg=ev_color, fg="#1E293B",
                                    font=("Segoe UI", 13, "bold"),
                                    justify="left", anchor="w", wraplength=500)
                desc_lbl.pack(side="left", fill="x", expand=True)

                if self.role == "admin":
                    btn_col = tk.Frame(row, bg=ev_color)
                    btn_col.pack(side="right", padx=(12, 0))

                    edit_btn = tk.Label(btn_col, text="[Sửa]", bg=ev_color,
                                        fg="#1D4ED8", font=("Segoe UI", 11, "bold"),
                                        cursor="hand2")
                    edit_btn.pack(side="left", padx=(0, 8))
                    edit_btn.bind("<Button-1>",
                        lambda e, fid=fb_id, ev_d=ev, ds=date_str, ov=ovl:
                        [ov.destroy(), self._cal_edit_event(fid, ev_d, ds)])

                    del_btn = tk.Label(btn_col, text="[Xóa]", bg=ev_color,
                                       fg="#DC2626", font=("Segoe UI", 11, "bold"),
                                       cursor="hand2")
                    del_btn.pack(side="left")
                    del_btn.bind("<Button-1>",
                        lambda e, fid=fb_id, ds=date_str, ov=ovl:
                        [ov.destroy(), self._cal_delete_event(fid, ds)])

        # Nút đóng / thêm
        btn_bottom = tk.Frame(panel, bg="#16213E")
        btn_bottom.pack(side="bottom", fill="x", pady=(14, 0))
        tk.Button(btn_bottom, text="ĐÓNG", bg="#475569", fg="white",
                  font=("Segoe UI", 11, "bold"), bd=0, padx=20, pady=8,
                  command=ovl.destroy).pack(side="left", expand=True, padx=8)

        if self.role == "admin":
            tk.Button(btn_bottom, text="➕ THÊM SỰ KIỆN NGÀY NÀY",
                      bg=accent, fg="white",
                      font=("Segoe UI", 11, "bold"), bd=0, padx=20, pady=8,
                      command=lambda: [ovl.destroy(), self._cal_add_event(date_str)]).pack(
                side="right", expand=True, padx=8)

    def _cal_add_event_pick_date(self):
        """Mở overlay để admin chọn ngày và thêm sự kiện."""
        if self.role != "admin": return
        now = datetime.now()
        default_date = f"{now.year}-{now.month:02d}-{now.day:02d}"
        self._cal_add_event(default_date, ask_date=True)

    def _cal_add_event(self, date_str, ask_date=False):
        if self.role != "admin": return
        ovl, editor = self.create_overlay_base(height_ratio=0.70)
        tk.Label(editor, text="THÊM SỰ KIỆN LỊCH", fg="#A78BFA", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 12))

        if ask_date:
            tk.Label(editor, text="Ngày (YYYY-MM-DD):", bg="#16213E", fg="white",
                     font=("Segoe UI", 10)).pack(anchor="w")
            e_date = tk.Entry(editor, font=("Segoe UI", 13), bg="#0F172A", fg="white",
                              bd=0, insertbackground="white")
            e_date.insert(0, date_str)
            e_date.pack(fill="x", pady=(4, 10), ipady=7)
        else:
            e_date = None
            tk.Label(editor, text=f"📅 Ngày: {date_str}", bg="#16213E", fg="#A78BFA",
                     font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 10))

        tk.Label(editor, text="Mô tả sự kiện:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        e_desc = tk.Text(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                         bd=0, height=5, padx=10, pady=10, insertbackground="white")
        e_desc.pack(fill="both", expand=True, pady=(4, 10))
        e_desc.focus_force()

        # Chọn màu
        tk.Label(editor, text="Màu đánh dấu ô:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        color_frame = tk.Frame(editor, bg="#16213E")
        color_frame.pack(fill="x", pady=(4, 0))
        COLORS = [
            ("#FEF3C7", "Vàng"), ("#FCE7F3", "Hồng"), ("#D1FAE5", "Xanh lá"),
            ("#DBEAFE", "Xanh dương"), ("#EDE9FE", "Tím"), ("#FEE2E2", "Đỏ nhạt"),
        ]
        selected_color = tk.StringVar(value="#FEF3C7")
        color_btns = []
        for clr, name in COLORS:
            b = tk.Label(color_frame, bg=clr, text=name, fg="#1E293B",
                         font=("Segoe UI", 9), padx=8, pady=4, cursor="hand2",
                         relief="flat", bd=2)
            b.pack(side="left", padx=3)
            color_btns.append((b, clr))
            b.bind("<Button-1>", lambda e, c=clr, buttons=color_btns:
                   [selected_color.set(c),
                    [btn.config(relief="sunken" if bc == c else "flat")
                     for btn, bc in buttons]])
        color_btns[0][0].config(relief="sunken")

        def save():
            ds = e_date.get().strip() if e_date else date_str
            desc = e_desc.get("1.0", "end-1c").strip()
            if desc and ds:
                requests.post(f"{URL_FB_BASE}list_calendar.json",
                              data=json.dumps({"date": ds, "desc": desc,
                                               "color": selected_color.get(),
                                               "time": time.time()}))
                self.add_notification("thêm sự kiện lịch vào", f"ngày {ds}")
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def _cal_edit_event(self, fb_id, ev, date_str):
        if self.role != "admin": return
        ovl, editor = self.create_overlay_base(height_ratio=0.70)
        tk.Label(editor, text="CHỈNH SỬA SỰ KIỆN", fg="#A78BFA", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 12))
        tk.Label(editor, text=f"📅 Ngày: {date_str}", bg="#16213E", fg="#A78BFA",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 10))

        tk.Label(editor, text="Mô tả sự kiện:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        e_desc = tk.Text(editor, font=("Segoe UI", 11), bg="#0F172A", fg="white",
                         bd=0, height=5, padx=10, pady=10, insertbackground="white")
        e_desc.insert("1.0", ev.get("desc", ""))
        e_desc.pack(fill="both", expand=True, pady=(4, 10))
        e_desc.focus_force()

        # Chọn màu
        tk.Label(editor, text="Màu đánh dấu ô:", bg="#16213E", fg="white",
                 font=("Segoe UI", 10)).pack(anchor="w")
        color_frame = tk.Frame(editor, bg="#16213E")
        color_frame.pack(fill="x", pady=(4, 0))
        COLORS = [
            ("#FEF3C7", "Vàng"), ("#FCE7F3", "Hồng"), ("#D1FAE5", "Xanh lá"),
            ("#DBEAFE", "Xanh dương"), ("#EDE9FE", "Tím"), ("#FEE2E2", "Đỏ nhạt"),
        ]
        current_color = ev.get("color", "#FEF3C7")
        selected_color = tk.StringVar(value=current_color)
        color_btns = []
        for clr, name in COLORS:
            b = tk.Label(color_frame, bg=clr, text=name, fg="#1E293B",
                         font=("Segoe UI", 9), padx=8, pady=4, cursor="hand2",
                         relief="sunken" if clr == current_color else "flat", bd=2)
            b.pack(side="left", padx=3)
            color_btns.append((b, clr))
            b.bind("<Button-1>", lambda e, c=clr, buttons=color_btns:
                   [selected_color.set(c),
                    [btn.config(relief="sunken" if bc == c else "flat")
                     for btn, bc in buttons]])

        def save():
            desc = e_desc.get("1.0", "end-1c").strip()
            if desc:
                requests.patch(f"{URL_FB_BASE}list_calendar/{fb_id}.json",
                               data=json.dumps({"desc": desc,
                                                "color": selected_color.get(),
                                                "time": time.time()}))
                self.add_notification("chỉnh sửa sự kiện lịch vào", f"ngày {date_str}")
            ovl.destroy()
        self.add_overlay_buttons(editor, ovl, save)

    def _cal_delete_event(self, fb_id, date_str):
        if self.role != "admin": return
        if messagebox.askyesno("Xác nhận xóa",
                               f"Bạn có chắc muốn xóa sự kiện này\nkhỏi ngày {date_str}?"):
            requests.delete(f"{URL_FB_BASE}list_calendar/{fb_id}.json")
            self.add_notification("xóa sự kiện lịch ở", f"ngày {date_str}")


    def filter_memories(self):
        keyword = self.search_var.get().strip().lower()
        data = self.slider_data["memories"]
        all_keys = sorted(data["data"].keys(),
                          key=lambda k: data["data"][k].get('time', 0), reverse=True)
        if not keyword:
            data["keys"] = all_keys; data["idx"] = 0
            self.render_slide("memories"); return
        matched = [k for k in all_keys
                   if keyword in data["data"][k].get("desc", "").lower()]
        if matched:
            data["keys"] = matched; data["idx"] = 0
            self.render_slide("memories")
        else:
            ui = self.slider_ui["memories"]
            ui["lbl_img"].config(image='',
                text=f'Không tìm thấy ảnh với từ khóa "{self.search_var.get().strip()}"')
            ui["lbl_desc"].config(text="")

    # ══════════════════════════════════════════════════════
    #  LOCAL STORAGE - PINS & FONT
    # ══════════════════════════════════════════════════════
    def load_pins(self):
        try:
            if os.path.exists(self.pin_file):
                with open(self.pin_file, 'r', encoding='utf-8') as f:
                    self.pinned_items = json.load(f)
        except: self.pinned_items = []

    def save_pins(self):
        try:
            with open(self.pin_file, 'w', encoding='utf-8') as f:
                json.dump(self.pinned_items, f, ensure_ascii=False)
        except: pass

    def load_font_settings(self):
        try:
            if os.path.exists(self.font_settings_file):
                with open(self.font_settings_file, 'r', encoding='utf-8') as f:
                    d = json.load(f)
                    self.font_family   = d.get("family", "Segoe UI")
                    self.font_size_base = d.get("size", 11)
        except: pass

    def save_font_settings(self):
        try:
            with open(self.font_settings_file, 'w', encoding='utf-8') as f:
                json.dump({"family": self.font_family, "size": self.font_size_base},
                          f, ensure_ascii=False)
        except: pass

    def get_font(self, size_offset=0, bold=False):
        sz = max(8, self.font_size_base + size_offset)
        style = "bold" if bold else ""
        return (self.font_family, sz, style) if style else (self.font_family, sz)

    # ══════════════════════════════════════════════════════
    #  🌤 THỜI TIẾT
    # ══════════════════════════════════════════════════════
    def fetch_weather(self):
        """Gọi wttr.in không cần API key, chạy ngầm."""
        def _fetch():
            try:
                city = self.weather_city.replace(" ", "+")
                url = f"https://wttr.in/{city}?format=j1"
                r = requests.get(url, timeout=8)
                d = r.json()
                cur = d["current_condition"][0]
                temp_c   = cur["temp_C"]
                desc_raw = cur["weatherDesc"][0]["value"]
                humidity = cur["humidity"]
                feels    = cur["FeelsLikeC"]
                wind     = cur["windspeedKmph"]
                # Map mô tả sang emoji
                desc_lower = desc_raw.lower()
                if "thunder" in desc_lower:   icon = "⛈"
                elif "rain" in desc_lower:     icon = "🌧"
                elif "drizzle" in desc_lower:  icon = "🌦"
                elif "cloud" in desc_lower:    icon = "⛅"
                elif "overcast" in desc_lower: icon = "☁"
                elif "fog" in desc_lower:      icon = "🌫"
                elif "snow" in desc_lower:     icon = "❄"
                elif "sunny" in desc_lower or "clear" in desc_lower: icon = "☀"
                else:                          icon = "🌤"
                self.weather_data = {
                    "temp": temp_c, "desc": desc_raw, "icon": icon,
                    "humidity": humidity, "feels": feels, "wind": wind
                }
                label_text = f"{icon} {temp_c}°C"
                self.root.after(0, lambda: self.weather_lbl.config(text=label_text))
            except:
                self.root.after(0, lambda: self.weather_lbl.config(text="🌤 --°C"))
        threading.Thread(target=_fetch, daemon=True).start()
        # Tự cập nhật mỗi 10 phút
        self.root.after(600_000, self.fetch_weather)

    def show_weather_detail(self):
        if not self.weather_data:
            messagebox.showinfo("Thời tiết", "Đang tải dữ liệu thời tiết...")
            return
        d = self.weather_data
        ovl = tk.Toplevel(self.root)
        ovl.title("Thời tiết")
        ovl.overrideredirect(True)
        ovl.attributes('-alpha', 0.97)
        ovl.configure(bg="#0F172A")
        w, h = 320, 260
        x = self.root.winfo_x() + self.root.winfo_width() - w - 20
        y = self.root.winfo_y() + 70
        ovl.geometry(f"{w}x{h}+{x}+{y}")
        ovl.bind("<FocusOut>", lambda e: ovl.destroy())

        tk.Label(ovl, text=f"{d['icon']}  {self.weather_city}",
                 font=("Segoe UI", 15, "bold"), fg="#38BDF8", bg="#0F172A").pack(pady=(16,4))
        tk.Label(ovl, text=f"{d['temp']}°C  —  {d['desc']}",
                 font=("Segoe UI", 13), fg="#F8FAFC", bg="#0F172A").pack()
        tk.Frame(ovl, bg="#334155", height=1).pack(fill="x", padx=20, pady=12)
        info_frame = tk.Frame(ovl, bg="#0F172A"); info_frame.pack()
        rows = [
            ("💧 Độ ẩm:", f"{d['humidity']}%"),
            ("🌡 Cảm giác:", f"{d['feels']}°C"),
            ("💨 Gió:", f"{d['wind']} km/h"),
        ]
        for label, val in rows:
            r = tk.Frame(info_frame, bg="#0F172A"); r.pack(fill="x", pady=3)
            tk.Label(r, text=label, font=("Segoe UI", 11), fg="#94A3B8",
                     bg="#0F172A", width=14, anchor="w").pack(side="left")
            tk.Label(r, text=val, font=("Segoe UI", 11, "bold"), fg="#F8FAFC",
                     bg="#0F172A").pack(side="left")

        # Đổi thành phố
        city_frame = tk.Frame(ovl, bg="#0F172A"); city_frame.pack(pady=(14,0))
        tk.Label(city_frame, text="Thành phố:", font=("Segoe UI", 9),
                 fg="#94A3B8", bg="#0F172A").pack(side="left")
        city_var = tk.StringVar(value=self.weather_city)
        city_entry = tk.Entry(city_frame, textvariable=city_var, font=("Segoe UI", 10),
                              bg="#1E293B", fg="white", bd=0, width=14,
                              insertbackground="white")
        city_entry.pack(side="left", padx=6, ipady=4)
        def change_city():
            self.weather_city = city_var.get().strip() or self.weather_city
            ovl.destroy()
            self.fetch_weather()
        tk.Button(city_frame, text="OK", font=("Segoe UI", 9, "bold"),
                  bg="#38BDF8", fg="#0F172A", bd=0, padx=8,
                  command=change_city).pack(side="left")
        tk.Button(ovl, text="Đóng", font=("Segoe UI", 9), bg="#334155", fg="white",
                  bd=0, padx=16, pady=4, command=ovl.destroy).pack(pady=(8,0))

    # ══════════════════════════════════════════════════════
    #  📌 GHIM NHANH — hiển thị đầu trang Thông Báo
    # ══════════════════════════════════════════════════════
    def pin_item(self, item_type, key, title, fb_node="", body=""):
        for p in self.pinned_items:
            if p.get("key") == key and p.get("type") == item_type:
                messagebox.showinfo("Ghim", "Mục này đã được ghim rồi!"); return
        self.pinned_items.insert(0, {"type": item_type, "key": key,
                                      "title": title, "body": body, "fb_node": fb_node})
        self.pinned_items = self.pinned_items[:20]
        self.save_pins()
        self._flash_pin_icon()

    def unpin_item(self, key, item_type):
        self.pinned_items = [p for p in self.pinned_items
                              if not (p["key"] == key and p["type"] == item_type)]
        self.save_pins()

    def _flash_pin_icon(self):
        self.pin_icon_lbl.config(fg="#FBBF24")
        self.root.after(700, lambda: self.pin_icon_lbl.config(fg="#FCD34D"))

    def _render_pinned_section(self):
        """Render khu vực ghim ở đầu trang Thông Báo."""
        if not hasattr(self, "pinned_section_frame"): return
        for w in self.pinned_section_frame.winfo_children(): w.destroy()
        card_bg = self.get_card_colors()[0]
        self.pinned_section_frame.config(bg=card_bg)

        if not self.pinned_items:
            self.pinned_section_frame.pack_forget()
            return

        self.pinned_section_frame.pack(fill="x", padx=24, pady=(0, 10), before=self.box_msg)

        TYPE_ICON = {"msg": "📢", "duty": "📅", "qa": "❓",
                     "achievements": "🏆", "memories": "📸",
                     "personal": "🏅", "calendar": "🗓"}
        TYPE_PAGE = {"msg": "tb", "duty": "tn", "qa": "qa",
                     "achievements": "tt", "memories": "kn",
                     "personal": "cn", "calendar": "lich"}

        # Header
        head = tk.Frame(self.pinned_section_frame, bg="#92400E", pady=8)
        head.pack(fill="x")
        tk.Label(head, text="📌 ĐÃ GHIM", bg="#92400E", fg="#FEF3C7",
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=14)
        tk.Label(head, text="(Bấm ✕ để bỏ ghim)", bg="#92400E", fg="#D97706",
                 font=("Segoe UI", 9)).pack(side="left")

        # Từng mục ghim
        body_frame = tk.Frame(self.pinned_section_frame, bg="#FFFBEB",
                              highlightbackground="#D97706", highlightthickness=1)
        body_frame.pack(fill="x")

        for p in self.pinned_items:
            icon  = TYPE_ICON.get(p["type"], "📌")
            page  = TYPE_PAGE.get(p["type"], "tb")
            row   = tk.Frame(body_frame, bg="#FFFBEB", pady=7, padx=14)
            row.pack(fill="x")
            tk.Frame(body_frame, bg="#FDE68A", height=1).pack(fill="x", padx=10)

            left = tk.Frame(row, bg="#FFFBEB"); left.pack(side="left", fill="x", expand=True)
            title_lbl = tk.Label(left, text=f"{icon}  {p['title']}",
                                 bg="#FFFBEB", fg="#92400E",
                                 font=("Segoe UI", 11, "bold"),
                                 cursor="hand2", anchor="w", justify="left")
            title_lbl.pack(anchor="w")
            title_lbl.bind("<Button-1>", lambda e, pg=page: self.show_page(pg))

            if p.get("body"):
                tk.Label(left, text=p["body"][:80] + ("..." if len(p.get("body","")) > 80 else ""),
                         bg="#FFFBEB", fg="#B45309", font=("Segoe UI", 10),
                         anchor="w", justify="left").pack(anchor="w", pady=(2, 0))

            unpin_btn = tk.Label(row, text=" ✕ ", bg="#FFFBEB", fg="#D97706",
                                 font=("Segoe UI", 12, "bold"), cursor="hand2")
            unpin_btn.pack(side="right")
            unpin_btn.bind("<Button-1>",
                lambda e, k=p["key"], t=p["type"]: self.unpin_item(k, t))

    def show_pinned_popup(self):
        """Popup danh sách ghim — bấm tên để chuyển trang, ✕ để bỏ ghim."""
        # Nếu popup đang mở thì đóng lại
        if hasattr(self, "_pin_popup") and self._pin_popup.winfo_exists():
            self._pin_popup.destroy(); return

        t = self.get_current_theme()
        base = self.get_base_colors()
        src = t if t else base
        hbg = src["header_bg"]
        hfg = src.get("header_clock_fg", "#F8FAFC")
        accent = src.get("bell_fg", "#FCD34D")

        pop = tk.Toplevel(self.root)
        pop.overrideredirect(True)
        pop.attributes('-alpha', 0.97)
        pop.configure(bg=hbg)
        w, h = 380, 460
        x = self.root.winfo_x() + self.root.winfo_width() - w - 24
        y = self.root.winfo_y() + 68
        pop.geometry(f"{w}x{h}+{x}+{y}")
        self._pin_popup = pop

        # Header popup
        top_bar = tk.Frame(pop, bg=hbg, pady=10); top_bar.pack(fill="x")
        tk.Label(top_bar, text="📌 DANH SÁCH GHIM", font=("Segoe UI", 12, "bold"),
                 fg=accent, bg=hbg).pack(side="left", padx=16)
        close_btn = tk.Label(top_bar, text=" ✕ ", font=("Segoe UI", 13, "bold"),
                             fg=hfg, bg=hbg, cursor="hand2")
        close_btn.pack(side="right", padx=8)
        close_btn.bind("<Button-1>", lambda e: pop.destroy())
        tk.Frame(pop, bg=accent, height=2).pack(fill="x")

        # Scroll area
        canvas = tk.Canvas(pop, bg=hbg, highlightthickness=0)
        sb = ttk.Scrollbar(pop, orient="vertical", command=canvas.yview)
        sf = tk.Frame(canvas, bg=hbg)
        canvas.create_window((0, 0), window=sf, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        sf.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        TYPE_ICON = {"msg":"📢","duty":"📅","qa":"❓","achievements":"🏆",
                     "memories":"📸","personal":"🏅","calendar":"🗓"}
        TYPE_PAGE = {"msg":"tb","duty":"tn","qa":"qa","achievements":"tt",
                     "memories":"kn","personal":"cn","calendar":"lich"}

        if not self.pinned_items:
            tk.Label(sf, text="Chưa có mục nào được ghim.\nBấm 📌 trên thông báo để ghim!",
                     bg=hbg, fg=hfg, font=("Segoe UI", 10), justify="center").pack(pady=30, padx=20)
        else:
            for p in self.pinned_items:
                icon = TYPE_ICON.get(p["type"], "📌")
                pg   = TYPE_PAGE.get(p["type"], "tb")

                row = tk.Frame(sf, bg=hbg, pady=10, padx=14); row.pack(fill="x")
                tk.Frame(sf, bg=accent, height=1).pack(fill="x", padx=12)

                left = tk.Frame(row, bg=hbg); left.pack(side="left", fill="x", expand=True)
                title_lbl = tk.Label(left, text=f"{icon}  {p['title']}",
                                     bg=hbg, fg=hfg, font=("Segoe UI", 11, "bold"),
                                     wraplength=270, justify="left", cursor="hand2", anchor="w")
                title_lbl.pack(anchor="w")
                title_lbl.bind("<Button-1>",
                    lambda e, pg_=pg: [pop.destroy(), self.show_page(pg_)])

                if p.get("body"):
                    body_txt = p["body"][:70] + ("…" if len(p.get("body","")) > 70 else "")
                    tk.Label(left, text=body_txt, bg=hbg,
                             fg=src.get("header_status_fg", "#94A3B8"),
                             font=("Segoe UI", 9), anchor="w", justify="left",
                             wraplength=270).pack(anchor="w", pady=(2,0))

                unpin_btn = tk.Label(row, text=" 🗑 ", bg=hbg,
                                     fg="#EF4444", font=("Segoe UI", 12), cursor="hand2")
                unpin_btn.pack(side="right")
                unpin_btn.bind("<Button-1>",
                    lambda e, k=p["key"], tp=p["type"]: [
                        self.unpin_item(k, tp),
                        pop.destroy(),
                        self.show_pinned_popup()
                    ])

        # Đóng khi click ra ngoài
        pop.bind("<FocusOut>", lambda e: pop.destroy() if pop.winfo_exists() else None)

    # ══════════════════════════════════════════════════════
    #  ❓ HỎI ĐÁP Q&A — bố cục như Trực Nhật, nút quản lý thấy rõ
    # ══════════════════════════════════════════════════════
    def _build_page_qa(self, parent):
        self._page_title(parent, "❓ Hỏi Đáp Q&A")
        card_bg, txt_pri, txt_sec = self.get_card_colors()
        inp_bg  = "#FFFFFF" if not self.dark_mode else "#1E293B"
        inp_fg  = "#1E293B" if not self.dark_mode else "#F8FAFC"
        sep_clr = "#E2E8F0" if not self.dark_mode else "#334155"
        t    = self.get_current_theme()
        base = self.get_base_colors()
        src  = t if t else base
        # Q&A: đổi màu theo theme đặc biệt, dark mode giữ #1D4ED8
        if t:
            QA_BLUE = t.get("qa_bg", "#1D4ED8")
            QA_BTN  = t.get("qa_btn", "#374151")
        else:
            QA_BLUE = "#1D4ED8"
            QA_BTN  = "#374151"

        # ── Outer wrapper ──────────────────────────────────
        box = tk.Frame(parent, bg=card_bg, highlightbackground=CARD_BORDER, highlightthickness=1)
        box.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.qa_box = box

        # ══ HEADER BAR (xanh đậm như ảnh 2) ══════════════
        hf = tk.Frame(box, bg=QA_BLUE, pady=0); hf.pack(fill="x")
        self.qa_hf = hf

        # Left side: icon + title + subtitle
        left_hf = tk.Frame(hf, bg=QA_BLUE); left_hf.pack(side="left", padx=16, pady=10)
        tk.Label(left_hf, text="?", bg="#FFFFFF", fg=QA_BLUE,
                 font=("Segoe UI", 13, "bold"), width=2, pady=1).pack(side="left", padx=(0, 10))
        title_col = tk.Frame(left_hf, bg=QA_BLUE); title_col.pack(side="left")
        lbl_h = tk.Label(title_col, text="HỎI ĐÁP LỚP 10A1",
                         bg=QA_BLUE, fg="white", font=("Segoe UI", 13, "bold"))
        lbl_h.pack(anchor="w")
        self.qa_h_lbl = lbl_h
        self.qa_subtitle_lbl = tk.Label(title_col, text="Questions & Answers — Hỏi Đáp",
                                        bg=QA_BLUE, fg=src.get("header_status_fg", "#93C5FD"),
                                        font=("Segoe UI", 8))
        self.qa_subtitle_lbl.pack(anchor="w")

        # Right side: login + user + manage
        right_hf = tk.Frame(hf, bg=QA_BLUE); right_hf.pack(side="right", padx=12, pady=10)

        # Manage TV button (icon style)
        manage_pill = tk.Frame(right_hf, bg=QA_BTN, padx=1, pady=1)
        manage_pill.pack(side="right", padx=(6, 0))
        self.qa_manage_btn = tk.Label(manage_pill, text="👥 Quản lý TV",
                                      bg=QA_BTN, fg="white",
                                      font=("Segoe UI", 9, "bold"),
                                      cursor="hand2", padx=10, pady=4)
        self.qa_manage_btn.pack()
        self.qa_manage_btn.bind("<Button-1>", lambda e: self.show_qa_member_manager())
        self.qa_manage_btn.bind("<Enter>",  lambda e: [manage_pill.config(bg="#4B5563"), self.qa_manage_btn.config(bg="#4B5563")])
        self.qa_manage_btn.bind("<Leave>",  lambda e: [manage_pill.config(bg=QA_BTN), self.qa_manage_btn.config(bg=QA_BTN)])

        # User label
        self.qa_user_lbl = tk.Label(right_hf, text="", bg=QA_BLUE, fg="#FDE047",
                                    font=("Segoe UI", 9, "bold"))
        self.qa_user_lbl.pack(side="right", padx=(6, 6))

        # Login/logout button
        login_pill = tk.Frame(right_hf, bg=QA_BTN, padx=1, pady=1)
        login_pill.pack(side="right", padx=(0, 4))
        self.qa_login_btn = tk.Label(login_pill, text="👤 Đăng nhập",  # Sửa text ban đầu
                                     bg=QA_BTN, fg="white",
                                     font=("Segoe UI", 9, "bold"),
                                     cursor="hand2", padx=10, pady=4)
        self.qa_login_btn.pack()
        self.qa_login_btn.bind("<Button-1>", lambda e: self.show_qa_login())  # Bind đăng nhập

        # ══ ASK QUESTION PANEL ══════════════════════════════
        ask_outer = tk.Frame(box, bg=card_bg, pady=0)
        ask_outer.pack(fill="x", padx=16, pady=(12, 0))
        self.qa_ask_frame = ask_outer

        lbl_ask_row = tk.Frame(ask_outer, bg=card_bg); lbl_ask_row.pack(fill="x", pady=(0, 6))
        self.qa_lbl_ask_row = lbl_ask_row
        self.qa_ask_label = tk.Label(lbl_ask_row, text="Đặt câu hỏi mới",
                                      bg=card_bg, fg=txt_pri, font=("Segoe UI", 11, "bold"))
        self.qa_ask_label.pack(side="left")
        tk.Frame(lbl_ask_row, bg=sep_clr, height=1).pack(fill="x", pady=(8, 0))

        entry_row = tk.Frame(ask_outer, bg=card_bg); entry_row.pack(fill="x", pady=(0, 10))
        self.qa_entry_row = entry_row
        entry_border = tk.Frame(entry_row, bg=QA_BLUE, padx=1, pady=1)
        entry_border.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.qa_entry = tk.Entry(entry_border, font=("Segoe UI", 11),
                                 bg=inp_bg, fg=inp_fg, bd=0, relief="flat",
                                 insertbackground=inp_fg)
        self.qa_entry.pack(fill="x", ipady=7, padx=8)

        send_btn = tk.Button(entry_row, text="📤 Gửi câu hỏi",
                  font=("Segoe UI", 10, "bold"), bg=QA_BLUE, fg="white",
                  bd=0, padx=16, pady=8, relief="flat",
                  activebackground=QA_BTN, activeforeground="white",
                  cursor="hand2", command=self.submit_qa_question)
        send_btn.pack(side="right")
        send_btn.bind("<Enter>", lambda e: send_btn.config(bg=QA_BTN))
        send_btn.bind("<Leave>", lambda e: send_btn.config(bg=QA_BLUE))
        self.qa_send_btn = send_btn

        # Divider
        tk.Frame(box, bg=sep_clr, height=1).pack(fill="x", padx=16, pady=(4, 0))

        # ══ LIST HEADER ════════════════════════════════════
        list_hdr = tk.Frame(box, bg=card_bg, pady=8, padx=16); list_hdr.pack(fill="x")
        self.qa_list_hdr = list_hdr
        self.qa_list_icon_lbl = tk.Label(list_hdr, text="💬", bg=card_bg, fg=QA_BLUE,
                                         font=("Segoe UI", 13))
        self.qa_list_icon_lbl.pack(side="left", padx=(0, 6))
        self.qa_list_header_lbl = tk.Label(list_hdr, text="Danh sách câu hỏi",
                                            bg=card_bg, fg=txt_pri,
                                            font=("Segoe UI", 12, "bold"))
        self.qa_list_header_lbl.pack(side="left")
        list_outer = tk.Frame(box, bg=card_bg); list_outer.pack(fill="both", expand=True)
        self.qa_list_outer = list_outer
        self.qa_canvas = tk.Canvas(list_outer, bg=card_bg, highlightthickness=0)  # Lưu canvas
        qa_sb = ttk.Scrollbar(list_outer, orient="vertical", command=self.qa_canvas.yview)
        self.qa_list_frame = tk.Frame(self.qa_canvas, bg=card_bg)
        self.qa_canvas.create_window((0, 0), window=self.qa_list_frame, anchor="nw")
        self.qa_canvas.configure(yscrollcommand=qa_sb.set)
        self.qa_canvas.pack(side="left", fill="both", expand=True)
        qa_sb.pack(side="right", fill="y")
        self.qa_list_frame.bind("<Configure>",
            lambda e: self.qa_canvas.configure(scrollregion=self.qa_canvas.bbox("all")))
        self.qa_canvas.bind("<Configure>",
            lambda e: self.qa_canvas.itemconfig(self.qa_canvas.find_all()[0] if self.qa_canvas.find_all() else 1,
                                           width=e.width))

    def _update_qa_theme(self):
        """Cập nhật giao diện Q&A khi theme/dark mode thay đổi."""
        if not hasattr(self, 'qa_box') or not self.qa_box.winfo_exists():
            return
        t = self.get_current_theme()
        base = self.get_base_colors()
        src = t if t else base
        card_bg, txt_pri, txt_sec = self.get_card_colors()
        if t:
            qa_clr = t.get("qa_bg", "#1D4ED8")
            qa_btn = t.get("qa_btn", "#374151")
        else:
            qa_clr = "#1D4ED8"
            qa_btn = "#374151"
        inp_bg = "#0F172A" if self.dark_mode else "#FFFFFF"
        inp_fg = "#FFFFFF" if self.dark_mode else "#1E293B"
        sep_clr = "#334155" if self.dark_mode else "#E2E8F0"

        # Header
        self.qa_hf.config(bg=qa_clr)
        self.qa_h_lbl.config(bg=qa_clr)
        self.qa_user_lbl.config(bg=qa_clr)
        for child in self.qa_hf.winfo_children():
            try: child.config(bg=qa_clr)
            except: pass
            for sub in child.winfo_children():
                try: sub.config(bg=qa_clr)
                except: pass
        # Cập nhật nút login và manage
        self.qa_login_btn.config(bg=qa_btn)
        self.qa_manage_btn.config(bg=qa_btn)
        # Cập nhật subtitle
        if hasattr(self, 'qa_subtitle_lbl'):
            self.qa_subtitle_lbl.config(fg=src.get("header_status_fg", "#93C5FD"))

        # Ask panel
        self.qa_ask_frame.config(bg=card_bg)
        if hasattr(self, 'qa_ask_label'):
            self.qa_ask_label.config(bg=card_bg, fg=txt_pri)
        # Cập nhật các frame con
        if hasattr(self, 'qa_lbl_ask_row'):
            self.qa_lbl_ask_row.config(bg=card_bg)
        if hasattr(self, 'qa_entry_row'):
            self.qa_entry_row.config(bg=card_bg)
        # Cập nhật entry
        if self.qa_entry:
            self.qa_entry.config(bg=inp_bg, fg=inp_fg, insertbackground=inp_fg)
        if self.qa_send_btn:
            self.qa_send_btn.config(bg=qa_clr, activebackground=qa_btn)

        # List header
        if hasattr(self, 'qa_list_hdr'):
            self.qa_list_hdr.config(bg=card_bg)
        if hasattr(self, 'qa_list_icon_lbl'):
            self.qa_list_icon_lbl.config(bg=card_bg, fg=qa_clr)
        if hasattr(self, 'qa_list_header_lbl'):
            self.qa_list_header_lbl.config(bg=card_bg, fg=txt_pri)
        if hasattr(self, 'qa_list_outer'):
            self.qa_list_outer.config(bg=card_bg)
        if hasattr(self, 'qa_canvas'):
            self.qa_canvas.config(bg=card_bg)

        # Render lại danh sách câu hỏi
        self.render_qa_list(self.last_qa_data)

    def show_qa_login(self):
        """Đăng nhập Q&A bằng cách chọn tên từ danh sách thành viên lớp."""
        ovl, editor = self.create_overlay_base(height_ratio=0.60)
        tk.Label(editor, text="CHỌN TÊN THÀNH VIÊN", fg="#A78BFA", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 8))
        tk.Label(editor, text="Chọn tên của bạn trong danh sách lớp để tham gia Q&A:",
                 bg="#16213E", fg="#94A3B8", font=("Segoe UI", 10)).pack(pady=(0, 10))

        # Lấy danh sách thành viên từ Firebase (list_personal) hoặc qa_members
        members = []
        # Ưu tiên lấy từ qa_members (admin quản lý riêng)
        qa_members = {}
        try:
            r = requests.get(f"{URL_FB_BASE}qa_members.json", timeout=5)
            qa_members = r.json() or {}
        except: pass

        if qa_members:
            members = sorted([v.get("name","") for v in qa_members.values() if v.get("name")])
        else:
            # Fallback: lấy từ list_personal
            for v in (self.last_data.get("list_personal") or {}).values():
                n = v.get("name", "")
                if n and n not in members:
                    members.append(n)
            members = sorted(members)

        if not members:
            tk.Label(editor, text="⚠ Chưa có danh sách thành viên.\nAdmin hãy bấm nút\n👥 Quản lý thành viên\ntrong tab Q&A để thêm tên.",
                     bg="#16213E", fg="#FDE047", font=("Segoe UI", 11),
                     justify="center").pack(pady=16)
            tk.Button(editor, text="Đóng", bg="#475569", fg="white",
                      font=("Segoe UI", 11, "bold"), bd=0, padx=20, pady=8,
                      command=ovl.destroy).pack(pady=10)
            return

        # Search/filter box
        search_var = tk.StringVar()
        search_entry = tk.Entry(editor, textvariable=search_var,
                                font=("Segoe UI", 11), bg="#0F172A", fg="white",
                                bd=0, insertbackground="white")
        search_entry.pack(fill="x", ipady=7, pady=(0, 8))
        search_entry.insert(0, "🔍 Tìm tên...")
        search_entry.bind("<FocusIn>",
            lambda e: search_entry.delete(0, "end") if search_entry.get().startswith("🔍") else None)

        # Listbox + scrollbar
        list_frame = tk.Frame(editor, bg="#16213E"); list_frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical")
        listbox = tk.Listbox(list_frame, font=("Segoe UI", 12), bg="#0F172A", fg="white",
                             selectbackground="#7C3AED", selectforeground="white",
                             bd=0, highlightthickness=0, activestyle="none",
                             yscrollcommand=scrollbar.set, height=8)
        scrollbar.config(command=listbox.yview)
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def refresh_list(*args):
            kw = search_var.get().strip().lower()
            listbox.delete(0, "end")
            for m in members:
                if not kw or kw in m.lower() or kw == "🔍 tìm tên...":
                    listbox.insert("end", f"  {m}")
        refresh_list()
        search_var.trace_add("write", refresh_list)

        msg_lbl = tk.Label(editor, text="", bg="#16213E", fg="#EF4444",
                           font=("Segoe UI", 10))
        msg_lbl.pack(pady=(6, 0))

        def do_select():
            sel = listbox.curselection()
            if not sel:
                msg_lbl.config(text="⚠ Vui lòng chọn tên của bạn!"); return
            name = listbox.get(sel[0]).strip()
            self.qa_user = {"username": name.lower(), "display": name, "key": name}
            self.qa_user_lbl.config(text=f"👤 {name}")
            self.qa_login_btn.config(text="🚪 Đăng xuất")
            self.qa_login_btn.bind("<Button-1>", lambda e: self.qa_logout())
            ovl.destroy()
            self.render_qa_list(self.last_qa_data)

        self.add_overlay_buttons(editor, ovl, do_select)

    def qa_logout(self):
        self.qa_user = None
        self.qa_user_lbl.config(text="")
        self.qa_login_btn.config(text="👤 Đăng nhập")
        self.qa_login_btn.bind("<Button-1>", lambda e: self.show_qa_login())

    def show_qa_member_manager(self):
        """Popup quản lý danh sách thành viên Q&A — chỉ admin."""
        if self.role != "admin":
            messagebox.showwarning("Q&A", "Chỉ Admin mới có thể quản lý thành viên!"); return
        ovl, editor = self.create_overlay_base(height_ratio=0.68)
        tk.Label(editor, text="👥 QUẢN LÝ THÀNH VIÊN Q&A", fg="#A78BFA", bg="#16213E",
                 font=("Segoe UI", 15, "bold")).pack(pady=(0, 8))
        tk.Label(editor, text="Học sinh sẽ chọn tên này khi tham gia Q&A",
                 bg="#16213E", fg="#94A3B8", font=("Segoe UI", 9)).pack(pady=(0, 10))

        # Listbox
        list_frame = tk.Frame(editor, bg="#16213E"); list_frame.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(list_frame, orient="vertical")
        lb = tk.Listbox(list_frame, font=("Segoe UI", 12), bg="#0F172A", fg="white",
                        selectbackground="#7C3AED", selectforeground="white",
                        bd=0, highlightthickness=0, activestyle="none",
                        yscrollcommand=sb.set, height=10)
        sb.config(command=lb.yview)
        lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        mem_fb_keys = {}
        def load():
            lb.delete(0, "end"); mem_fb_keys.clear()
            try:
                r = requests.get(f"{URL_FB_BASE}qa_members.json", timeout=5)
                d = r.json() or {}
                for fk, fv in sorted(d.items(), key=lambda x: x[1].get("name", "")):
                    n = fv.get("name", "")
                    if n:
                        lb.insert("end", f"  {n}")
                        mem_fb_keys[n] = fk
            except: pass
        load()

        # Nhập tên mới
        add_row = tk.Frame(editor, bg="#16213E"); add_row.pack(fill="x", pady=(10, 0))
        e_name = tk.Entry(add_row, font=("Segoe UI", 12), bg="#0F172A", fg="white",
                          bd=0, insertbackground="white")
        e_name.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        e_name.insert(0, "Nhập tên thành viên...")
        e_name.bind("<FocusIn>",
            lambda e: e_name.delete(0, "end") if e_name.get().startswith("Nhập") else None)
        e_name.bind("<Return>", lambda e: add_member())

        def add_member():
            name = e_name.get().strip()
            if not name or name.startswith("Nhập"): return
            requests.post(f"{URL_FB_BASE}qa_members.json",
                          data=json.dumps({"name": name, "time": time.time()}))
            e_name.delete(0, "end")
            load()

        def remove_member():
            sel = lb.curselection()
            if not sel: return
            name = lb.get(sel[0]).strip()
            fk = mem_fb_keys.get(name)
            if fk and messagebox.askyesno("Xóa", f"Xóa thành viên '{name}'?"):
                requests.delete(f"{URL_FB_BASE}qa_members/{fk}.json")
                load()

        tk.Button(add_row, text="➕ Thêm", font=("Segoe UI", 10, "bold"),
                  bg="#7C3AED", fg="white", bd=0, padx=14, pady=6,
                  command=add_member).pack(side="left")

        btn_row = tk.Frame(editor, bg="#16213E"); btn_row.pack(fill="x", pady=(8, 0))
        tk.Button(btn_row, text="🗑 Xóa đã chọn", font=("Segoe UI", 10, "bold"),
                  bg="#EF4444", fg="white", bd=0, padx=14, pady=7,
                  command=remove_member).pack(side="left", padx=(0, 10))
        tk.Button(btn_row, text="✅ Đóng", font=("Segoe UI", 10, "bold"),
                  bg="#475569", fg="white", bd=0, padx=14, pady=7,
                  command=ovl.destroy).pack(side="right")

    def submit_qa_question(self):
        if not self.qa_user:
            messagebox.showinfo("Q&A", "Vui lòng đăng nhập để đặt câu hỏi!")
            self.show_qa_login(); return
        q_text = self.qa_entry.get().strip()
        if not q_text:
            messagebox.showwarning("Q&A", "Vui lòng nhập câu hỏi!"); return
        data = {
            "question": q_text,
            "author":   self.qa_user["display"],
            "author_key": self.qa_user["key"],
            "time":     time.time(),
            "answers":  {},
            "pinned":   False,
        }
        requests.post(f"{URL_FB_BASE}qa_questions.json", data=json.dumps(data))
        self.qa_entry.delete(0, "end")

    def render_qa_list(self, data):
        self.last_qa_data = data or {}
        if not hasattr(self, "qa_list_frame") or not self.qa_list_frame.winfo_exists():
            return
        for w in self.qa_list_frame.winfo_children(): w.destroy()
        card_bg, txt_pri, txt_sec = self.get_card_colors()
        self.qa_list_frame.config(bg=card_bg)

        # Màu sắc theo dark/light/theme
        _t   = self.get_current_theme()
        _b   = self.get_base_colors()
        # qa_clr: theo theme đặc biệt, dark mode/thường giữ xanh
        if _t:
            qa_clr = _t.get("qa_bg", "#1D4ED8")
            qa_btn = _t.get("qa_btn", "#374151")
        else:
            qa_clr = "#1D4ED8"
            qa_btn = "#374151"
        ans_bg     = card_bg
        brd_norm   = "#334155" if self.dark_mode else (_t.get("card_border", "#E2E8F0") if _t else "#E2E8F0")
        ans_border = brd_norm
        ans_fg     = txt_sec
        inp_bg     = "#FFFFFF" if not self.dark_mode else "#0F172A"
        inp_fg     = "#1E293B" if not self.dark_mode else "#F8FAFC"
        brd_pin    = "#F59E0B"
        pin_card   = "#FFFBEB" if not self.dark_mode else "#1C1505"

        if not data:
            empty_frame = tk.Frame(self.qa_list_frame, bg=card_bg)
            empty_frame.pack(expand=True, pady=50)
            tk.Label(empty_frame, text="💬",
                     bg=card_bg, fg="#DDD6FE", font=("Segoe UI", 40)).pack()
            tk.Label(empty_frame, text="Chưa có câu hỏi nào.",
                     bg=card_bg, fg="#A78BFA", font=("Segoe UI", 13, "bold")).pack(pady=(8, 4))
            tk.Label(empty_frame, text="Hãy là người đầu tiên đặt câu hỏi! 🚀",
                     bg=card_bg, fg=txt_sec, font=("Segoe UI", 10)).pack()
            return

        sorted_keys = sorted(data.keys(), key=lambda k: (
            -int(data[k].get("pinned", False)), -data[k].get("time", 0)))

        for idx, qk in enumerate(sorted_keys):
            q = data[qk]
            is_pinned = q.get("pinned", False)
            answers   = q.get("answers", {}) or {}
            ans_count = len(answers)

            # Màu viền + nền card theo pinned
            if is_pinned:
                brd_clr  = brd_pin
                top_clr  = "#F59E0B"
                c_bg     = pin_card
            else:
                brd_clr  = brd_norm
                top_clr  = qa_clr
                c_bg     = card_bg

            # Wrapper card (border)
            wrap = tk.Frame(self.qa_list_frame, bg=brd_clr, padx=2, pady=2)
            wrap.pack(fill="x", padx=16, pady=(8, 2))

            card = tk.Frame(wrap, bg=c_bg)
            card.pack(fill="both", expand=True)

            # Dải màu trên cùng card (accent top border)
            tk.Frame(card, bg=top_clr, height=3).pack(fill="x")

            body = tk.Frame(card, bg=c_bg, padx=14, pady=10); body.pack(fill="both", expand=True)

            # ── Dòng tiêu đề câu hỏi ──────────────────────
            head = tk.Frame(body, bg=c_bg); head.pack(fill="x")

            # Số thứ tự / ghim badge
            if is_pinned:
                badge_txt = "📌 GHIM"
                badge_bg  = "#F59E0B"
            else:
                badge_txt = f"#{idx+1}"
                badge_bg  = qa_clr
            tk.Label(head, text=f" {badge_txt} ", bg=badge_bg, fg="white",
                     font=("Segoe UI", 8, "bold"),
                     padx=4, pady=1).pack(side="left", padx=(0, 8))

            tk.Label(head, text=q.get("question", ""),
                     bg=c_bg, fg=txt_pri, font=("Segoe UI", 12, "bold"),
                     wraplength=600, justify="left", anchor="w"
                     ).pack(side="left", fill="x", expand=True)

            # Admin/Author actions (bên phải) - cho phép cả admin và tác giả xóa
            can_delete = self.role == "admin" or (self.qa_user and self.qa_user.get("key") == q.get("author_key"))
            if can_delete:
                af = tk.Frame(head, bg=c_bg); af.pack(side="right", padx=(8, 0))
                # Nút ghim vẫn chỉ dành cho admin
                if self.role == "admin":
                    pin_txt = "📌 Bỏ ghim" if is_pinned else "📌 Ghim"
                    pl = tk.Label(af, text=pin_txt, bg=c_bg,
                                  fg="#F59E0B" if is_pinned else qa_clr,
                                  font=("Segoe UI", 9, "bold"), cursor="hand2")
                    pl.pack(side="left", padx=4)
                    pl.bind("<Button-1>",
                        lambda e, k=qk, v=is_pinned:
                        requests.patch(f"{URL_FB_BASE}qa_questions/{k}.json",
                                       data=json.dumps({"pinned": not v})))
                # Nút xóa (cho admin và tác giả)
                dl = tk.Label(af, text="🗑", bg=c_bg, fg="#EF4444",
                              font=("Segoe UI", 11), cursor="hand2")
                dl.pack(side="left", padx=4)
                dl.bind("<Button-1>",
                    lambda e, k=qk:
                    [messagebox.askyesno("Xóa", "Xóa câu hỏi này?") and
                     requests.delete(f"{URL_FB_BASE}qa_questions/{k}.json")])

            # ── Meta row (tác giả + thời gian + badge trả lời) ──
            meta_row = tk.Frame(body, bg=c_bg); meta_row.pack(fill="x", pady=(4, 6))
            ts = datetime.fromtimestamp(q.get("time", 0)).strftime("%d/%m %H:%M")
            tk.Label(meta_row, text=f"👤 {q.get('author','Ẩn danh')}",
                     bg=c_bg, fg=txt_sec, font=("Segoe UI", 9, "bold")).pack(side="left")
            tk.Label(meta_row, text=f"  •  🕒 {ts}",
                     bg=c_bg, fg=txt_sec, font=("Segoe UI", 9)).pack(side="left")

            # Badge số câu trả lời
            if ans_count > 0:
                tk.Label(meta_row, text=f" 💬 {ans_count} trả lời ",
                         bg=qa_clr, fg="white",
                         font=("Segoe UI", 8, "bold"),
                         padx=5, pady=1).pack(side="left", padx=8)

            # Ghim vào pin sidebar (cho tất cả mọi người)
            pin_q_lbl = tk.Label(meta_row, text="📌", bg=c_bg, fg="#94A3B8",
                                 font=("Segoe UI", 10), cursor="hand2")
            pin_q_lbl.pack(side="right", padx=4)
            pin_q_lbl.bind("<Button-1>",
                lambda e, k=qk, ttl=q.get("question","")[:40]:
                self.pin_item("qa", k, ttl, "qa_questions"))

            # ── Danh sách câu trả lời ──────────────────────
            if answers:
                ans_frame = tk.Frame(body, bg=ans_bg,
                                     highlightbackground=ans_border,
                                     highlightthickness=1,
                                     padx=12, pady=8)
                ans_frame.pack(fill="x", pady=(2, 8))

                tk.Label(ans_frame, text="💬 Câu trả lời:",
                         bg=ans_bg, fg=ans_fg,
                         font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 4))

                for ak, av in sorted(answers.items(), key=lambda x: x[1].get("time", 0)):
                    ar = tk.Frame(ans_frame, bg=ans_bg); ar.pack(fill="x", pady=3)

                    author_name = av.get('author', '?')
                    initials = author_name[0].upper() if author_name else "?"
                    av_lbl = tk.Label(ar, text=initials,
                                      bg=qa_clr, fg="white",
                                      font=("Segoe UI", 9, "bold"),
                                      width=2, pady=1)
                    av_lbl.pack(side="left", padx=(0, 6))

                    ans_content = tk.Frame(ar, bg=ans_bg); ans_content.pack(side="left", fill="x", expand=True)
                    tk.Label(ans_content, text=f"{author_name}:",
                             bg=ans_bg, fg=ans_fg,
                             font=("Segoe UI", 9, "bold")).pack(anchor="w")
                    tk.Label(ans_content, text=av.get("text", ""),
                             bg=ans_bg, fg=txt_pri,
                             font=("Segoe UI", 10),
                             wraplength=580, justify="left").pack(anchor="w")

                    # Nút xóa câu trả lời cho admin và tác giả
                    can_delete_ans = self.role == "admin" or (self.qa_user and self.qa_user.get("key") == av.get("author_key",""))
                    if can_delete_ans:
                        dl2 = tk.Label(ar, text="✕", bg=ans_bg, fg="#EF4444",
                                       font=("Segoe UI", 9, "bold"), cursor="hand2")
                        dl2.pack(side="right", padx=4)
                        dl2.bind("<Button-1>",
                            lambda e, qk_=qk, ak_=ak:
                            requests.delete(f"{URL_FB_BASE}qa_questions/{qk_}/answers/{ak_}.json"))

            # ── Ô trả lời ──────────────────────────────────
            if self.qa_user:
                ans_row = tk.Frame(body, bg=c_bg, pady=4); ans_row.pack(fill="x")
                tk.Frame(ans_row, bg=qa_clr, width=3).pack(side="left", fill="y", padx=(0, 8))
                ans_entry = tk.Entry(ans_row, font=("Segoe UI", 10),
                                     bg=inp_bg, fg=inp_fg,
                                     bd=0, relief="flat",
                                     insertbackground=inp_fg,
                                     highlightbackground="#DDD6FE",
                                     highlightcolor=qa_clr,
                                     highlightthickness=1)
                ans_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
                ans_entry.insert(0, "Nhập câu trả lời...")
                ans_entry.bind("<FocusIn>",
                    lambda e, ent=ans_entry: ent.delete(0, "end")
                    if ent.get() == "Nhập câu trả lời..." else None)
                rep_btn = tk.Button(ans_row, text="↩ Trả lời",
                          font=("Segoe UI", 9, "bold"), bg=qa_clr, fg="white",
                          bd=0, padx=12, pady=6, activebackground=qa_btn,
                          cursor="hand2",
                          command=lambda k=qk, ent=ans_entry: self._post_qa_answer(k, ent))
                rep_btn.pack(side="right")
                rep_btn.bind("<Enter>", lambda e, b=rep_btn, c=qa_btn: b.config(bg=c))
                rep_btn.bind("<Leave>", lambda e, b=rep_btn, c=qa_clr: b.config(bg=c))

            # Đường kẻ ngang nhỏ phân cách
            tk.Frame(self.qa_list_frame, bg=brd_norm, height=1).pack(fill="x", padx=16, pady=(0, 2))

    def _post_qa_answer(self, question_key, entry_widget):
        text = entry_widget.get().strip()
        if not text or text == "Nhập câu trả lời...": return
        if not self.qa_user:
            messagebox.showinfo("Q&A", "Vui lòng đăng nhập trước!"); return
        data = {"text": text, "author": self.qa_user["display"],
                "author_key": self.qa_user["key"], "time": time.time()}
        requests.post(f"{URL_FB_BASE}qa_questions/{question_key}/answers.json",
                      data=json.dumps(data))
        entry_widget.delete(0, "end")

    # ══════════════════════════════════════════════════════
    #  🔠 CÀI ĐẶT FONT / HIỂN THỊ
    # ══════════════════════════════════════════════════════
    def _build_page_settings(self, parent):
        self._page_title(parent, "🔠 Cài Đặt Hiển Thị")
        card_bg, txt_pri, txt_sec = self.get_card_colors()
        accent = self._cal_get_accent()  # màu tím của lịch, có thể dùng cho các nút

        # Outer card
        box = tk.Frame(parent, bg=card_bg, highlightbackground=CARD_BORDER, highlightthickness=1)
        box.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        self.settings_box = box

        # Header
        hf = tk.Frame(box, bg=accent, pady=12)
        hf.pack(fill="x")
        self.settings_hf = hf
        lbl_h = tk.Label(hf, text="🔠 CÀI ĐẶT HIỂN THỊ", bg=accent, fg="white",
                         font=("Segoe UI", 13, "bold"))
        lbl_h.pack(side="left", padx=20)
        self.settings_h_lbl = lbl_h

        # Content area
        content = tk.Frame(box, bg=card_bg, padx=30, pady=20)
        content.pack(fill="both", expand=True)
        self.settings_content = content

        # ─── Font settings ──────────────────────────────────
        font_frame = tk.LabelFrame(content, text="🖋️ Font chữ", bg=card_bg, fg=txt_pri,
                                    font=("Segoe UI", 11, "bold"), padx=10, pady=10)
        font_frame.pack(fill="x", pady=(0, 15))

        row1 = tk.Frame(font_frame, bg=card_bg)
        row1.pack(fill="x", pady=5)
        tk.Label(row1, text="Font:", bg=card_bg, fg=txt_pri, width=12, anchor="w").pack(side="left")
        FONTS = ["Segoe UI", "Arial", "Helvetica", "Verdana", "Tahoma",
                 "Times New Roman", "Courier New", "Comic Sans MS", "Georgia", "Calibri"]
        font_var = tk.StringVar(value=self.font_family)
        # Tạo style cho Combobox phù hợp dark/light
        style = ttk.Style()
        style.theme_use('clam')
        if self.dark_mode:
            style.configure('Settings.TCombobox', fieldbackground='#1E293B', background='#1E293B',
                            foreground='#F8FAFC', arrowcolor='#38BDF8')
        else:
            style.configure('Settings.TCombobox', fieldbackground='white', background='white',
                            foreground='#1E293B', arrowcolor='#0F172A')
        font_combo = ttk.Combobox(row1, textvariable=font_var, values=FONTS,
                                   font=("Segoe UI", 11), state="readonly", width=25,
                                   style='Settings.TCombobox')
        font_combo.pack(side="left", padx=10)
        self.settings_font_combo = font_combo

        row2 = tk.Frame(font_frame, bg=card_bg)
        row2.pack(fill="x", pady=5)
        tk.Label(row2, text="Cỡ chữ:", bg=card_bg, fg=txt_pri, width=12, anchor="w").pack(side="left")
        size_var = tk.IntVar(value=self.font_size_base)
        self.settings_size_var = size_var
        size_frame = tk.Frame(row2, bg=card_bg)
        size_frame.pack(side="left", padx=10)
        size_lbl = tk.Label(size_frame, text=str(self.font_size_base), bg=card_bg, fg=txt_pri,
                            font=("Segoe UI", 12, "bold"), width=4)
        size_lbl.pack(side="left", padx=(0,5))

        def change_size(delta):
            new_val = max(8, min(20, size_var.get() + delta))
            size_var.set(new_val)
            size_lbl.config(text=str(new_val))

        btn_bg = "#334155" if self.dark_mode else "#CBD5E1"
        btn_fg = "#F8FAFC" if self.dark_mode else "#1E293B"
        tk.Button(size_frame, text="−", font=("Segoe UI", 12, "bold"),
                  bg=btn_bg, fg=btn_fg, bd=0, padx=8, pady=2,
                  command=lambda: change_size(-1)).pack(side="left", padx=2)
        tk.Button(size_frame, text="+", font=("Segoe UI", 12, "bold"),
                  bg=btn_bg, fg=btn_fg, bd=0, padx=8, pady=2,
                  command=lambda: change_size(1)).pack(side="left", padx=2)

        # Preview
        preview_frame = tk.LabelFrame(content, text="📄 Xem trước", bg=card_bg, fg=txt_pri,
                                       font=("Segoe UI", 11, "bold"), padx=10, pady=10)
        preview_frame.pack(fill="x", pady=(0, 15))
        preview_lbl = tk.Label(preview_frame,
                               text="Lớp 10A1 — We Are One! 🎉\nChào mừng đến với Bảng Tin Lớp 10A1",
                               bg=card_bg, fg=txt_pri,
                               font=(self.font_family, self.font_size_base),
                               relief="solid", padx=14, pady=12, justify="center")
        preview_lbl.pack(fill="x")
        self.settings_preview_lbl = preview_lbl

        def update_preview(*args):
            preview_lbl.config(font=(font_var.get(), size_var.get()))
        font_combo.bind("<<ComboboxSelected>>", update_preview)

        # ─── Weather settings ───────────────────────────────
        weather_frame = tk.LabelFrame(content, text="🌤️ Thời tiết", bg=card_bg, fg=txt_pri,
                                       font=("Segoe UI", 11, "bold"), padx=10, pady=10)
        weather_frame.pack(fill="x", pady=(0, 15))
        row_weather = tk.Frame(weather_frame, bg=card_bg)
        row_weather.pack(fill="x")
        tk.Label(row_weather, text="Thành phố:", bg=card_bg, fg=txt_pri, width=12, anchor="w").pack(side="left")
        weather_var = tk.StringVar(value=self.weather_city)
        self.settings_weather_var = weather_var
        weather_entry = tk.Entry(row_weather, textvariable=weather_var,
                                 font=("Segoe UI", 11), bd=1, relief="solid",
                                 bg="#0F172A" if self.dark_mode else "white",
                                 fg="#F8FAFC" if self.dark_mode else "#1E293B",
                                 insertbackground="#F8FAFC" if self.dark_mode else "#1E293B")
        weather_entry.pack(side="left", fill="x", expand=True, ipady=4, padx=10)
        self.settings_weather_entry = weather_entry

        # ─── Q&A Member Management ──────────────────────────
        member_frame = tk.LabelFrame(content, text="👥 Quản lý thành viên Q&A", bg=card_bg, fg=txt_pri,
                                      font=("Segoe UI", 11, "bold"), padx=10, pady=10)
        member_frame.pack(fill="x", pady=(0, 15))

        # Listbox with scrollbar
        list_frame = tk.Frame(member_frame, bg=card_bg)
        list_frame.pack(fill="x", pady=5)
        mem_sb = ttk.Scrollbar(list_frame, orient="vertical")
        mem_lb = tk.Listbox(list_frame, font=("Segoe UI", 11), height=6,
                            bg="#0F172A" if self.dark_mode else "white",
                            fg="#F8FAFC" if self.dark_mode else "#1E293B",
                            selectbackground=accent, selectforeground="white",
                            bd=1, relief="solid", yscrollcommand=mem_sb.set)
        mem_sb.config(command=mem_lb.yview)
        mem_lb.pack(side="left", fill="both", expand=True)
        mem_sb.pack(side="right", fill="y")
        self.settings_mem_lb = mem_lb

        mem_fb_keys = {}
        def load_members():
            mem_lb.delete(0, "end")
            mem_fb_keys.clear()
            try:
                r = requests.get(f"{URL_FB_BASE}qa_members.json", timeout=5)
                d = r.json() or {}
                for fk, fv in sorted(d.items(), key=lambda x: x[1].get("name","")):
                    n = fv.get("name", "")
                    if n:
                        mem_lb.insert("end", f"  {n}")
                        mem_fb_keys[n] = fk
            except: pass
        load_members()

        # Add/remove controls
        ctrl_frame = tk.Frame(member_frame, bg=card_bg)
        ctrl_frame.pack(fill="x", pady=5)
        new_mem_var = tk.StringVar()
        new_mem_entry = tk.Entry(ctrl_frame, textvariable=new_mem_var,
                                 font=("Segoe UI", 11), bd=1, relief="solid",
                                 bg="#0F172A" if self.dark_mode else "white",
                                 fg="#F8FAFC" if self.dark_mode else "#1E293B",
                                 insertbackground="#F8FAFC" if self.dark_mode else "#1E293B")
        new_mem_entry.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
        new_mem_entry.insert(0, "Nhập tên thành viên...")
        new_mem_entry.bind("<FocusIn>", lambda e: new_mem_entry.delete(0,"end") if new_mem_entry.get().startswith("Nhập") else None)
        self.settings_new_mem_entry = new_mem_entry

        def add_member():
            if self.role != "admin":
                messagebox.showwarning("Q&A", "Chỉ Admin mới có thể thêm thành viên!")
                return
            name = new_mem_var.get().strip()
            if not name or name.startswith("Nhập"):
                return
            requests.post(f"{URL_FB_BASE}qa_members.json",
                          data=json.dumps({"name": name, "time": time.time()}))
            new_mem_var.set("")
            load_members()

        def remove_member():
            if self.role != "admin":
                messagebox.showwarning("Q&A", "Chỉ Admin mới có thể xóa thành viên!")
                return
            sel = mem_lb.curselection()
            if not sel:
                return
            name = mem_lb.get(sel[0]).strip()
            fk = mem_fb_keys.get(name)
            if fk and messagebox.askyesno("Xóa", f"Xóa thành viên '{name}'?"):
                requests.delete(f"{URL_FB_BASE}qa_members/{fk}.json")
                load_members()

        btn_frame = tk.Frame(ctrl_frame, bg=card_bg)
        btn_frame.pack(side="right")
        tk.Button(btn_frame, text="➕ Thêm", font=("Segoe UI", 10, "bold"),
                  bg=accent, fg="white", bd=0, padx=12, pady=4,
                  command=add_member).pack(side="left", padx=2)
        tk.Button(btn_frame, text="🗑 Xóa", font=("Segoe UI", 10, "bold"),
                  bg="#EF4444", fg="white", bd=0, padx=12, pady=4,
                  command=remove_member).pack(side="left", padx=2)

        # ─── Apply button ───────────────────────────────────
        sep_clr = "#334155" if self.dark_mode else CARD_BORDER
        tk.Frame(content, bg=sep_clr, height=1).pack(fill="x", pady=15)

        apply_btn = tk.Button(content, text="✅ Áp dụng cài đặt",
                              font=("Segoe UI", 12, "bold"), bg=accent, fg="white",
                              bd=0, padx=24, pady=8, command=self._apply_settings)
        apply_btn.pack(pady=6)
        self.settings_apply_btn = apply_btn

        reset_btn = tk.Button(content, text="↺ Đặt lại mặc định",
                              font=("Segoe UI", 11), bg="#334155" if self.dark_mode else "#CBD5E1",
                              fg="#F8FAFC" if self.dark_mode else "#475569",
                              bd=0, padx=18, pady=6,
                              command=lambda: [font_var.set("Segoe UI"), size_var.set(11),
                                               weather_var.set("Can Tho"), update_preview()])
        reset_btn.pack(pady=4)
        self.settings_reset_btn = reset_btn

    def _apply_settings(self):
        self.font_family = self.settings_font_combo.get()
        self.font_size_base = self.settings_size_var.get()
        self.weather_city = self.settings_weather_var.get().strip() or self.weather_city
        self.save_font_settings()
        self._apply_font_everywhere()
        self.fetch_weather()
        messagebox.showinfo("Cài đặt", "✅ Đã áp dụng cài đặt!\nFont và thời tiết đã cập nhật.")

    def _update_settings_theme(self):
        """Cập nhật màu sắc cho trang Cài đặt khi theme/dark mode thay đổi"""
        if not hasattr(self, 'settings_box') or not self.settings_box.winfo_exists():
            return
        card_bg, txt_pri, txt_sec = self.get_card_colors()
        accent = self._cal_get_accent()

        # Cập nhật nền các frame chính
        self.settings_box.config(bg=card_bg)
        self.settings_hf.config(bg=accent)
        self.settings_h_lbl.config(bg=accent)
        self.settings_content.config(bg=card_bg)

        # Cập nhật style cho Combobox
        style = ttk.Style()
        style.theme_use('clam')
        if self.dark_mode:
            style.configure('Settings.TCombobox', fieldbackground='#1E293B', background='#1E293B',
                            foreground='#F8FAFC', arrowcolor='#38BDF8')
        else:
            style.configure('Settings.TCombobox', fieldbackground='white', background='white',
                            foreground='#1E293B', arrowcolor='#0F172A')
        if self.settings_font_combo:
            self.settings_font_combo.config(style='Settings.TCombobox')

        # Cập nhật Entry thời tiết
        if self.settings_weather_entry:
            self.settings_weather_entry.config(
                bg='#0F172A' if self.dark_mode else 'white',
                fg='#F8FAFC' if self.dark_mode else '#1E293B',
                insertbackground='#F8FAFC' if self.dark_mode else '#1E293B'
            )

        # Cập nhật Listbox thành viên
        if self.settings_mem_lb:
            self.settings_mem_lb.config(
                bg='#0F172A' if self.dark_mode else 'white',
                fg='#F8FAFC' if self.dark_mode else '#1E293B',
                selectbackground=accent
            )

        # Cập nhật Entry thêm thành viên
        if self.settings_new_mem_entry:
            self.settings_new_mem_entry.config(
                bg='#0F172A' if self.dark_mode else 'white',
                fg='#F8FAFC' if self.dark_mode else '#1E293B',
                insertbackground='#F8FAFC' if self.dark_mode else '#1E293B'
            )

        # Cập nhật nút áp dụng
        if self.settings_apply_btn:
            self.settings_apply_btn.config(bg=accent)

        # Cập nhật nút reset
        if self.settings_reset_btn:
            self.settings_reset_btn.config(
                bg='#334155' if self.dark_mode else '#CBD5E1',
                fg='#F8FAFC' if self.dark_mode else '#475569'
            )

        # Cập nhật preview
        if self.settings_preview_lbl:
            self.settings_preview_lbl.config(bg=card_bg, fg=txt_pri)

    def _apply_font_everywhere(self):
        """Áp dụng font mới cho text content — bỏ qua header, sidebar, icon để không vỡ bố cục."""
        # Chỉ áp dụng trong vùng content (trang nội dung), không đổi header/sidebar/footer
        SKIP_FRAMES = set()
        for skip_attr in ("header_frame", "sidebar", "footer", "marquee_frame"):
            if hasattr(self, skip_attr):
                SKIP_FRAMES.add(getattr(self, skip_attr))

        # Widget nào đang giữ icon emoji hoặc font cố định thì bỏ qua
        ICON_TEXTS = {"📢","📅","🕒","🏆","🏅","📸","🗓","❓","🔠","🔔","📌",
                      "🌙","☀️","↔","←","→","✕","✚","✏","🗑","⭐","●",
                      "➕","🗑","✅","↺","−","+"}

        def _recurse(widget):
            if widget in SKIP_FRAMES:
                return  # saltar todo el subárbol
            try:
                cur = widget.cget("font")
                if cur:
                    # Bỏ qua widget chứa icon/emoji ngắn
                    try:
                        txt = widget.cget("text")
                        if str(txt).strip() in ICON_TEXTS:
                            for ch in widget.winfo_children(): _recurse(ch)
                            return
                    except: pass

                    if isinstance(cur, tuple) and len(cur) >= 2:
                        try:
                            old_size = int(cur[1])
                        except (ValueError, TypeError):
                            old_size = 11
                        diff = old_size - 11
                        new_size = max(8, self.font_size_base + diff)
                        style = cur[2] if len(cur) > 2 else ""
                        new_font = (self.font_family, new_size, style) if style else (self.font_family, new_size)
                        widget.config(font=new_font)
                    elif isinstance(cur, str) and cur:
                        widget.config(font=(self.font_family, self.font_size_base))
            except: pass
            for child in widget.winfo_children():
                _recurse(child)

        # Chỉ áp dụng cho các trang nội dung
        if hasattr(self, "pages_container"):
            _recurse(self.pages_container)


if __name__ == "__main__":
    root = tk.Tk()
    app = SmartBoard10A1(root)
    root.mainloop()