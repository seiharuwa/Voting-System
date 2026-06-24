import flet as ft
import math
import asyncio
import os
import base64
import tempfile
from datetime import datetime
from app.shared import election_store

try:
    import tkinter as tk
    from tkinter import filedialog
    _TKINTER_AVAILABLE = True
except Exception:
    _TKINTER_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors as rl_colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    _REPORTLAB_AVAILABLE = True
except ImportError:
    _REPORTLAB_AVAILABLE = False


# ── Helpers ────────────────────────────────────────────────────────────────────

def with_alpha(hex_color, alpha_hex):
    return "#" + alpha_hex + hex_color.lstrip("#")


def create_border(color, width=1.5):
    return ft.Border(
        top=ft.BorderSide(width=width, color=color),
        right=ft.BorderSide(width=width, color=color),
        bottom=ft.BorderSide(width=width, color=color),
        left=ft.BorderSide(width=width, color=color),
    )


def animated_btn(content, bgcolor, on_click, hover_bgcolor=None,
                 border_radius=8, height=42, width=None, expand=False,
                 padding=None, border=None):
    """Simple button: smooth bgcolor transition on hover, slightly darker."""
    import colorsys

    def _darken(hex_col):
        h = hex_col.lstrip("#")
        r, g, b = int(h[0:2],16)/255, int(h[2:4],16)/255, int(h[4:6],16)/255
        hh, ll, s = colorsys.rgb_to_hls(r, g, b)
        ll = max(0, ll - 0.10)
        r2, g2, b2 = colorsys.hls_to_rgb(hh, ll, s)
        return "#{:02X}{:02X}{:02X}".format(int(r2*255), int(g2*255), int(b2*255))

    dark = hover_bgcolor or _darken(bgcolor)

    kw = dict(
        bgcolor=bgcolor,
        border_radius=border_radius,
        height=height,
        on_click=on_click,
        animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
        content=content,
    )
    if border:   kw["border"]  = border
    if padding:  kw["padding"] = padding
    if width:    kw["width"]   = width
    if expand:   kw["width"]   = float("inf")

    btn = ft.Container(**kw)

    def on_hover(e):
        btn.bgcolor = dark if e.data else bgcolor
        btn.update()

    btn.on_hover = on_hover
    return btn


SIDEBAR_BG   = "#5B21B6"   # deep purple
SIDEBAR_SEL  = "#7C3AED"   # lighter purple for selected
ACCENT       = "#7C3AED"
ADD_GREEN    = "#16A34A"
DELETE_RED   = "#DC2626"
EDIT_BLUE    = "#2563EB"

CANDIDATE_COLORS = ["#2847B8", "#19A64A", "#F45A00", "#9333EA", "#0891B2", "#B45309"]


# ── Main admin_dashboard function ─────────────────────────────────────────────

