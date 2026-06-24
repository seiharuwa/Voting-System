import flet as ft
import math
import asyncio
import os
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


def stat_card(icon, title, value, border_color, bg_color):
    def on_hover(e):
        if e.data:
            e.control.bgcolor = with_alpha(border_color, "20")
            e.control.border = create_border(border_color, width=2)
        else:
            e.control.bgcolor = bg_color
            e.control.border = create_border(border_color, width=1.5)
        e.control.update()

    return ft.Container(
        expand=True,
        height=130,
        border=create_border(border_color),
        border_radius=12,
        padding=20,
        bgcolor=bg_color,
        on_hover=on_hover,
        animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
        content=ft.Column(
            spacing=0,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Icon(icon, size=36, color=border_color),
                        ft.Text(str(value), size=28, weight=ft.FontWeight.BOLD, color=border_color),
                    ],
                ),
                ft.Container(expand=True),
                ft.Text(title, size=15, weight=ft.FontWeight.W_500, color="#555555"),
            ],
        ),
    )


def candidate_item(color, name, votes, percent):
    def on_hover(e):
        e.control.bgcolor = with_alpha(color, "10") if e.data else "white"
        e.control.update()

    return ft.Container(
        bgcolor="white",
        border_radius=10,
        padding=15,
        margin=ft.Margin(left=0, top=0, right=0, bottom=15),
        on_hover=on_hover,
        animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row(
                    controls=[
                        ft.Container(width=16, height=16, bgcolor=color, border_radius=4),
                        ft.Text(name, size=18, color="#000000"),
                    ]
                ),
                ft.Text(f"{votes} votes ({percent}%)", size=18, weight=ft.FontWeight.BOLD, color=color),
            ],
        ),
    )


def build_donut_chart():
    cx, cy = 150, 150
    r_outer, r_inner = 135, 75

    def polar(r, deg):
        rad = math.radians(deg - 90)
        return cx + r * math.cos(rad), cy + r * math.sin(rad)

    def slice_path(start_deg, end_deg, color):
        large = 1 if (end_deg - start_deg) > 180 else 0
        ox1, oy1 = polar(r_outer, start_deg)
        ox2, oy2 = polar(r_outer, end_deg)
        ix1, iy1 = polar(r_inner, end_deg)
        ix2, iy2 = polar(r_inner, start_deg)
        d = (
            f"M {ox1:.2f} {oy1:.2f} "
            f"A {r_outer} {r_outer} 0 {large} 1 {ox2:.2f} {oy2:.2f} "
            f"L {ix1:.2f} {iy1:.2f} "
            f"A {r_inner} {r_inner} 0 {large} 0 {ix2:.2f} {iy2:.2f} Z"
        )
        return f'<path d="{d}" fill="{color}" />'

    gap = 1.5
    slices = [
        (0,         48 * 3.6,  "#2847B8"),
        (48 * 3.6,  82 * 3.6,  "#19A64A"),
        (82 * 3.6,  360,       "#F45A00"),
    ]
    paths = "".join(slice_path(s + gap, e - gap, c) for s, e, c in slices)
    svg = (
        '<svg width="300" height="300" viewBox="0 0 300 300" '
        'xmlns="http://www.w3.org/2000/svg">'
        + paths +
        '</svg>'
    )
    return ft.Image(src=svg.encode("utf-8"), width=300, height=300)


# ──────────────────────────────────────────────────────────────
# MAIN DASHBOARD  –  single scrollable page
# ──────────────────────────────────────────────────────────────