def admin_dashboard(page, state=None, page_update_callback=None):
    page.padding  = 0
    page.spacing  = 0

    admin_name  = state.user_name  if state and state.user_name  else "Administrator"
    admin_email = state.user_email if state and getattr(state, "user_email", "") else "admin@example.com"

    # ── Shared candidate store ─────────────────────────────────────────────────
    # Use the global election_store so admin changes are visible to users instantly.
    candidates = election_store.CANDIDATES

    # ── Active section tracking ────────────────────────────────────────────────
    active_section = {"value": "overview"}

    # ── Main scroll column ────────────────────────────────────────────────────
    main_scroll = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[])

    SECTION_OFFSETS = {"overview": 0, "add_candidate": 580, "view_candidates": 900, "download": 1250}
    SCROLL_SPY_BREAKPOINTS = [("overview", 0.0), ("add_candidate", 0.35), ("view_candidates", 0.62), ("download", 0.90)]
    SCROLL_MS = 400
    suppress_spy = {"value": False}

    async def scroll_to(key):
        suppress_spy["value"] = True
        try:
            await main_scroll.scroll_to(key=key, duration=SCROLL_MS)
        except Exception:
            await main_scroll.scroll_to(offset=SECTION_OFFSETS.get(key, 0), duration=SCROLL_MS)
        await asyncio.sleep(SCROLL_MS / 1000 + 0.15)
        suppress_spy["value"] = False

    def on_main_scroll(e: ft.OnScrollEvent):
        if suppress_spy["value"] or not e.max_scroll_extent:
            return
        fraction = e.pixels / e.max_scroll_extent
        new_sec = SCROLL_SPY_BREAKPOINTS[0][0]
        for key, threshold in SCROLL_SPY_BREAKPOINTS:
            if fraction >= threshold:
                new_sec = key
        if new_sec != active_section["value"]:
            active_section["value"] = new_sec
            rebuild_sidebar()

    main_scroll.on_scroll = on_main_scroll
    main_scroll.scroll_interval = 50

    # ══════════════════════════════════════════════════════════════════════════
    # OVERVIEW SECTION
    # ══════════════════════════════════════════════════════════════════════════

    _stat_candidates_text = ft.Text("", size=32, weight=ft.FontWeight.BOLD, color="#2563EB")
    _stat_votes_text      = ft.Text("", size=32, weight=ft.FontWeight.BOLD, color="#16A34A")
    _stat_voters_text     = ft.Text("0",  size=32, weight=ft.FontWeight.BOLD, color="#9333EA")
    _stat_turnout_text    = ft.Text("",     size=32, weight=ft.FontWeight.BOLD, color="#EA580C")
    _ov_chart_img         = ft.Ref[ft.Image]()
    _ov_legend_col        = ft.Column(expand=True, spacing=0, controls=[])

    def _make_donut():
        total = sum(c["votes"] for c in candidates) or 1
        cx, cy = 150, 150
        r_outer, r_inner = 135, 75

        def polar(r, deg):
            rad = math.radians(deg - 90)
            return cx + r * math.cos(rad), cy + r * math.sin(rad)

        def slice_path(start_deg, end_deg, color):
            span = end_deg - start_deg
            if span <= 0:
                return ""
            large = 1 if span > 180 else 0
            ox1, oy1 = polar(r_outer, start_deg)
            ox2, oy2 = polar(r_outer, end_deg)
            ix1, iy1 = polar(r_inner, end_deg)
            ix2, iy2 = polar(r_inner, start_deg)
            d = (f"M {ox1:.2f} {oy1:.2f} "
                 f"A {r_outer} {r_outer} 0 {large} 1 {ox2:.2f} {oy2:.2f} "
                 f"L {ix1:.2f} {iy1:.2f} "
                 f"A {r_inner} {r_inner} 0 {large} 0 {ix2:.2f} {iy2:.2f} Z")
            return f'<path d="{d}" fill="{color}" />'

        paths = ""
        cursor = 0.0
        for c in candidates:
            share = c["votes"] / total * 360
            gap = 1.5
            paths += slice_path(cursor + gap, cursor + share - gap, c["color"])
            cursor += share

        if sum(c["votes"] for c in candidates) == 0:
            paths = (f'<circle cx="{cx}" cy="{cy}" r="{r_outer}" fill="#E5E7EB"/>'
                     f'<circle cx="{cx}" cy="{cy}" r="{r_inner}" fill="white"/>')

        svg = ('<svg width="300" height="300" viewBox="0 0 300 300" '
               'xmlns="http://www.w3.org/2000/svg">' + paths + '</svg>')
        return svg.encode("utf-8")

    def _make_legend():
        total = sum(c["votes"] for c in candidates) or 1
        controls = []
        for c in candidates:
            pct = round(c["votes"] / total * 100)

            def _hover(e, col=c["color"]):
                e.control.bgcolor = with_alpha(col, "10") if e.data else "white"
                e.control.update()

            controls.append(ft.Container(
                bgcolor="white",
                border_radius=10,
                padding=15,
                margin=ft.Margin(0, 0, 0, 12),
                on_hover=_hover,
                animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Row(controls=[
                            ft.Container(width=14, height=14, bgcolor=c["color"], border_radius=3),
                            ft.Container(width=8),
                            ft.Text(f"{c['name']} ({c['position']})", size=16, color="#111827"),
                        ]),
                        ft.Text(f"{c['votes']} votes ({pct}%)", size=16,
                                weight=ft.FontWeight.BOLD, color=c["color"]),
                    ],
                ),
            ))
        return controls

    def refresh_overview():
        total_votes = sum(c["votes"] for c in candidates)
        total_voters = 150
        turnout = round(total_votes / total_voters * 100) if total_voters else 0

        _stat_candidates_text.value = str(len(candidates))
        _stat_votes_text.value      = str(total_votes)
        _stat_turnout_text.value    = f"{turnout}%"
        _ov_legend_col.controls     = _make_legend()

        if candidates_grid_mounted["value"]:
            _stat_candidates_text.update()
            _stat_votes_text.update()
            _stat_turnout_text.update()
            if _ov_chart_img.current:
                _ov_chart_img.current.src = _make_donut()
                _ov_chart_img.current.update()
            _ov_legend_col.update()

    # Initialise stat values
    total_votes_init = sum(c["votes"] for c in candidates)
    _stat_candidates_text.value = str(len(candidates))
    _stat_votes_text.value      = str(total_votes_init)
    _stat_turnout_text.value    = f"{round(total_votes_init / 150 * 100)}%"
    _ov_legend_col.controls     = _make_legend()

    def _stat_card(icon, label, value_control, border_color, bg_color):
        def on_hover(e):
            e.control.bgcolor = with_alpha(border_color, "18") if e.data else bg_color
            e.control.border  = create_border(border_color, 2 if e.data else 1.5)
            e.control.update()
        return ft.Container(
            expand=True, height=130,
            border=create_border(border_color),
            border_radius=12, padding=20,
            bgcolor=bg_color,
            on_hover=on_hover,
            animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Column(spacing=0, controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[ft.Icon(icon, size=34, color=border_color), value_control],
                ),
                ft.Container(expand=True),
                ft.Text(label, size=14, weight=ft.FontWeight.W_500, color="#555555"),
            ]),
        )

    overview_section = ft.Container(
        key=ft.ScrollKey("overview"),
        content=ft.Column(controls=[
            ft.Text("Admin Panel", size=34, weight=ft.FontWeight.BOLD, color="#111827"),
            ft.Text("Election Management System - Overview", size=15, color="#6B7280"),
            ft.Container(height=20),
            ft.Text("System Overview", size=22, weight=ft.FontWeight.BOLD, color="#111827"),
            ft.Container(height=12),
            ft.Row(spacing=18, controls=[
                _stat_card(ft.Icons.GROUPS_OUTLINED,      "Total Candidates", _stat_candidates_text, "#2563EB", "#EFF6FF"),
                _stat_card(ft.Icons.FACT_CHECK_OUTLINED,  "Total Votes",      _stat_votes_text,      "#16A34A", "#F0FDF4"),
                _stat_card(ft.Icons.PERSON_OUTLINED,      "Active Voters",    _stat_voters_text,     "#9333EA", "#FAF5FF"),
                _stat_card(ft.Icons.BAR_CHART,            "Turnout Rate",     _stat_turnout_text,    "#EA580C", "#FFF7ED"),
            ]),
            ft.Container(height=28),
            ft.Container(
                bgcolor="#F8FAFC",
                border_radius=14,
                padding=24,
                content=ft.Column(controls=[
                    ft.Row(controls=[
                        ft.Icon(ft.Icons.PIE_CHART_OUTLINE, size=26, color="#111827"),
                        ft.Container(width=8),
                        ft.Text("Election Results Distribution", size=20, weight=ft.FontWeight.BOLD, color="#111827"),
                    ]),
                    ft.Container(height=14),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_AROUND,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Image(ref=_ov_chart_img, src=_make_donut(), width=300, height=300),
                            _ov_legend_col,
                        ],
                    ),
                ]),
            ),
            ft.Container(height=40),
        ]),
    )

    # ══════════════════════════════════════════════════════════════════════════
    # MANAGE CANDIDATES SECTION
    # ══════════════════════════════════════════════════════════════════════════

    # ── Add-candidate form state ───────────────────────────────────────────────
    add_name_field    = ft.TextField(hint_text="Enter candidate name",   hint_style=ft.TextStyle(color="#9CA3AF"), border_color="#A7F3D0", focused_border_color=ADD_GREEN, border_radius=8, content_padding=ft.Padding(left=16, right=16, top=14, bottom=14), text_size=15, expand=True)
    add_pos_field     = ft.TextField(hint_text="Enter position",         hint_style=ft.TextStyle(color="#9CA3AF"), border_color="#A7F3D0", focused_border_color=ADD_GREEN, border_radius=8, content_padding=ft.Padding(left=16, right=16, top=14, bottom=14), text_size=15, expand=True)
    add_party_field   = ft.TextField(hint_text="Enter party name",       hint_style=ft.TextStyle(color="#9CA3AF"), border_color="#A7F3D0", focused_border_color=ADD_GREEN, border_radius=8, content_padding=ft.Padding(left=16, right=16, top=14, bottom=14), text_size=15, expand=True)
    add_name_err      = ft.Text("", color=ft.Colors.RED, size=12, visible=False)
    add_pos_err       = ft.Text("", color=ft.Colors.RED, size=12, visible=False)
    add_party_err     = ft.Text("", color=ft.Colors.RED, size=12, visible=False)

    new_avatar_path   = {"value": None}   # path chosen for new candidate
    new_avatar_b64    = {"value": None}   # base64 src for preview

    new_avatar_preview = ft.Container(
        width=80, height=80, border_radius=40,
        bgcolor="#E5E7EB",
        alignment=ft.Alignment(0, 0),
        visible=False,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Icon(ft.Icons.PERSON, size=44, color="#9CA3AF"),
    )
    new_avatar_label = ft.Text("No image chosen", size=12, color="#9CA3AF", visible=False)

    def pick_new_avatar(e):
        if _TKINTER_AVAILABLE:
            root = tk.Tk()
            root.withdraw()
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            path = filedialog.askopenfilename(
                title="Choose candidate image",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.gif"), ("All files", "*.*")]
            )
            root.destroy()
            if path:
                _load_avatar_path(path, new_avatar_path, new_avatar_b64, new_avatar_preview, new_avatar_label)
        else:
            page.overlay.append(_no_tkinter_dialog())
            page.update()

    def _load_avatar_path(path, path_store, b64_store, preview_container, label_text):
        try:
            with open(path, "rb") as f:
                data = f.read()
            ext = os.path.splitext(path)[1].lower().lstrip(".")
            mime_map = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "gif": "gif"}
            mime = mime_map.get(ext, "png")
            b64 = f"data:image/{mime};base64," + base64.b64encode(data).decode()
            path_store["value"] = path
            b64_store["value"]  = b64
            preview_container.content = ft.Image(src=b64, width=80, height=80, fit=ft.BoxFit.COVER)
            preview_container.visible = True
            label_text.value = os.path.basename(path)
            label_text.color = "#111827"
            label_text.visible = True
            page.update()
        except Exception as ex:
            print(f"[Avatar load error] {ex}")

    def _no_tkinter_dialog():
        def close(e):
            dialog.open = False
            page.update()
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("File Picker Unavailable"),
            content=ft.Text("tkinter is not available on this system.\nPlease install tkinter to enable image uploads."),
            actions=[ft.TextButton("OK", on_click=close)],
        )
        dialog.open = True
        return dialog

    choose_img_btn = animated_btn(
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.IMAGE_OUTLINED, color="#374151", size=20),
                ft.Container(width=8),
                ft.Text("Choose Image File", size=14, color="#374151", weight=ft.FontWeight.W_500),
            ],
        ),
        bgcolor="white",
        hover_bgcolor="#F3F4F6",
        on_click=pick_new_avatar,
        border=create_border("#D1D5DB"),
        border_radius=8,
        height=48,
        expand=True,
        padding=ft.Padding(left=16, right=16, top=14, bottom=14),
    )

    candidates_grid = ft.Row(spacing=20, controls=[])
    candidates_grid_mounted = {"value": False}

    def rebuild_candidates_grid():
        candidates_grid.controls = [_candidate_card(i, c) for i, c in enumerate(candidates)]
        if candidates_grid_mounted["value"]:
            candidates_grid.update()
        refresh_overview()

    def _candidate_card(idx, c):
        """Card shown in Manage Candidates grid."""
        def on_hover(e):
            if e.data:
                e.control.border = create_border(c["color"], width=2)
                e.control.shadow = ft.BoxShadow(blur_radius=18, color=with_alpha(c["color"], "30"), offset=ft.Offset(0, 4))
            else:
                e.control.border = create_border("#E5E7EB", width=2)
                e.control.shadow = None
            e.control.update()

        avatar_widget = (
            ft.Image(src=c["avatar"], width=100, height=100, fit=ft.BoxFit.COVER)
            if c.get("avatar")
            else ft.Icon(ft.Icons.ACCOUNT_CIRCLE_OUTLINED, size=70, color="#9CA3AF")
        )

        return ft.Container(
            expand=True,
            bgcolor="white",
            border_radius=12,
            border=create_border("#E5E7EB", width=2),
            padding=ft.Padding(left=24, right=24, top=28, bottom=24),
            on_hover=on_hover,
            animate=ft.Animation(180, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
                controls=[
                    # Avatar — plain grey circle, no colored border
                    ft.Container(
                        width=100, height=100, border_radius=50,
                        bgcolor="#E5E7EB",
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        alignment=ft.Alignment(0, 0),
                        content=avatar_widget,
                    ),
                    ft.Container(height=12),
                    ft.Text(c["name"],     size=18, weight=ft.FontWeight.BOLD,  color="#111827", text_align=ft.TextAlign.CENTER),
                    ft.Container(height=2),
                    ft.Text(c["position"], size=14, color=c["color"],  weight=ft.FontWeight.W_500, text_align=ft.TextAlign.CENTER),
                    ft.Text(c["party"],    size=13, color="#6B7280",             text_align=ft.TextAlign.CENTER),
                    ft.Container(height=16),
                    # View Details button
                    animated_btn(
                        content=ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=8, controls=[
                            ft.Icon(ft.Icons.REMOVE_RED_EYE_OUTLINED, color="white", size=18),
                            ft.Text("View Details", color="white", size=14, weight=ft.FontWeight.W_600),
                        ]),
                        bgcolor="#2563EB",
                        on_click=lambda e, i=idx: show_view_details_dialog(i),
                        border_radius=8, height=42, expand=True,
                    ),
                    ft.Container(height=6),
                    # Delete button
                    animated_btn(
                        content=ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=8, controls=[
                            ft.Icon(ft.Icons.DELETE_OUTLINE, color="white", size=18),
                            ft.Text("Delete Candidate", color="white", size=14, weight=ft.FontWeight.W_600),
                        ]),
                        bgcolor="#DC2626",
                        on_click=lambda e, i=idx: confirm_delete(i),
                        border_radius=8, height=42, expand=True,
                    ),
                ],
            ),
        )

    # ── View Details dialog ────────────────────────────────────────────────────
    def show_view_details_dialog(idx):
        c = candidates[idx]
        color = c["color"]

        def close(e):
            dialog.open = False
            page.update()

        def badge(label, bg, fg):
            return ft.Container(
                bgcolor=bg, border_radius=20,
                padding=ft.Padding(left=12, right=12, top=4, bottom=4),
                content=ft.Text(label, size=12, weight=ft.FontWeight.W_600, color=fg),
            )

        dialog = ft.AlertDialog(
            modal=True,
            title=None,
            bgcolor=ft.Colors.TRANSPARENT,
            shadow_color=ft.Colors.TRANSPARENT,
            shape=ft.RoundedRectangleBorder(radius=16),
            title_padding=ft.Padding(0, 0, 0, 0),
            content_padding=ft.Padding(0, 0, 0, 0),
            content=ft.Container(
                width=420, border_radius=16,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Column(spacing=0, tight=True, controls=[
                    # Header
                    ft.Container(
                        bgcolor=color,
                        padding=ft.Padding(left=24, right=24, top=20, bottom=20),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Row(spacing=14, controls=[
                                    ft.Container(
                                        width=56, height=56, border_radius=28,
                                        bgcolor="white",
                                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                                        alignment=ft.Alignment(0, 0),
                                        content=(
                                            ft.Image(src=c["avatar"], width=56, height=56, fit=ft.BoxFit.COVER)
                                            if c.get("avatar")
                                            else ft.Icon(ft.Icons.PERSON, color=color, size=34)
                                        ),
                                    ),
                                    ft.Column(spacing=2, controls=[
                                        ft.Text(c["name"], size=18, weight=ft.FontWeight.BOLD, color="white"),
                                        ft.Text(c["position"], size=13, color="white", opacity=0.85),
                                    ]),
                                ]),
                                ft.IconButton(icon=ft.Icons.CLOSE, icon_color="white", icon_size=20,
                                              on_click=close, style=ft.ButtonStyle(overlay_color=ft.Colors.WHITE24)),
                            ],
                        ),
                    ),
                    # Body
                    ft.Container(
                        bgcolor="white",
                        padding=ft.Padding(left=24, right=24, top=20, bottom=20),
                        content=ft.Column(spacing=16, controls=[
                            ft.Row(spacing=8, controls=[
                                badge(c["party"],    with_alpha(color, "18"), color),
                                badge(c["position"], "#F3F4F6",              "#374151"),
                            ]),
                            ft.Divider(height=1, color="#F3F4F6"),
                            ft.Container(
                                bgcolor="#F8FAFF", border_radius=10,
                                padding=ft.Padding(16, 12, 16, 12),
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Row(spacing=8, controls=[
                                            ft.Icon(ft.Icons.HOW_TO_VOTE_OUTLINED, color=color, size=20),
                                            ft.Text("Total Votes", size=14, color="#6B7280"),
                                        ]),
                                        ft.Text(str(c["votes"]), size=22, weight=ft.FontWeight.BOLD, color=color),
                                    ],
                                ),
                            ),
                            ft.Column(spacing=6, controls=[
                                ft.Row(spacing=6, controls=[
                                    ft.Icon(ft.Icons.CAMPAIGN_OUTLINED, color=color, size=18),
                                    ft.Text("Campaign Promise", size=13, weight=ft.FontWeight.W_600, color="#374151"),
                                ]),
                                ft.Text(
                                    "Working hard to make our community better every day. "
                                    "Focused on economic growth, education, and healthcare.",
                                    size=13, color="#6B7280",
                                ),
                            ]),
                            # Edit shortcut
                            animated_btn(
                                content=ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=6, controls=[
                                    ft.Icon(ft.Icons.EDIT_OUTLINED, color="white", size=18),
                                    ft.Text("Edit This Candidate", color="white", size=14, weight=ft.FontWeight.W_600),
                                ]),
                                bgcolor=ADD_GREEN,
                                on_click=lambda e, i=idx: (close(e), show_edit_dialog(i)),
                                border_radius=10, height=44, expand=True,
                            ),
                        ]),
                    ),
                ]),
            ),
            actions=[],
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    # ── Edit dialog ────────────────────────────────────────────────────────────
    def show_edit_dialog(idx):
        c = candidates[idx]
        color = c["color"]

        # ── Avatar initials helper ─────────────────────────────────────────────
        def _initials(name):
            parts = name.strip().split()
            if len(parts) >= 2:
                return (parts[0][0] + parts[-1][0]).upper()
            return name[:2].upper() if name else "?"

        initials_text = ft.Text(
            _initials(c["name"]),
            size=22, weight=ft.FontWeight.BOLD, color="white",
        )

        edit_avatar_b64 = {"value": c.get("avatar")}

        # Inner clipped circle — content is swapped on image pick
        _avatar_circle = ft.Container(
            width=64, height=64, border_radius=32,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            alignment=ft.Alignment(0, 0),
            bgcolor="#3B4BC8",
            content=(
                ft.Image(src=c["avatar"], width=64, height=64, fit=ft.BoxFit.COVER)
                if c.get("avatar")
                else ft.Container(
                    width=64, height=64,
                    bgcolor="#3B4BC8",
                    alignment=ft.Alignment(0, 0),
                    content=initials_text,
                )
            ),
        )

        avatar_wrapper = ft.Stack(
            width=64, height=64,
            controls=[
                _avatar_circle,
                ft.Container(
                    width=14, height=14, border_radius=7,
                    bgcolor="#22C55E",
                    border=ft.Border.all(2, "white"),
                    left=46, top=46,
                ),
            ],
        )

        def _rebuild_avatar(b64=None):
            _avatar_circle.content = (
                ft.Image(src=b64, width=64, height=64, fit=ft.BoxFit.COVER)
                if b64
                else ft.Container(
                    width=64, height=64,
                    bgcolor="#3B4BC8",
                    alignment=ft.Alignment(0, 0),
                    content=initials_text,
                )
            )
            page.update()

        def pick_edit_avatar(e):
            if _TKINTER_AVAILABLE:
                root = tk.Tk()
                root.withdraw()
                try:
                    root.attributes("-topmost", True)
                except Exception:
                    pass
                path = filedialog.askopenfilename(
                    title="Choose candidate image",
                    filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.gif"), ("All files", "*.*")]
                )
                root.destroy()
                if path:
                    try:
                        with open(path, "rb") as f2:
                            data = f2.read()
                        ext  = os.path.splitext(path)[1].lower().lstrip(".")
                        mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "gif": "gif"}.get(ext, "png")
                        b64  = f"data:image/{mime};base64," + base64.b64encode(data).decode()
                        edit_avatar_b64["value"] = b64
                        _rebuild_avatar(b64)
                        page.update()
                    except Exception as ex:
                        print(f"[Avatar load error] {ex}")
            else:
                page.overlay.append(_no_tkinter_dialog())
                page.update()

        # ── Field style ────────────────────────────────────────────────────────
        _fs = dict(
            border_radius=10,
            content_padding=ft.Padding(left=16, right=16, top=14, bottom=14),
            text_size=15,
            text_style=ft.TextStyle(color="#111827"),
            label_style=ft.TextStyle(color="#9CA3AF", size=12),
            border_color="#E5E7EB",
            focused_border_color="#2563EB",
            focused_border_width=2,
            cursor_color="#111827",
            bgcolor="#F9FAFB",
            filled=True,
            fill_color="#F9FAFB",
        )

        edit_name = ft.TextField(value=c["name"], label="FULL NAME", **_fs)

        _position_options = ["Senator", "Representative", "Mayor", "Governor", "President", "Vice President"]
        pos_val = c["position"] if c["position"] in _position_options else _position_options[0]
        def _black_option(p):
            return ft.dropdown.Option(
                key=p,
                content=ft.Text(p, size=15, color="#111827", weight=ft.FontWeight.W_400),
            )

        edit_pos_dd = ft.Dropdown(
            value=pos_val,
            label="POSITION",
            border_radius=10,
            content_padding=ft.Padding(left=16, right=16, top=14, bottom=14),
            text_size=15,
            color="#111827",
            label_style=ft.TextStyle(color="#9CA3AF", size=12),
            border_color="#E5E7EB",
            focused_border_color="#2563EB",
            focused_border_width=2,
            bgcolor="#F9FAFB",
            filled=True,
            fill_color="#F9FAFB",
            expand=True,
            options=[_black_option(p) for p in _position_options],
        )

        _party_options = ["Democratic", "Republican", "Independent", "Green", "Libertarian", "Other"]
        party_val = c["party"] if c["party"] in _party_options else _party_options[0]
        def _black_party_option(p):
            return ft.dropdown.Option(
                key=p,
                content=ft.Text(p, size=15, color="#111827", weight=ft.FontWeight.W_400),
            )

        edit_party_dd = ft.Dropdown(
            value=party_val,
            label="PARTY AFFILIATION",
            border_radius=10,
            content_padding=ft.Padding(left=16, right=16, top=14, bottom=14),
            text_size=15,
            color="#111827",
            label_style=ft.TextStyle(color="#9CA3AF", size=12),
            border_color="#E5E7EB",
            focused_border_color="#2563EB",
            focused_border_width=2,
            bgcolor="#F9FAFB",
            filled=True,
            fill_color="#F9FAFB",
            expand=True,
            options=[_black_party_option(p) for p in _party_options],
        )

        edit_promise = ft.TextField(
            value=c.get("campaign_promise", ""),
            label="CAMPAIGN PROMISE",
            multiline=True, min_lines=4, max_lines=6,
            border_radius=10,
            content_padding=ft.Padding(left=16, right=16, top=14, bottom=14),
            text_size=15,
            text_style=ft.TextStyle(color="#111827"),
            label_style=ft.TextStyle(color="#9CA3AF", size=12),
            border_color="#E5E7EB",
            focused_border_color="#2563EB",
            focused_border_width=2,
            cursor_color="#111827",
            bgcolor="#F9FAFB",
            filled=True,
            fill_color="#F9FAFB",
            expand=True,
        )

        overlay_container = {"ref": None}

        def _close_overlay(e=None):
            if overlay_container["ref"] in page.overlay:
                page.overlay.remove(overlay_container["ref"])
                page.update()

        def save_edit(e):
            name  = edit_name.value.strip()
            pos   = edit_pos_dd.value or ""
            party = edit_party_dd.value or ""
            if not name:
                edit_name.error_text = "Name is required"
                edit_name.update()
                return
            edit_name.error_text = None
            update_kwargs = {
                "name": name,
                "position": pos,
                "party": party,
                "campaign_promise": edit_promise.value.strip(),
            }
            if edit_avatar_b64["value"]:
                update_kwargs["avatar"] = edit_avatar_b64["value"]
            election_store.update_candidate(idx, **update_kwargs)
            _close_overlay()
            rebuild_candidates_grid()

        modal_card = ft.Container(
            width=420,
            bgcolor="white",
            border_radius=20,
            shadow=ft.BoxShadow(blur_radius=48, spread_radius=0, color="#29000000", offset=ft.Offset(0, 16)),
            padding=0,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            on_click=lambda e: None,
            content=ft.Column(
                tight=True, spacing=0,
                controls=[
                    # ── Avatar + Full Name row ─────────────────────────────────
                    ft.Container(
                        padding=ft.Padding(left=24, right=24, top=28, bottom=16),
                        content=ft.Row(
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=16,
                            controls=[
                                ft.GestureDetector(on_tap=pick_edit_avatar, content=avatar_wrapper),
                                ft.Container(expand=True, content=edit_name),
                            ],
                        ),
                    ),
                    # ── Position & Party ──────────────────────────────────────
                    ft.Container(
                        padding=ft.Padding(left=24, right=24, top=0, bottom=16),
                        content=ft.Row(spacing=12, controls=[edit_pos_dd, edit_party_dd]),
                    ),
                    # ── Campaign Promise ──────────────────────────────────────
                    ft.Container(
                        padding=ft.Padding(left=24, right=24, top=0, bottom=24),
                        content=edit_promise,
                    ),
                    # ── Footer buttons ────────────────────────────────────────
                    ft.Container(
                        padding=ft.Padding(left=20, right=20, top=14, bottom=20),
                        content=ft.Row(
                            spacing=10,
                            controls=[
                                ft.Container(
                                    expand=True, height=50,
                                    bgcolor="#2563EB",
                                    border_radius=12,
                                    animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
                                    on_click=save_edit,
                                    on_hover=lambda e: (
                                        setattr(e.control, "bgcolor", "#1D4ED8" if e.data else "#2563EB"),
                                        e.control.update(),
                                    ),
                                    alignment=ft.Alignment(0, 0),
                                    content=ft.Row(
                                        alignment=ft.MainAxisAlignment.CENTER, spacing=8,
                                        controls=[
                                            ft.Icon(ft.Icons.CHECK_ROUNDED, color="white", size=18),
                                            ft.Text("Save", size=15, weight=ft.FontWeight.W_700, color="white"),
                                        ],
                                    ),
                                ),
                                ft.Container(
                                    width=110, height=50,
                                    bgcolor="white",
                                    border_radius=12,
                                    border=ft.Border.all(1.5, "#D1D5DB"),
                                    animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
                                    on_click=_close_overlay,
                                    on_hover=lambda e: (
                                        setattr(e.control, "bgcolor", "#F3F4F6" if e.data else "white"),
                                        e.control.update(),
                                    ),
                                    alignment=ft.Alignment(0, 0),
                                    content=ft.Row(
                                        alignment=ft.MainAxisAlignment.CENTER, spacing=6,
                                        controls=[
                                            ft.Icon(ft.Icons.CLOSE_ROUNDED, color="#6B7280", size=16),
                                            ft.Text("Cancel", size=15, weight=ft.FontWeight.W_600, color="#6B7280"),
                                        ],
                                    ),
                                ),
                            ],
                        ),
                    ),
                ],
            ),
        )

        backdrop = ft.Container(
            expand=True,
            bgcolor="#66000000",
            alignment=ft.Alignment(0, 0),
            on_click=_close_overlay,
            content=ft.GestureDetector(on_tap=lambda e: None, content=modal_card),
        )
        overlay_container["ref"] = backdrop
        page.overlay.append(backdrop)
        page.update()
    # ── Delete confirmation ────────────────────────────────────────────────────
    def confirm_delete(idx):
        c = candidates[idx]

        def do_delete(e):
            election_store.delete_candidate(idx)
            dialog.open = False
            page.update()
            rebuild_candidates_grid()

        def close(e):
            dialog.open = False
            page.update()

        dialog = ft.AlertDialog(
            modal=True,
            bgcolor="white",
            shape=ft.RoundedRectangleBorder(radius=14),
            title=ft.Row(controls=[
                ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=DELETE_RED, size=24),
                ft.Container(width=8),
                ft.Text("Delete Candidate", size=19, weight=ft.FontWeight.BOLD, color="#111827"),
            ]),
            content=ft.Text(
                f'Are you sure you want to delete "{c["name"]}"?\nThis action cannot be undone.',
                size=15, color="#374151",
            ),
            actions=[
                ft.TextButton("Cancel", on_click=close, style=ft.ButtonStyle(color="#6B7280")),
                ft.ElevatedButton(
                    "Delete",
                    bgcolor=DELETE_RED, color="white",
                    on_click=do_delete,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    # ── Add candidate handler ──────────────────────────────────────────────────
    def on_add_candidate(e):
        name  = add_name_field.value.strip()
        pos   = add_pos_field.value.strip()
        party = add_party_field.value.strip()

        has_error = False
        for field, err, msg in [
            (add_name_field,  add_name_err,  "Candidate name is required"),
            (add_pos_field,   add_pos_err,   "Position is required"),
            (add_party_field, add_party_err, "Party affiliation is required"),
        ]:
            if not field.value.strip():
                err.value   = msg
                err.visible = True
                has_error   = True
            else:
                err.visible = False

        page.update()
        if has_error:
            return

        election_store.add_candidate(
            name=name,
            position=pos,
            party=party,
            avatar=new_avatar_b64["value"],
        )

        # Reset form
        add_name_field.value  = ""
        add_pos_field.value   = ""
        add_party_field.value = ""
        new_avatar_path["value"] = None
        new_avatar_b64["value"]  = None
        new_avatar_preview.content = ft.Icon(ft.Icons.PERSON, size=44, color="#9CA3AF")
        new_avatar_preview.visible = False
        new_avatar_label.value = "No image chosen"
        new_avatar_label.color = "#9CA3AF"
        page.update()

        rebuild_candidates_grid()
        show_success_snack(f'"{name}" added successfully!')

    def show_success_snack(msg):
        page.snack_bar = ft.SnackBar(
            content=ft.Row(controls=[
                ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color="white", size=18),
                ft.Container(width=8),
                ft.Text(msg, color="white", size=14),
            ]),
            bgcolor="#16A34A",
            duration=2500,
        )
        page.snack_bar.open = True
        page.update()

    # ── Build initial grid ─────────────────────────────────────────────────────
    rebuild_candidates_grid()

    add_candidate_section = ft.Container(
        key=ft.ScrollKey("add_candidate"),
        content=ft.Column(controls=[
            # ── Section title ──────────────────────────────────────────────
            ft.Text("Manage Candidates", size=28, weight=ft.FontWeight.BOLD, color="#111827"),
            ft.Text("Add, view, and delete candidates", size=14, color="#6B7280"),
            ft.Container(height=20),

            # ── Add New Candidate heading ──────────────────────────────────
            ft.Text(
                spans=[
                    ft.TextSpan("+ ", style=ft.TextStyle(size=20, weight=ft.FontWeight.BOLD, color=ADD_GREEN)),
                    ft.TextSpan("Add New Candidate", style=ft.TextStyle(size=20, weight=ft.FontWeight.BOLD, color="#111827")),
                ],
            ),
            ft.Container(height=12),

            # ── Form card — light green bg, green border ───────────────────
            ft.Container(
                border=create_border("#A7F3D0", 1.5),
                border_radius=12,
                padding=ft.Padding(left=28, right=28, top=24, bottom=24),
                bgcolor="#F0FDF4",
                content=ft.Column(spacing=14, controls=[
                    # Row 1: Name + Position
                    ft.Row(spacing=24, controls=[
                        ft.Column(expand=True, spacing=6, controls=[
                            ft.Text("Candidate Name", size=14, weight=ft.FontWeight.W_500, color="#111827"),
                            add_name_field,
                            add_name_err,
                        ]),
                        ft.Column(expand=True, spacing=6, controls=[
                            ft.Text("Position", size=14, weight=ft.FontWeight.W_500, color="#111827"),
                            add_pos_field,
                            add_pos_err,
                        ]),
                    ]),
                    # Row 2: Party + Image upload
                    ft.Row(
                        spacing=24,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        controls=[
                            ft.Column(expand=True, spacing=6, controls=[
                                ft.Text("Party Affiliation", size=14, weight=ft.FontWeight.W_500, color="#111827"),
                                add_party_field,
                                add_party_err,
                            ]),
                            ft.Column(expand=True, spacing=6, controls=[
                                ft.Text("Upload Candidate Image", size=14, weight=ft.FontWeight.W_500, color="#111827"),
                                new_avatar_label,
                                choose_img_btn,
                            ]),
                        ],
                    ),
                    ft.Container(height=4),
                    animated_btn(
                        content=ft.Row(
                            tight=True,
                            alignment=ft.MainAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(ft.Icons.ADD, color="white", size=20),
                                ft.Container(width=8),
                                ft.Text("Add Candidate", color="white", size=15, weight=ft.FontWeight.W_600),
                            ],
                        ),
                        bgcolor="#16A34A",
                        on_click=on_add_candidate,
                        border_radius=8, height=48, width=190,
                    ),
                ]),
            ),
            ft.Container(height=40),
        ]),
    )

    view_candidates_section = ft.Container(
        key=ft.ScrollKey("view_candidates"),
        content=ft.Column(controls=[
            # ── View & Manage ──────────────────────────────────────────────
            ft.Row(
                tight=True,
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.REMOVE_RED_EYE_OUTLINED, color=ACCENT, size=22),
                    ft.Text("View & Manage Candidates", size=20, weight=ft.FontWeight.BOLD, color="#111827"),
                ],
            ),
            ft.Container(height=14),
            candidates_grid,
            ft.Container(height=40),
        ]),
    )

    # ══════════════════════════════════════════════════════════════════════════
    # DOWNLOAD RESULTS SECTION
    # ══════════════════════════════════════════════════════════════════════════

    def generate_pdf_report(save_path):
        """Generate a real PDF election results report using reportlab."""
        if not _REPORTLAB_AVAILABLE:
            return False, "reportlab not installed"
        try:
            doc = SimpleDocTemplate(
                save_path,
                pagesize=letter,
                rightMargin=0.75 * inch, leftMargin=0.75 * inch,
                topMargin=0.75 * inch, bottomMargin=0.75 * inch,
            )
            styles = getSampleStyleSheet()
            story = []
            total = sum(c["votes"] for c in candidates)

            # ── Title ──────────────────────────────────────────
            title_style = ParagraphStyle(
                "Title", parent=styles["Title"],
                fontSize=26, textColor=rl_colors.HexColor("#111827"),
                spaceAfter=6,
            )
            story.append(Paragraph("Election Results Report", title_style))

            sub_style = ParagraphStyle(
                "Sub", parent=styles["Normal"],
                fontSize=11, textColor=rl_colors.HexColor("#6B7280"),
                spaceAfter=4,
            )
            story.append(Paragraph(
                f"Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}",
                sub_style,
            ))
            story.append(HRFlowable(width="100%", thickness=1, color=rl_colors.HexColor("#E5E7EB"), spaceAfter=16))

            # ── Summary stats ──────────────────────────────────
            heading_style = ParagraphStyle(
                "Heading", parent=styles["Heading2"],
                fontSize=14, textColor=rl_colors.HexColor("#111827"),
                spaceBefore=10, spaceAfter=8,
            )
            story.append(Paragraph("Summary", heading_style))

            summary_data = [
                ["Metric", "Value"],
                ["Total Candidates", str(len(candidates))],
                ["Total Votes Cast", str(total)],
                ["Election Status", "In Progress" if total == 0 else "Active"],
            ]
            summary_table = Table(summary_data, colWidths=[3 * inch, 3 * inch])
            summary_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#4F46E5")),
                ("TEXTCOLOR",  (0, 0), (-1, 0), rl_colors.white),
                ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE",   (0, 0), (-1, 0), 11),
                ("FONTSIZE",   (0, 1), (-1, -1), 11),
                ("BACKGROUND", (0, 1), (-1, -1), rl_colors.HexColor("#F9FAFB")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [rl_colors.white, rl_colors.HexColor("#F3F4F6")]),
                ("GRID",       (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
                ("PADDING",    (0, 0), (-1, -1), 8),
                ("ALIGN",      (1, 0), (1, -1), "CENTER"),
            ]))
            story.append(summary_table)
            story.append(Spacer(1, 18))

            # ── Detailed results ───────────────────────────────
            story.append(Paragraph("Detailed Results", heading_style))

            sorted_candidates = sorted(
                candidates, key=lambda c: c["votes"], reverse=True
            )
            detail_data = [["Rank", "Candidate", "Position", "Party", "Votes", "%"]]
            medals = ["1st", "2nd", "3rd"]
            for i, c in enumerate(sorted_candidates):
                v = c["votes"]
                pct = f"{round(v / total * 100)}%" if total > 0 else "0%"
                detail_data.append([
                    medals[i] if i < 3 else str(i + 1),
                    c["name"], c["position"], c["party"], str(v), pct,
                ])

            col_widths = [0.6 * inch, 1.6 * inch, 1.3 * inch, 1.5 * inch, 0.7 * inch, 0.6 * inch]
            detail_table = Table(detail_data, colWidths=col_widths)
            detail_style = [
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#111827")),
                ("TEXTCOLOR",  (0, 0), (-1, 0), rl_colors.white),
                ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE",   (0, 0), (-1, 0), 10),
                ("FONTSIZE",   (0, 1), (-1, -1), 10),
                ("GRID",       (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
                ("PADDING",    (0, 0), (-1, -1), 7),
                ("ALIGN",      (4, 0), (-1, -1), "CENTER"),
            ]
            for row_i, c in enumerate(sorted_candidates, start=1):
                color_hex = c["color"]
                detail_style.append(
                    ("TEXTCOLOR", (1, row_i), (1, row_i), rl_colors.HexColor(color_hex))
                )
                detail_style.append(
                    ("FONTNAME", (1, row_i), (1, row_i), "Helvetica-Bold")
                )
                bg = rl_colors.white if row_i % 2 == 0 else rl_colors.HexColor("#F9FAFB")
                detail_style.append(("BACKGROUND", (0, row_i), (-1, row_i), bg))

            detail_table.setStyle(TableStyle(detail_style))
            story.append(detail_table)
            story.append(Spacer(1, 18))

            # ── Footer ─────────────────────────────────────────
            story.append(HRFlowable(width="100%", thickness=1, color=rl_colors.HexColor("#E5E7EB")))
            footer_style = ParagraphStyle(
                "Footer", parent=styles["Normal"],
                fontSize=9, textColor=rl_colors.HexColor("#9CA3AF"),
                spaceBefore=8, alignment=1,
            )
            story.append(Paragraph(
                "This report was automatically generated by the Voting System Dashboard.",
                footer_style,
            ))

            doc.build(story)
            return True, save_path
        except PermissionError:
            return False, (
                f"Permission denied: '{save_path}'. The file may be open in "
                f"another program — close it and try again."
            )
        except Exception as ex:
            return False, str(ex)

    def on_download_pdf(e):
        """Ask where to save, generate PDF, show result dialog."""
        if _TKINTER_AVAILABLE:
            root = tk.Tk()
            root.withdraw()
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            save_path = filedialog.asksaveasfilename(
                title="Save Election Results PDF",
                defaultextension=".pdf",
                filetypes=[("PDF Files", "*.pdf")],
                initialfile="election_results.pdf",
            )
            root.destroy()
            if not save_path:
                return
        else:
            save_path = os.path.join(tempfile.gettempdir(), "election_results.pdf")

        ok, result = generate_pdf_report(save_path)

        # A locked/open file (e.g. the previous download still open in a
        # PDF viewer) shows up as a permission error. Rather than failing
        # outright, retry once with a unique filename so the user doesn't
        # have to close anything or click Download again.
        if not ok and isinstance(result, str) and "Permission denied" in result:
            base, ext = os.path.splitext(save_path)
            retry_path = f"{base}_{datetime.now().strftime('%H%M%S')}{ext}"
            ok, result = generate_pdf_report(retry_path)
            if ok:
                save_path = retry_path

        _show_download_done_dialog(save_path if ok else result, ok)

    def _show_download_done_dialog(path_or_err, success):
        def close(e):
            dlg.open = False
            page.update()

        total = sum(c["votes"] for c in candidates)
        sorted_c = sorted(candidates, key=lambda c: c["votes"], reverse=True)

        def result_row(rank, name, votes, color):
            pct = round(votes / total * 100) if total > 0 else 0
            medals = {1: "🥇", 2: "🥈", 3: "🥉"}
            return ft.Container(
                bgcolor="#F8FAFC",
                border_radius=10,
                padding=ft.Padding(left=14, right=14, top=12, bottom=12),
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Row(spacing=8, controls=[
                                    ft.Text(medals.get(rank, ""), size=18),
                                    ft.Text(name, size=14, weight=ft.FontWeight.W_600, color="#111827"),
                                ]),
                                ft.Text(f"{votes} votes · {pct}%", size=13, weight=ft.FontWeight.BOLD, color=color),
                            ],
                        ),
                        ft.Container(
                            bgcolor="#E5E7EB", border_radius=4, height=6,
                            content=ft.Container(
                                bgcolor=color, border_radius=4,
                                width=260 * pct / 100, height=6,
                            ),
                        ),
                    ],
                ),
            )

        dlg = ft.AlertDialog(
            modal=True,
            bgcolor="transparent",
            shape=ft.RoundedRectangleBorder(radius=20),
            title=None,
            title_padding=ft.Padding(0, 0, 0, 0),
            content_padding=ft.Padding(0, 0, 0, 0),
            content=ft.Container(
                width=420,
                border_radius=20,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Column(
                    tight=True, spacing=0,
                    controls=[
                        # Header
                        ft.Container(
                            bgcolor="#EA580C" if success else "#DC2626",
                            padding=ft.Padding(left=24, right=24, top=22, bottom=22),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Row(spacing=12, controls=[
                                        ft.Container(
                                            width=42, height=42, border_radius=21,
                                            bgcolor=with_alpha("#FFFFFF", "22"),
                                            content=ft.Icon(
                                                ft.Icons.CHECK_CIRCLE_ROUNDED if success else ft.Icons.ERROR_ROUNDED,
                                                color="white", size=24,
                                            ),
                                            alignment=ft.Alignment(0, 0),
                                        ),
                                        ft.Text(
                                            "PDF Downloaded!" if success else "Download Failed",
                                            size=18, weight=ft.FontWeight.BOLD, color="white",
                                        ),
                                    ]),
                                    ft.IconButton(
                                        icon=ft.Icons.CLOSE, icon_color="#FFFFFF99", icon_size=18,
                                        on_click=close,
                                        style=ft.ButtonStyle(overlay_color=ft.Colors.TRANSPARENT),
                                    ),
                                ],
                            ),
                        ),
                        # Stats strip
                        ft.Container(
                            bgcolor="#FFF7ED" if success else "#FEF2F2",
                            padding=ft.Padding(left=24, right=24, top=14, bottom=14),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_AROUND,
                                controls=[
                                    ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, controls=[
                                        ft.Text(str(total), size=22, weight=ft.FontWeight.BOLD, color="#EA580C" if success else "#DC2626"),
                                        ft.Text("Total Votes", size=11, color="#6B7280"),
                                    ]),
                                    ft.Container(width=1, height=36, bgcolor="#FED7AA" if success else "#FCA5A5"),
                                    ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, controls=[
                                        ft.Text(str(len(candidates)), size=22, weight=ft.FontWeight.BOLD, color="#EA580C" if success else "#DC2626"),
                                        ft.Text("Candidates", size=11, color="#6B7280"),
                                    ]),
                                    ft.Container(width=1, height=36, bgcolor="#FED7AA" if success else "#FCA5A5"),
                                    ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, controls=[
                                        ft.Text("PDF", size=22, weight=ft.FontWeight.BOLD, color="#EA580C" if success else "#DC2626"),
                                        ft.Text("Format", size=11, color="#6B7280"),
                                    ]),
                                ],
                            ),
                        ),
                        # Results breakdown (only if success)
                        *(
                            [ft.Container(
                                bgcolor="white",
                                padding=ft.Padding(left=20, right=20, top=16, bottom=8),
                                content=ft.Column(
                                    spacing=8,
                                    controls=[
                                        ft.Text("Results Breakdown", size=13, weight=ft.FontWeight.W_600, color="#6B7280"),
                                        *[result_row(i + 1, c["name"], c["votes"], c["color"])
                                          for i, c in enumerate(sorted_c)],
                                    ],
                                ),
                            )] if success else [
                                ft.Container(
                                    bgcolor="white",
                                    padding=ft.Padding(left=20, right=20, top=16, bottom=8),
                                    content=ft.Text(path_or_err, size=13, color="#DC2626"),
                                )
                            ]
                        ),
                        # Action button
                        ft.Container(
                            bgcolor="white",
                            padding=ft.Padding(left=20, right=20, top=12, bottom=20),
                            content=ft.FilledButton(
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.CENTER,
                                    spacing=6,
                                    controls=[
                                        ft.Icon(ft.Icons.CHECK_ROUNDED, color="white", size=16),
                                        ft.Text("Done", color="white", size=14, weight=ft.FontWeight.W_600),
                                    ],
                                ),
                                style=ft.ButtonStyle(
                                    bgcolor="#EA580C" if success else "#DC2626",
                                    shape=ft.RoundedRectangleBorder(radius=10),
                                    padding=ft.Padding(left=0, right=0, top=14, bottom=14),
                                ),
                                expand=True,
                                on_click=close,
                            ),
                        ),
                    ],
                ),
            ),
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    # ── Reset All Votes ────────────────────────────────────────────────────────
    def on_reset_votes(e):
        def do_reset(e):
            election_store.reset_all_votes()
            dialog.open = False
            page.update()
            rebuild_candidates_grid()
            show_success_snack("All votes have been reset to 0!")

        def close(e):
            dialog.open = False
            page.update()

        dialog = ft.AlertDialog(
            modal=True,
            bgcolor="white",
            shape=ft.RoundedRectangleBorder(radius=14),
            title=ft.Row(controls=[
                ft.Icon(ft.Icons.RESTART_ALT_ROUNDED, color=DELETE_RED, size=24),
                ft.Container(width=8),
                ft.Text("Reset All Votes", size=19, weight=ft.FontWeight.BOLD, color="#111827"),
            ]),
            content=ft.Text(
                "This will set all candidate vote counts back to 0.\n"
                "This action cannot be undone.",
                size=15, color="#374151",
            ),
            actions=[
                ft.TextButton("Cancel", on_click=close, style=ft.ButtonStyle(color="#6B7280")),
                ft.ElevatedButton(
                    "Reset Votes",
                    bgcolor=DELETE_RED, color="white",
                    on_click=do_reset,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    download_section = ft.Container(
        key=ft.ScrollKey("download"),
        content=ft.Column(controls=[
            ft.Row(controls=[
                ft.Container(width=5, height=30, bgcolor=ACCENT, border_radius=3),
                ft.Container(width=10),
                ft.Text("Download Results", size=22, weight=ft.FontWeight.BOLD, color="#111827"),
            ]),
            ft.Container(height=14),
            ft.Container(
                border=ft.Border.all(1.5, "#F97316"),
                border_radius=12,
                padding=ft.Padding(left=24, right=24, top=18, bottom=18),
                bgcolor="#FFF7ED",
                animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                on_hover=lambda e: (
                    setattr(e.control, "bgcolor", "#FFEAD5" if e.data else "#FFF7ED"),
                    setattr(e.control, "border", ft.Border.all(1.5, "#EA580C") if e.data else ft.Border.all(1.5, "#F97316")),
                    e.control.update(),
                ),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Row(spacing=14, controls=[
                            ft.Icon(ft.Icons.DOWNLOAD_OUTLINED, color="#EA580C", size=30),
                            ft.Column(spacing=2, controls=[
                                ft.Text("Download Vote Results", size=16, weight=ft.FontWeight.BOLD, color="#111827"),
                                ft.Text("Export complete election results and statistics", size=13, color="#6B7280"),
                            ]),
                        ]),
                        animated_btn(
                            content=ft.Row(controls=[
                                ft.Icon(ft.Icons.DOWNLOAD_OUTLINED, color="white", size=18),
                                ft.Container(width=6),
                                ft.Text("Download PDF", color="white", size=14, weight=ft.FontWeight.W_600),
                            ]),
                            bgcolor="#EA580C",
                            on_click=on_download_pdf,
                            border_radius=10, height=46,
                            padding=ft.Padding(18, 0, 18, 0),
                        ),
                    ],
                ),
            ),
            ft.Container(height=40),
        ]),
    )

    # ══════════════════════════════════════════════════════════════════════════
    # MAIN SCROLL CONTENT
    # ══════════════════════════════════════════════════════════════════════════

    main_scroll.controls = [
        ft.Container(
            expand=True,
            padding=ft.Padding(left=32, right=32, top=30, bottom=30),
            content=ft.Column(expand=True, controls=[
                overview_section,
                add_candidate_section,
                view_candidates_section,
                download_section,
            ]),
        )
    ]
    candidates_grid_mounted["value"] = True

    # ══════════════════════════════════════════════════════════════════════════
    # SIDEBAR
    # ══════════════════════════════════════════════════════════════════════════

    sidebar_col    = ft.Column(expand=True, controls=[])
    sidebar_mounted = {"value": False}

    def make_menu_item(icon, text, key):
        is_sel = active_section["value"] == key

        def on_click(e, k=key):
            if k == "logout":
                if state:
                    state.current_step = "auth"
                    state.user_email   = ""
                    state.user_name    = ""
                from app.auth.auth_ui import auth_page as _auth_page
                page.controls.clear()
                page.add(
                    ft.Container(
                        expand=True,
                        content=_auth_page(page, state, page_update_callback),
                    )
                )
                page.update()
                return
            active_section["value"] = k
            rebuild_sidebar()
            page.run_task(scroll_to, k)

        def on_hover(e, k=key):
            if active_section["value"] != k:
                e.control.bgcolor = "#6D28D9" if e.data else None
                e.control.update()

        return ft.Container(
            bgcolor=SIDEBAR_SEL if is_sel else None,
            border_radius=10,
            padding=ft.Padding(left=14, right=14, top=12, bottom=12),
            on_click=on_click,
            on_hover=on_hover,
            animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Row(spacing=12, controls=[
                ft.Icon(icon, color="white", size=20),
                ft.Text(text, color="white", size=16, weight=ft.FontWeight.W_500),
            ]),
        )

    def rebuild_sidebar():
        sidebar_col.controls = [
            # Admin profile chip
            ft.Container(
                border_radius=12,
                padding=10,
                content=ft.Row(controls=[
                    ft.Icon(ft.Icons.SHIELD_OUTLINED, size=42, color="white"),
                    ft.Column(spacing=0, controls=[
                        ft.Text(admin_name, color="white", size=18, weight=ft.FontWeight.BOLD),
                        ft.Text("Administrator", color="#DDD6FE", size=13),
                    ]),
                ]),
            ),
            ft.Container(height=22),
            make_menu_item(ft.Icons.DASHBOARD_OUTLINED,      "Overview",          "overview"),
            make_menu_item(ft.Icons.PERSON_ADD_OUTLINED,     "Add Candidate",     "add_candidate"),
            make_menu_item(ft.Icons.REMOVE_RED_EYE_OUTLINED, "View Candidates",   "view_candidates"),
            make_menu_item(ft.Icons.DOWNLOAD_OUTLINED,       "Download Results",  "download"),
            ft.Container(height=10),
            make_menu_item(ft.Icons.LOGOUT,                  "Logout",            "logout"),
        ]
        if sidebar_mounted["value"]:
            sidebar_col.update()

    rebuild_sidebar()
    sidebar_mounted["value"] = True

    sidebar = ft.Container(
        width=240,
        expand=False,
        bgcolor=SIDEBAR_BG,
        padding=ft.Padding(left=14, right=14, top=30, bottom=30),
        content=sidebar_col,
    )

    return ft.Container(
        expand=True,
        content=ft.Row(
            expand=True,
            spacing=0,
            controls=[sidebar, ft.Container(expand=True, content=main_scroll)],
        ),
    )