def user_dashboard(page, state=None, page_update_callback=None):
    page.padding = 0
    page.spacing = 0

    user_name = state.user_name if state and state.user_name else "John Doe"
    user_role = state.user_role if state and state.user_role else "Voter"
    user_email = state.user_email if state and getattr(state, "user_email", "") else "user@example.com"

    # Mutable profile info so the sidebar/header can update instantly when the
    # user edits their profile, without requiring a full page rebuild.
    profile_info = {"name": user_name, "email": user_email, "role": user_role, "avatar": None}

    # ── Section refs (populated after build) ──────────────────
    # We keep a dict of key → Container so the sidebar can scroll to them.
    section_refs = {}

    # ── Vote section state – backed by the shared election_store ─
    candidates = election_store.CANDIDATES   # live reference; admin changes appear instantly

    # ── Live vote counts derived from the store ────────────────
    def _get_vote_counts():
        return {c["name"]: c["votes"] for c in election_store.CANDIDATES}

    vote_counts = _get_vote_counts()
    selected_index = {"value": None}
    already_voted  = {"value": False}

    cards_row = ft.Row(spacing=20, expand=True)

    def build_cards():
        cards_row.controls.clear()
        for i, c in enumerate(candidates):
            is_selected = selected_index["value"] == i
            cards_row.controls.append(build_card(i, c, is_selected))

    def build_card(i, c, is_selected):
        border_color = c["color"] if is_selected else "#E5E7EB"
        bg_color     = with_alpha(c["color"], "12") if is_selected else "white"
        voted_this   = already_voted["value"] and selected_index["value"] == i
        voted_other  = already_voted["value"] and selected_index["value"] != i

        # ── Avatar circle with party-color ring when selected ──
        avatar_border = create_border(c["color"], width=3) if is_selected else None
        avatar_bg     = with_alpha(c["color"], "18") if is_selected else "#F3F4F6"
        icon_color    = c["color"] if is_selected else "#9CA3AF"

        # ── Card hover ─────────────────────────────────────────
        def on_card_hover(e):
            if already_voted["value"]:
                return
            if e.data:
                e.control.border = create_border(c["color"], width=2)
                e.control.shadow = ft.BoxShadow(blur_radius=12, color=with_alpha(c["color"], "20"), offset=ft.Offset(0, 4))
            else:
                e.control.border = create_border(border_color, width=1.5)
                e.control.shadow = None
            e.control.update()

        # ── Step 1 button: "Vote Now" ──────────────────────────
        def on_vote_now(e, idx=i):
            if already_voted["value"]:
                return
            selected_index["value"] = idx
            build_cards()
            page.update()

        # ── Step 2: Confirm dialog ─────────────────────────────
        def on_vote_now_confirm(e, idx=i):
            show_confirm_dialog(candidates[idx], idx)

        # ── Button states ──────────────────────────────────────
        if voted_this:
            # Green "Voted" pill — final state
            btn = ft.Container(
                height=50,
                border_radius=12,
                bgcolor="#16A34A",
                shadow=ft.BoxShadow(blur_radius=12, color="#16A34A44", offset=ft.Offset(0, 4)),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, color="white", size=20),
                        ft.Text("Voted", color="white", size=16, weight=ft.FontWeight.W_700),
                    ],
                ),
            )
        elif voted_other:
            # Greyed-out disabled state
            btn = ft.Container(
                height=50,
                border_radius=12,
                bgcolor="#E5E7EB",
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.BLOCK, color="#9CA3AF", size=18),
                        ft.Text("Vote Now", color="#9CA3AF", size=16, weight=ft.FontWeight.W_600),
                    ],
                ),
            )
        elif is_selected:
            # Candidate selected → show "Vote Now" in candidate color with pulse shadow
            def on_confirm_hover(e):
                e.control.bgcolor = c["color"] if not e.data else with_alpha(c["color"], "DD")
                e.control.shadow = ft.BoxShadow(
                    blur_radius=20 if e.data else 12,
                    color=with_alpha(c["color"], "55"),
                    offset=ft.Offset(0, 5 if e.data else 3),
                )
                e.control.update()

            btn = ft.Container(
                height=50,
                border_radius=12,
                bgcolor=c["color"],
                shadow=ft.BoxShadow(blur_radius=12, color=with_alpha(c["color"], "44"), offset=ft.Offset(0, 4)),
                animate=ft.Animation(180, ft.AnimationCurve.EASE_IN_OUT),
                on_hover=on_confirm_hover,
                on_click=on_vote_now_confirm,
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.HOW_TO_VOTE_ROUNDED, color="white", size=20),
                        ft.Text("Vote Now", color="white", size=16, weight=ft.FontWeight.W_700),
                    ],
                ),
            )
        else:
            # Default unselected state
            def on_select_hover(e):
                e.control.bgcolor = "#2443C2" if e.data else "#3B52D4"
                e.control.update()

            btn = ft.Container(
                height=48,
                border_radius=10,
                bgcolor="#3B52D4",
                animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
                on_hover=on_select_hover,
                on_click=on_vote_now,
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.CHECK_BOX_OUTLINED, color="white", size=18),
                        ft.Text("Vote Now", color="white", size=15, weight=ft.FontWeight.W_600),
                    ],
                ),
            )

        # ── Selected badge ─────────────────────────────────────
        selected_badge = ft.Container(
            visible=is_selected and not already_voted["value"],
            bgcolor=with_alpha(c["color"], "20"),
            border_radius=20,
            padding=ft.Padding(left=12, right=12, top=4, bottom=4),
            border=create_border(c["color"], width=1),
            content=ft.Row(
                spacing=4,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.RADIO_BUTTON_CHECKED, color=c["color"], size=13),
                    ft.Text("Selected", size=12, color=c["color"], weight=ft.FontWeight.W_600),
                ],
            ),
        )

        return ft.Container(
            expand=True,
            border=create_border(border_color, width=1.5),
            border_radius=12,
            bgcolor="white",
            padding=ft.Padding(left=24, right=24, top=36, bottom=28),
            on_hover=on_card_hover,
            on_click=lambda e: e.page.update(),
            animate=ft.Animation(180, ft.AnimationCurve.EASE_IN_OUT),
            opacity=0.55 if voted_other else 1.0,
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                controls=[
                    # Avatar
                    ft.Container(
                        width=96, height=96, border_radius=48,
                        bgcolor="#F3F4F6",
                        border=avatar_border,
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        alignment=ft.Alignment(0, 0),
                        content=(
                            ft.Image(src=c["avatar"], width=96, height=96, fit=ft.BoxFit.COVER)
                            if c.get("avatar")
                            else ft.Icon(ft.Icons.ACCOUNT_CIRCLE_OUTLINED, size=68, color="#9CA3AF")
                        ),
                    ),
                    ft.Container(height=6),
                    ft.Text(c["name"], size=18, weight=ft.FontWeight.BOLD, color="#111827"),
                    ft.Text(c["position"], size=13, color="#6B7280", weight=ft.FontWeight.W_400),
                    ft.Text(c["party"], size=13, color=c["color"], weight=ft.FontWeight.W_400),
                    selected_badge,
                    ft.Container(height=10),
                    btn,
                ],
            ),
        )

    # ── Step 2: Confirm dialog ─────────────────────────────────
    def show_confirm_dialog(candidate, idx):
        def on_cancel(e):
            dialog.open = False
            page.update()

        def on_confirm(e):
            dialog.open = False
            already_voted["value"] = True
            # ── Increment via shared store ─────────────────────
            election_store.increment_vote(idx)
            # Re-sync local vote_counts from the store
            vote_counts.clear()
            vote_counts.update(_get_vote_counts())
            build_cards()
            page.update()
            refresh_overview()
            show_success_dialog(candidate["name"], candidate["color"])

        color = candidate["color"]

        dialog = ft.AlertDialog(
            modal=True,
            bgcolor="transparent",
            shape=ft.RoundedRectangleBorder(radius=20),
            title=None,
            title_padding=ft.Padding(0, 0, 0, 0),
            content_padding=ft.Padding(0, 0, 0, 0),
            content=ft.Container(
                width=400,
                border_radius=20,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                bgcolor="white",
                content=ft.Column(
                    spacing=0,
                    tight=True,
                    controls=[
                        # Header
                        ft.Container(
                            bgcolor=color,
                            padding=ft.Padding(left=24, right=24, top=28, bottom=28),
                            alignment=ft.Alignment(0, 0),
                            content=ft.Column(
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                alignment=ft.MainAxisAlignment.CENTER,
                                spacing=10,
                                controls=[
                                    ft.Container(
                                        width=68,
                                        height=68,
                                        border_radius=34,
                                        bgcolor="white",
                                        content=ft.Icon(ft.Icons.HOW_TO_VOTE_ROUNDED, size=40, color=color),
                                        alignment=ft.Alignment(0, 0),
                                        shadow=ft.BoxShadow(
                                            blur_radius=16,
                                            color=with_alpha(color, "55"),
                                            offset=ft.Offset(0, 4),
                                        ),
                                    ),
                                    ft.Text(
                                        "Confirm Your Vote",
                                        size=20,
                                        weight=ft.FontWeight.BOLD,
                                        color="white",
                                        text_align=ft.TextAlign.CENTER,
                                    ),
                                ],
                            ),
                        ),

                        # Body
                        ft.Container(
                            bgcolor="white",
                            padding=ft.Padding(left=28, right=28, top=24, bottom=28),
                            content=ft.Column(
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=14,
                                controls=[
                                    ft.Text(
                                        "You are about to vote for:",
                                        size=14,
                                        color="#6B7280",
                                        text_align=ft.TextAlign.CENTER,
                                    ),
                                    ft.Container(
                                        bgcolor=with_alpha(color, "0D"),
                                        border_radius=14,
                                        border=create_border(color, width=1.5),
                                        padding=ft.Padding(left=16, right=16, top=14, bottom=14),
                                        content=ft.Row(
                                            spacing=14,
                                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                            controls=[
                                                ft.Container(
                                                    width=46,
                                                    height=46,
                                                    border_radius=23,
                                                    bgcolor=with_alpha(color, "18"),
                                                    content=ft.Icon(ft.Icons.PERSON_ROUNDED, size=28, color=color),
                                                    alignment=ft.Alignment(0, 0),
                                        ),
                                                ft.Column(
                                                    spacing=2,
                                                    expand=True,
                                                    controls=[
                                                        ft.Text(candidate["name"], size=16, weight=ft.FontWeight.BOLD, color="#111827"),
                                                        ft.Text(candidate["position"], size=13, color="#6B7280"),
                                                        ft.Text(candidate["party"], size=12, color=color, weight=ft.FontWeight.W_600),
                                                    ],
                                                ),
                                            ],
                                        ),
                                    ),
                                    ft.Container(height=2),
                                    ft.Row(
                                        spacing=12,
                                        controls=[
                                            ft.Container(
                                                expand=True,
                                                height=48,
                                                border_radius=12,
                                                bgcolor="#F3F4F6",
                                                border=create_border("#D1D5DB", width=1),
                                                on_click=on_cancel,
                                                content=ft.Row(
                                                    alignment=ft.MainAxisAlignment.CENTER,
                                                    spacing=6,
                                                    controls=[
                                                        ft.Icon(ft.Icons.CLOSE, size=16, color="#6B7280"),
                                                        ft.Text("Cancel", size=15, color="#6B7280", weight=ft.FontWeight.W_600),
                                                    ],
                                                ),
                                            ),
                                            ft.Container(
                                                expand=True,
                                                height=48,
                                                border_radius=12,
                                                bgcolor=color,
                                                shadow=ft.BoxShadow(
                                                    blur_radius=12,
                                                    color=with_alpha(color, "50"),
                                                    offset=ft.Offset(0, 4),
                                                ),
                                                on_click=on_confirm,
                                                content=ft.Row(
                                                    alignment=ft.MainAxisAlignment.CENTER,
                                                    spacing=6,
                                                    controls=[
                                                        ft.Icon(ft.Icons.CHECK_ROUNDED, size=18, color="white"),
                                                        ft.Text("Confirm Vote", size=15, color="white", weight=ft.FontWeight.W_700),
                                                    ],
                                                ),
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        ),
                    ],
                ),
            ),
            actions=[],
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    # ── Step 3: Success dialog ─────────────────────────────────
    def show_success_dialog(candidate_name, candidate_color="#16A34A"):
        def close(e):
            dialog.open = False
            page.update()

        dialog = ft.AlertDialog(
            modal=True,
            bgcolor="transparent",  # Changed from "#16A34A" to "transparent"
            shape=ft.RoundedRectangleBorder(radius=20),
            title=None,
            title_padding=ft.Padding(0, 0, 0, 0),
            content_padding=ft.Padding(0, 0, 0, 0),
            content=ft.Container(   # Wrapped in a Container to clip corners cleanly
                width=380,
                border_radius=20,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Column(
                    spacing=0,
                    tight=True,
                    controls=[
                        # ── Green header ────────────────────────────
                        ft.Container(
                            bgcolor="#16A34A",
                            padding=ft.Padding(left=24, right=24, top=30, bottom=28),
                            alignment=ft.Alignment(0, 0),
                            content=ft.Column(
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                alignment=ft.MainAxisAlignment.CENTER,
                                spacing=12,
                                controls=[
                                    ft.Container(
                                        width=76, height=76, border_radius=38,
                                        bgcolor="white",
                                        shadow=ft.BoxShadow(blur_radius=20, color="#16A34A66", offset=ft.Offset(0, 4)),
                                        content=ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED, size=48, color="#16A34A"),
                                        alignment=ft.Alignment(0, 0),
                                    ),
                                    ft.Text(
                                        "Vote Submitted!", 
                                        size=22, 
                                        weight=ft.FontWeight.BOLD, 
                                        color="white",
                                        text_align=ft.TextAlign.CENTER,
                                    ),
                                ],
                            ),
                        ),
                        # ── White body ──────────────────────────────
                        ft.Container(
                            bgcolor="white",
                            padding=ft.Padding(left=28, right=28, top=22, bottom=26),
                            content=ft.Column(
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=14,
                                controls=[
                                    ft.Text(
                                        "You successfully voted for",
                                        size=14, color="#6B7280",
                                        text_align=ft.TextAlign.CENTER,
                                    ),
                                    ft.Text(
                                        candidate_name,
                                        size=20, weight=ft.FontWeight.BOLD,
                                        color="#111827", text_align=ft.TextAlign.CENTER,
                                    ),
                                    ft.Divider(color="#F3F4F6", height=1),
                                    ft.Row(
                                        alignment=ft.MainAxisAlignment.CENTER,
                                        spacing=6,
                                        controls=[
                                            ft.Icon(ft.Icons.LOCK_OUTLINED, size=13, color="#9CA3AF"),
                                            ft.Text("Votes are final and cannot be changed", size=12, color="#9CA3AF"),
                                        ],
                                    ),
                                    ft.Container(
                                        width=float("inf"),
                                        height=48,
                                        border_radius=12,
                                        bgcolor="#16A34A",
                                        shadow=ft.BoxShadow(blur_radius=12, color="#16A34A44", offset=ft.Offset(0, 4)),
                                        on_click=close,
                                        content=ft.Row(
                                            alignment=ft.MainAxisAlignment.CENTER,
                                            spacing=8,
                                            controls=[
                                                ft.Icon(ft.Icons.CHECK_ROUNDED, color="white", size=18),
                                                ft.Text("Done", color="white", size=16, weight=ft.FontWeight.W_700),
                                            ],
                                        ),
                                    ),
                                ],
                            ),
                        ),
                    ],
                ),
            ),
            actions=[],
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()
    build_cards()

    # ── Overview dynamic refs ──────────────────────────────────
    # These text/image controls are updated by refresh_overview()
    # whenever a vote is cast, so the dashboard stays live.
    _ov_total_text   = ft.Text("0", size=28, weight=ft.FontWeight.BOLD, color="#EA580C")
    _ov_chart_ref    = ft.Ref[ft.Image]()
    _ov_items_col    = ft.Column(expand=True, controls=[])

    def _make_donut(counts):
        total = sum(counts.values()) or 1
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
            d = (
                f"M {ox1:.2f} {oy1:.2f} "
                f"A {r_outer} {r_outer} 0 {large} 1 {ox2:.2f} {oy2:.2f} "
                f"L {ix1:.2f} {iy1:.2f} "
                f"A {r_inner} {r_inner} 0 {large} 0 {ix2:.2f} {iy2:.2f} Z"
            )
            return f'<path d="{d}" fill="{color}" />'

        gap = 1.5
        paths = ""
        cursor = 0.0
        for c in election_store.CANDIDATES:
            share = counts.get(c["name"], 0) / total * 360
            paths += slice_path(cursor + gap, cursor + share - gap, c["color"])
            cursor += share

        # Grey placeholder when no votes yet
        if sum(counts.get(c["name"], 0) for c in election_store.CANDIDATES) == 0:
            paths = f'<circle cx="{cx}" cy="{cy}" r="{r_outer}" fill="#E5E7EB"/>'
            paths += f'<circle cx="{cx}" cy="{cy}" r="{r_inner}" fill="white"/>'

        svg = (
            '<svg width="300" height="300" viewBox="0 0 300 300" '
            'xmlns="http://www.w3.org/2000/svg">'
            + paths +
            '</svg>'
        )
        return svg.encode("utf-8")

    def _make_candidate_items(counts):
        total = sum(counts.values()) or 1
        controls = []
        for c in election_store.CANDIDATES:
            v = counts.get(c["name"], 0)
            pct = round(v / total * 100)

            def _on_hover(e, col=c["color"]):
                e.control.bgcolor = with_alpha(col, "10") if e.data else "white"
                e.control.update()

            controls.append(ft.Container(
                bgcolor="white",
                border_radius=10,
                padding=15,
                margin=ft.Margin(left=0, top=0, right=0, bottom=15),
                on_hover=_on_hover,
                animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Row(controls=[
                            ft.Container(width=16, height=16, bgcolor=c["color"], border_radius=4),
                            ft.Text(f"{c['name']} ({c['position']})", size=18, color="#000000"),
                        ]),
                        ft.Text(f"{v} votes ({pct}%)", size=18, weight=ft.FontWeight.BOLD, color=c["color"]),
                    ],
                ),
            ))
        return controls

    # Stat card value texts – kept as refs so we can update them without rebuild
    _stat_total_votes_text = ft.Text("0", size=28, weight=ft.FontWeight.BOLD, color="#EA580C")
    _stat_your_vote_text   = ft.Text("0", size=28, weight=ft.FontWeight.BOLD, color="#16A34A")

    def refresh_overview():
        """Called after every vote to update all live overview widgets."""
        total = sum(vote_counts.values())
        your  = 1 if already_voted["value"] else 0

        # Stat cards
        _stat_total_votes_text.value = str(total)
        _stat_total_votes_text.update()
        _stat_your_vote_text.value = str(your)
        _stat_your_vote_text.update()

        # Donut chart
        _ov_chart_ref.current.src = _make_donut(vote_counts)
        _ov_chart_ref.current.update()

        # Candidate legend items
        _ov_items_col.controls = _make_candidate_items(vote_counts)
        _ov_items_col.update()

    # Populate overview items on first load (all zeros)
    _ov_items_col.controls = _make_candidate_items(vote_counts)

    # ── Section: Overview ──────────────────────────────────────
    welcome_text = ft.Text(f"Welcome, {profile_info['name']}", size=34, weight=ft.FontWeight.BOLD, color="#000000")
    overview_section = ft.Container(
        key=ft.ScrollKey("overview"),
        content=ft.Column(
            controls=[
                welcome_text,
                ft.Text("User Dashboard - Overview", size=18, color="#000000"),
                ft.Container(height=20),
                ft.Text("Overview", size=24, weight=ft.FontWeight.BOLD, color="#000000"),
                ft.Container(height=10),
                ft.Row(
                    spacing=20,
                    controls=[
                        # Total Candidates – static
                        ft.Container(
                            expand=True, height=130,
                            border=create_border("#2563EB"),
                            border_radius=12, padding=20,
                            bgcolor="#EFF6FF",
                            on_hover=lambda e, bc="#2563EB", bg="#EFF6FF": (
                                setattr(e.control, "bgcolor", with_alpha(bc, "20") if e.data else bg),
                                setattr(e.control, "border", create_border(bc, 2) if e.data else create_border(bc, 1.5)),
                                e.control.update(),
                            ),
                            animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                            content=ft.Column(spacing=0, controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.START,
                                    controls=[
                                        ft.Icon(ft.Icons.GROUPS_OUTLINED, size=36, color="#2563EB"),
                                        ft.Text(str(len(candidates)), size=28, weight=ft.FontWeight.BOLD, color="#2563EB"),
                                    ],
                                ),
                                ft.Container(expand=True),
                                ft.Text("Total Candidates", size=15, weight=ft.FontWeight.W_500, color="#555555"),
                            ]),
                        ),
                        # Your Votes – live
                        ft.Container(
                            expand=True, height=130,
                            border=create_border("#16A34A"),
                            border_radius=12, padding=20,
                            bgcolor="#F0FDF4",
                            on_hover=lambda e, bc="#16A34A", bg="#F0FDF4": (
                                setattr(e.control, "bgcolor", with_alpha(bc, "20") if e.data else bg),
                                setattr(e.control, "border", create_border(bc, 2) if e.data else create_border(bc, 1.5)),
                                e.control.update(),
                            ),
                            animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                            content=ft.Column(spacing=0, controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.START,
                                    controls=[
                                        ft.Icon(ft.Icons.FACT_CHECK_OUTLINED, size=36, color="#16A34A"),
                                        _stat_your_vote_text,
                                    ],
                                ),
                                ft.Container(expand=True),
                                ft.Text("Your Votes", size=15, weight=ft.FontWeight.W_500, color="#555555"),
                            ]),
                        ),
                        # Total Votes Cast – live
                        ft.Container(
                            expand=True, height=130,
                            border=create_border("#EA580C"),
                            border_radius=12, padding=20,
                            bgcolor="#FFF7ED",
                            on_hover=lambda e, bc="#EA580C", bg="#FFF7ED": (
                                setattr(e.control, "bgcolor", with_alpha(bc, "20") if e.data else bg),
                                setattr(e.control, "border", create_border(bc, 2) if e.data else create_border(bc, 1.5)),
                                e.control.update(),
                            ),
                            animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                            content=ft.Column(spacing=0, controls=[
                                ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    vertical_alignment=ft.CrossAxisAlignment.START,
                                    controls=[
                                        ft.Icon(ft.Icons.BAR_CHART, size=36, color="#EA580C"),
                                        _stat_total_votes_text,
                                    ],
                                ),
                                ft.Container(expand=True),
                                ft.Text("Total Votes Cast", size=15, weight=ft.FontWeight.W_500, color="#555555"),
                            ]),
                        ),
                    ],
                ),
                ft.Container(height=30),
                ft.Container(
                    expand=True,
                    bgcolor="#F8FAFC",
                    border_radius=14,
                    padding=24,
                    content=ft.Column(controls=[
                        ft.Row(controls=[
                            ft.Icon(ft.Icons.PIE_CHART_OUTLINE, size=28, color="#000000"),
                            ft.Text("Vote Distribution", size=20, weight=ft.FontWeight.BOLD, color="#000000"),
                        ]),
                        ft.Container(height=15),
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_AROUND,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Image(ref=_ov_chart_ref, src=_make_donut(vote_counts), width=300, height=300),
                                _ov_items_col,
                            ],
                        ),
                    ]),
                ),
                ft.Container(height=40),
            ],
        ),
    )
    section_refs["overview"] = overview_section

    # ── Section divider helper ─────────────────────────────────
    def section_divider(label):
        return ft.Container(
            margin=ft.Margin(left=0, right=0, top=10, bottom=20),
            content=ft.Row(controls=[
                ft.Container(width=5, height=30, bgcolor="#4F46E5", border_radius=3),
                ft.Container(width=10),
                ft.Text(label, size=22, weight=ft.FontWeight.BOLD, color="#111827"),
            ]),
        )

    # ── Section: Vote Candidate ────────────────────────────────
    vote_section = ft.Container(
        key=ft.ScrollKey("vote"),
        content=ft.Column(
            controls=[
                ft.Row(spacing=10, controls=[
                    ft.Icon(ft.Icons.CHECK_BOX_OUTLINED, size=26, color="#2443C2"),
                    ft.Text("Vote for Candidate", size=22, weight=ft.FontWeight.BOLD, color="#111827"),
                ]),
                ft.Text(
                    "Select your preferred candidate",
                    size=14, color="#6B7280",
                ),
                ft.Container(height=15),
                cards_row,
                ft.Container(height=40),
            ],
        ),
    )
    section_refs["vote"] = vote_section

    # ── Section: View Candidates ───────────────────────────────
    from view_candidates import view_candidates_page

    # Reuse the same candidates list so avatars stay in sync
    vc_candidates = candidates

    def on_candidate_hover(e, candidate):
        e.control.bgcolor = with_alpha(candidate["color"], "10") if e.data else "white"
        e.control.update()

    def show_candidate_details(candidate):
        def close(e):
            dialog.open = False
            page.update()

        color = candidate["color"]

        # Badge pill helper
        def badge(label, bg, fg):
            return ft.Container(
                bgcolor=bg,
                border_radius=20,
                padding=ft.Padding(left=12, right=12, top=4, bottom=4),
                content=ft.Text(label, size=12, weight=ft.FontWeight.W_600, color=fg),
            )

        dialog = ft.AlertDialog(
            modal=True,
            title=None,
            title_padding=ft.Padding(left=0, right=0, top=0, bottom=0),
            bgcolor="transparent",
            shape=ft.RoundedRectangleBorder(radius=16),
            content_padding=ft.Padding(left=0, right=0, top=0, bottom=0),
            content=ft.Container(
                width=420,
                border_radius=16,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Column(
                    spacing=0,
                    tight=True,
                    controls=[
                        # ── Header banner ──────────────────────────────
                        ft.Container(
                            bgcolor=color,
                            padding=ft.Padding(left=24, right=24, top=20, bottom=20),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Row(
                                        spacing=14,
                                        controls=[
                                            ft.Container(
                                                width=52, height=52,
                                                border_radius=26,
                                                bgcolor="white",
                                                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                                                alignment=ft.Alignment(0, 0),
                                                content=(
                                                    ft.Image(src=candidate["avatar"], width=52, height=52, fit=ft.BoxFit.COVER)
                                                    if candidate.get("avatar")
                                                    else ft.Icon(ft.Icons.PERSON, color=color, size=32)
                                                ),
                                            ),
                                            ft.Column(spacing=2, controls=[
                                                ft.Text(
                                                    candidate["name"],
                                                    size=18,
                                                    weight=ft.FontWeight.BOLD,
                                                    color="white",
                                                ),
                                                ft.Text(
                                                    candidate["position"],
                                                    size=13,
                                                    color="white",
                                                    opacity=0.85,
                                                ),
                                            ]),
                                        ],
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.CLOSE,
                                        icon_color="white",
                                        icon_size=20,
                                        on_click=close,
                                        style=ft.ButtonStyle(overlay_color=ft.Colors.WHITE24),
                                    ),
                                ],
                            ),
                        ),

                        # ── Body ───────────────────────────────────────
                        ft.Container(
                            bgcolor="white",
                            padding=ft.Padding(left=24, right=24, top=20, bottom=20),
                            content=ft.Column(
                                spacing=16,
                                controls=[
                                    # Badges row
                                    ft.Row(
                                        spacing=8,
                                        controls=[
                                            badge(candidate["party"], with_alpha(color, "18"), color),
                                            badge(candidate["position"], "#F3F4F6", "#374151"),
                                        ],
                                    ),

                                    # Divider
                                    ft.Divider(height=1, color="#F3F4F6"),

                                    # Votes counter
                                    ft.Container(
                                        bgcolor="#F8FAFF",
                                        border_radius=10,
                                        padding=ft.Padding(left=16, right=16, top=12, bottom=12),
                                        content=ft.Row(
                                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                            controls=[
                                                ft.Row(spacing=8, controls=[
                                                    ft.Icon(ft.Icons.HOW_TO_VOTE_OUTLINED, color=color, size=20),
                                                    ft.Text("Total Votes", size=14, color="#6B7280"),
                                                ]),
                                                ft.Text(
                                                    str(vote_counts[candidate["name"]]),
                                                    size=22,
                                                    weight=ft.FontWeight.BOLD,
                                                    color=color,
                                                ),
                                            ],
                                        ),
                                    ),

                                    # Campaign promise
                                    ft.Column(
                                        spacing=6,
                                        controls=[
                                            ft.Row(spacing=6, controls=[
                                                ft.Icon(ft.Icons.CAMPAIGN_OUTLINED, color=color, size=18),
                                                ft.Text("Campaign Promise", size=13, weight=ft.FontWeight.W_600, color="#374151"),
                                            ]),
                                            ft.Text(
                                                "Working hard to make our community better every day. "
                                                "Focused on economic growth, education, and healthcare.",
                                                size=13,
                                                color="#6B7280",
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        ),
                    ],
                ),
            ),
            actions=[],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    def _build_vc_row(c, is_last):
        def on_hover(e):
            e.control.bgcolor = "#F1F5FF" if e.data else "white"
            e.control.update()

        row = ft.Container(
            bgcolor="white",
            padding=ft.Padding(left=24, right=24, top=26, bottom=26),
            animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
            on_hover=on_hover,
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(spacing=18, controls=[
                        ft.Container(
                            width=64, height=64, border_radius=32,
                            bgcolor="#F3F4F6",
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            alignment=ft.Alignment(0, 0),
                            content=(
                                ft.Image(src=c["avatar"], width=64, height=64, fit=ft.BoxFit.COVER)
                                if c.get("avatar")
                                else ft.Icon(ft.Icons.ACCOUNT_CIRCLE_OUTLINED, color="#9CA3AF", size=46)
                            ),
                        ),
                        ft.Column(spacing=4, controls=[
                            ft.Text(c["name"], size=18, weight=ft.FontWeight.BOLD, color="#111827"),
                            ft.Row(spacing=0, tight=True, controls=[
                                ft.Text(f"{c['position']} - ", size=14, color="#6B7280"),
                                ft.Text(c["party"], size=14, color=c["color"]),
                            ]),
                        ]),
                    ]),
                    ft.Container(
                        height=38,
                        border_radius=8,
                        bgcolor="#3B52D4",
                        padding=ft.Padding(left=16, right=16, top=0, bottom=0),
                        animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
                        on_click=lambda e, cand=c: show_candidate_details(cand),
                        on_hover=lambda e: (
                            setattr(e.control, "bgcolor", "#2443C2" if e.data else "#3B52D4"),
                            e.control.update(),
                        ),
                        content=ft.Row(
                            spacing=6,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Icon(ft.Icons.REMOVE_RED_EYE_OUTLINED, color="white", size=16),
                                ft.Text("View Details", color="white", size=14, weight=ft.FontWeight.W_600),
                            ],
                        ),
                    ),
                ],
            ),
        )
        if is_last:
            return row
        return ft.Column(spacing=0, controls=[
            row,
            ft.Divider(height=1, color="#F3F4F6"),
        ])

    vc_list = ft.Container(
        bgcolor="white",
        border_radius=12,
        border=create_border("#E5E7EB", width=1),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Column(
            spacing=0,
            controls=[
                _build_vc_row(c, i == len(vc_candidates) - 1)
                for i, c in enumerate(vc_candidates)
            ],
        ),
    )

    view_section = ft.Container(
        key=ft.ScrollKey("view"),
        content=ft.Column(
            controls=[
                ft.Row(spacing=10, controls=[
                    ft.Icon(ft.Icons.REMOVE_RED_EYE_OUTLINED, size=26, color="#16A34A"),
                    ft.Text("View All Candidates", size=22, weight=ft.FontWeight.BOLD, color="#111827"),
                ]),
                ft.Container(height=15),
                vc_list,
                ft.Container(height=40),
            ],
        ),
    )
    section_refs["view"] = view_section

    # ── Section: Download Results ──────────────────────────────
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
            total = sum(vote_counts.values())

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
                candidates, key=lambda c: vote_counts[c["name"]], reverse=True
            )
            detail_data = [["Rank", "Candidate", "Position", "Party", "Votes", "%"]]
            medals = ["1st", "2nd", "3rd"]
            for i, c in enumerate(sorted_candidates):
                v = vote_counts[c["name"]]
                pct = f"{round(v / total * 100)}%" if total > 0 else "0%"
                detail_data.append([
                    medals[i] if i < 3 else str(i + 1),
                    c["name"], c["position"], c["party"], str(v), pct,
                ])

            col_widths = [0.6 * inch, 1.6 * inch, 1.3 * inch, 1.5 * inch, 0.7 * inch, 0.6 * inch]
            detail_table = Table(detail_data, colWidths=col_widths)
            candidate_colors_hex = [c["color"] for c in sorted_candidates]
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

    def on_download_click(e):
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

        total = sum(vote_counts.values())
        sorted_c = sorted(candidates, key=lambda c: vote_counts[c["name"]], reverse=True)
        bar_colors = [c["color"] for c in sorted_c]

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
                                        *[result_row(i + 1, c["name"], vote_counts[c["name"]], c["color"])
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

    def on_download_banner_hover(e):
        if e.data:
            e.control.bgcolor = "#FFEAD5"
            e.control.border = ft.Border.all(1.5, "#EA580C")
        else:
            e.control.bgcolor = "#FFF7ED"
            e.control.border = ft.Border.all(1.5, "#F97316")
        e.control.update()

    dl_section = ft.Container(
        key=ft.ScrollKey("download"),
        content=ft.Column(
            controls=[
                section_divider("Download Vote Results"),
                ft.Container(height=10),
                ft.Container(
                    border=ft.Border.all(1.5, "#F97316"),
                    border_radius=12,
                    bgcolor="#FFF7ED",
                    padding=ft.Padding(left=20, right=20, top=18, bottom=18),
                    on_hover=on_download_banner_hover,
                    animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Row(
                                spacing=14,
                                controls=[
                                    ft.Icon(ft.Icons.DOWNLOAD_OUTLINED, color="#EA580C", size=28),
                                    ft.Column(
                                        spacing=2,
                                        controls=[
                                            ft.Text("Download Vote Results", size=16, weight=ft.FontWeight.BOLD, color="#111827"),
                                            ft.Text("Get the complete election results report", size=13, color="#9A5C2E"),
                                        ],
                                    ),
                                ],
                            ),
                            animated_btn(
                                content=ft.Row(controls=[
                                    ft.Icon(ft.Icons.DOWNLOAD_OUTLINED, color="white", size=18),
                                    ft.Container(width=6),
                                    ft.Text("Download PDF", color="white", size=14, weight=ft.FontWeight.W_600),
                                ]),
                                bgcolor="#EA580C",
                                on_click=on_download_click,
                                border_radius=10, height=46,
                                padding=ft.Padding(18, 0, 18, 0),
                            ),
                        ],
                    ),
                ),
                ft.Container(height=40),
            ],
        ),
    )
    section_refs["download"] = dl_section

    # ── Profile dialog ──────────────────────────────────────────
    AVATAR_SIZE = 64
    BADGE_SIZE = 24
    STACK_SIZE = AVATAR_SIZE + 10  # extra room so the badge never clips

    def build_profile_avatar_content(size=AVATAR_SIZE, icon_size=34):
        """Returns the avatar visual (uploaded photo or default icon)."""
        if profile_info.get("avatar"):
            return ft.Container(
                width=size, height=size, border_radius=size / 2,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                shadow=ft.BoxShadow(blur_radius=14, color="#00000040", offset=ft.Offset(0, 3)),
                content=ft.Image(src=profile_info["avatar"], width=size, height=size, fit=ft.BoxFit.COVER),
            )
        return ft.Container(
            width=size, height=size, border_radius=size / 2,
            bgcolor="white",
            border=ft.Border.all(3, "#E0E7FF"),
            alignment=ft.Alignment(0, 0),
            shadow=ft.BoxShadow(blur_radius=14, color="#00000026", offset=ft.Offset(0, 3)),
            content=ft.Icon(ft.Icons.PERSON_ROUNDED, size=icon_size, color="#4F46E5"),
        )

    def show_profile_dialog(e=None):
        name_field = ft.TextField(
            hint_text="Full Name",
            value=profile_info["name"],
            border_color="#E5E7EB",
            focused_border_color="#4F46E5",
            border_radius=10,
            content_padding=14,
        )
        name_error = ft.Text("", color=ft.Colors.RED, size=12, visible=False)

        # Email is shown for reference only and cannot be edited here.
        email_field = ft.TextField(
            hint_text="Email Address",
            value=profile_info["email"],
            read_only=True,
            disabled=True,
            bgcolor="#F3F4F6",
            color="#6B7280",
            border_color="#E5E7EB",
            border_radius=10,
            content_padding=14,
        )

        avatar_offset = (STACK_SIZE - AVATAR_SIZE) / 2

        # Soft dark veil + camera glyph that fades in on hover, hinting the
        # avatar is clickable without cluttering the default look.
        hover_overlay = ft.Container(
            width=AVATAR_SIZE, height=AVATAR_SIZE, border_radius=AVATAR_SIZE / 2,
            bgcolor="#00000099",
            alignment=ft.Alignment(0, 0),
            opacity=0,
            animate_opacity=180,
            top=avatar_offset, left=avatar_offset,
            content=ft.Icon(ft.Icons.PHOTO_CAMERA_ROUNDED, size=22, color="white"),
        )

        camera_badge = ft.Container(
            width=BADGE_SIZE, height=BADGE_SIZE, border_radius=BADGE_SIZE / 2,
            bgcolor="#4F46E5",
            border=ft.Border.all(2.5, "white"),
            alignment=ft.Alignment(0, 0),
            shadow=ft.BoxShadow(blur_radius=8, color="#00000055", offset=ft.Offset(0, 2)),
            content=ft.Icon(ft.Icons.PHOTO_CAMERA_ROUNDED, size=12, color="white"),
            right=2, bottom=2,
        )

        avatar_stack = ft.Container(width=STACK_SIZE, height=STACK_SIZE)

        def refresh_avatar_stack():
            avatar_visual = build_profile_avatar_content()
            avatar_visual.top = avatar_offset
            avatar_visual.left = avatar_offset

            avatar_stack.content = ft.Stack(
                width=STACK_SIZE,
                height=STACK_SIZE,
                controls=[avatar_visual, hover_overlay, camera_badge],
            )

        refresh_avatar_stack()

        def on_avatar_hover(e):
            hover_overlay.opacity = 1 if e.data == "true" else 0
            hover_overlay.update()

        def on_avatar_click(e):
            # Flet's built-in FilePicker control is currently broken on some
            # Flet builds ("Unknown control: FilePicker"), so we use the
            # OS-native file dialog via tkinter instead — it works reliably
            # on desktop without depending on that control.
            if not _TKINTER_AVAILABLE:
                return

            root = tk.Tk()
            root.withdraw()
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            path = filedialog.askopenfilename(
                title="Choose a profile photo",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp *.webp")],
            )
            root.destroy()

            if path:
                profile_info["avatar"] = path
                refresh_avatar_stack()
                avatar_stack.update()
                rebuild_sidebar()

        avatar_button = ft.Container(
            content=avatar_stack,
            tooltip="Click to change profile photo",
            on_click=on_avatar_click,
        )

        def close(e):
            dialog.open = False
            page.update()

        def on_save(e):
            name = (name_field.value or "").strip()

            if not name or len(name) < 2:
                name_error.value = "Please enter a valid name (at least 2 characters)"
                name_error.visible = True
                page.update()
                return
            name_error.visible = False

            # Update the sidebar + welcome banner immediately.
            profile_info["name"] = name
            rebuild_sidebar()
            welcome_text.value = f"Welcome, {name}"
            welcome_text.update()

            # Keep the shared app state in sync, if available.
            if state:
                state.user_name = name

            dialog.open = False
            page.update()

        dialog = ft.AlertDialog(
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
                    spacing=0,
                    tight=True,
                    controls=[
                        ft.Container(
                            bgcolor="#4F46E5",
                            padding=ft.Padding(left=24, right=24, top=26, bottom=26),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Row(
                                        spacing=14,
                                        controls=[
                                            avatar_button,
                                            ft.Column(spacing=2, controls=[
                                                ft.Text("Profile Details", size=18, weight=ft.FontWeight.BOLD, color="white"),
                                                ft.Text(profile_info["role"], size=12, color="#E0E7FF"),
                                            ]),
                                        ],
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.CLOSE,
                                        icon_color="white",
                                        icon_size=20,
                                        on_click=close,
                                        style=ft.ButtonStyle(overlay_color=ft.Colors.WHITE24),
                                    ),
                                ],
                            ),
                        ),
                        ft.Container(
                            bgcolor="white",
                            padding=ft.Padding(left=28, right=28, top=24, bottom=26),
                            content=ft.Column(
                                spacing=10,
                                controls=[
                                    ft.Text("Full Name", color="black", weight=ft.FontWeight.W_500, size=13),
                                    name_field,
                                    name_error,
                                    ft.Container(height=4),
                                    ft.Text("Email Address", color="black", weight=ft.FontWeight.W_500, size=13),
                                    email_field,
                                    ft.Row(
                                        spacing=4,
                                        controls=[
                                            ft.Icon(ft.Icons.LOCK_OUTLINE_ROUNDED, size=12, color="#9CA3AF"),
                                            ft.Text("Email address cannot be changed", size=11, color="#9CA3AF"),
                                        ],
                                    ),
                                    ft.Container(height=10),
                                    ft.Row(
                                        spacing=12,
                                        controls=[
                                            ft.Container(
                                                expand=True,
                                                height=48,
                                                border_radius=12,
                                                bgcolor="#F3F4F6",
                                                border=create_border("#D1D5DB", width=1),
                                                on_click=close,
                                                content=ft.Row(
                                                    alignment=ft.MainAxisAlignment.CENTER,
                                                    spacing=6,
                                                    controls=[
                                                        ft.Text("Cancel", size=15, color="#6B7280", weight=ft.FontWeight.W_600),
                                                    ],
                                                ),
                                            ),
                                            ft.Container(
                                                expand=True,
                                                height=48,
                                                border_radius=12,
                                                bgcolor="#4F46E5",
                                                on_click=on_save,
                                                content=ft.Row(
                                                    alignment=ft.MainAxisAlignment.CENTER,
                                                    spacing=6,
                                                    controls=[
                                                        ft.Icon(ft.Icons.CHECK_ROUNDED, size=18, color="white"),
                                                        ft.Text("Save Changes", size=15, color="white", weight=ft.FontWeight.W_700),
                                                    ],
                                                ),
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        ),
                    ],
                ),
            ),
            actions=[],
        )
        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    # ── Store listener: refresh UI when admin changes candidates/votes ────
    def _on_store_change():
        """Called by election_store when admin adds/edits/deletes/resets."""
        # Re-sync vote_counts from the store
        vote_counts.clear()
        vote_counts.update(_get_vote_counts())
        # If the user hasn't voted yet and their selected candidate was deleted,
        # reset the selection to avoid an index-out-of-range crash.
        if selected_index["value"] is not None:
            if selected_index["value"] >= len(election_store.CANDIDATES):
                selected_index["value"] = None
        build_cards()
        try:
            refresh_overview()
        except Exception:
            pass
        try:
            page.update()
        except Exception:
            pass

    election_store.add_listener(_on_store_change)

    # ── Main scroll column (same pattern as admin_dashboard) ──────────────
    active_section = {"value": "overview"}

    main_scroll = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[])

    SECTION_OFFSETS = {"overview": 0, "vote": 580, "view": 800, "download": 1250}
    SCROLL_SPY_BREAKPOINTS = [("overview", 0.0), ("vote", 0.43), ("view", 0.70), ("download", 0.90)]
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

    overview_section.padding = ft.Padding(left=30, right=30, top=30, bottom=0)
    vote_section.padding     = ft.Padding(left=30, right=30, top=0,  bottom=0)
    view_section.padding     = ft.Padding(left=30, right=30, top=0,  bottom=0)
    dl_section.padding       = ft.Padding(left=30, right=30, top=0,  bottom=30)

    main_scroll.controls = [
        overview_section,
        vote_section,
        view_section,
        dl_section,
    ]

    # ── Sidebar ────────────────────────────────────────────────
    sidebar_col = ft.Column(expand=True, controls=[])
    sidebar_mounted = {"value": False}

    def make_menu_item(icon, text, key):
        is_sel = active_section["value"] == key

        async def on_click(e, k=key):
            if k == "logout":
                election_store.remove_listener(_on_store_change)
                if page_update_callback and state:
                    state.current_step = "auth"
                    state.user_email   = ""
                    state.user_name    = ""
                    page_update_callback()
                return
            active_section["value"] = k
            rebuild_sidebar()
            await scroll_to(k)

        def on_hover(e, k=key):
            if active_section["value"] != k:
                e.control.bgcolor = "#2E4FC4" if e.data else None
                e.control.update()

        return ft.Container(
            bgcolor="#2443C2" if is_sel else None,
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

    def on_profile_hover(e):
        e.control.bgcolor = "#2E4FC4" if e.data else None
        e.control.update()

    def rebuild_sidebar():
        sidebar_col.controls = [
            ft.Container(
                border_radius=12,
                padding=10,
                on_click=show_profile_dialog,
                on_hover=on_profile_hover,
                animate=ft.Animation(0, ft.AnimationCurve.EASE_IN_OUT),
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Row(controls=[
                            (
                                ft.Container(
                                    width=50, height=50, border_radius=25,
                                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                                    bgcolor=ft.Colors.TRANSPARENT,
                                    content=ft.Image(src=profile_info["avatar"], width=50, height=50, fit=ft.BoxFit.COVER),
                                )
                                if profile_info.get("avatar")
                                else ft.Icon(ft.Icons.ACCOUNT_CIRCLE_OUTLINED, size=50, color="white")
                            ),
                            ft.Column(spacing=0, controls=[
                                ft.Text(profile_info["name"], color="white", size=22, weight=ft.FontWeight.BOLD),
                                ft.Text(profile_info["role"], color="#D1D5DB", size=14),
                            ]),
                        ]),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color="#D1D5DB", size=20),
                    ],
                ),
            ),
            ft.Container(height=25),
            make_menu_item(ft.Icons.DASHBOARD_OUTLINED,      "Overview",         "overview"),
            make_menu_item(ft.Icons.CHECK_BOX_OUTLINED,      "Vote Candidate",   "vote"),
            make_menu_item(ft.Icons.REMOVE_RED_EYE_OUTLINED, "View Candidates",  "view"),
            make_menu_item(ft.Icons.DOWNLOAD_OUTLINED,       "Download Results", "download"),
            ft.Container(height=10),
            make_menu_item(ft.Icons.LOGOUT,                  "Logout",           "logout"),
        ]
        if sidebar_mounted["value"]:
            sidebar_col.update()

    rebuild_sidebar()
    sidebar_mounted["value"] = True

    sidebar = ft.Container(
        width=240,
        expand=False,
        bgcolor="#233F9D",
        padding=ft.Padding(left=14, right=14, top=30, bottom=30),
        content=sidebar_col,
    )

    return ft.Container(
        expand=True,
        content=ft.Row(
            expand=True,
            spacing=0,
            controls=[
                sidebar,
                ft.Container(
                    expand=True,
                    on_click=lambda e: (
                        selected_index.__setitem__("value", None),
                        build_cards(),
                        page.update(),
                    ) if not already_voted["value"] and selected_index["value"] is not None else None,
                    content=main_scroll,
                ),
            ],
        ),
    )