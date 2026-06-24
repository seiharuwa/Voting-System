import flet as ft

PRIMARY = "#7C3AED"
LABEL_COLOR = "#1F1F1F"
SUBTEXT_COLOR = "#6B7280"
BORDER_COLOR = "#E5E7EB"
ERROR_COLOR = "#DC2626"


def _hover_btn(text, on_click, bg, hover_bg, width=None, icon=None):
    row_controls = []
    if icon:
        row_controls.append(ft.Icon(icon, color="white", size=20))
    row_controls.append(
        ft.Text(text, color="white", size=16, weight=ft.FontWeight.W_600)
    )

    btn = ft.Container(
        width=width,
        height=56,
        border_radius=12,
        bgcolor=bg,
        animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
            controls=row_controls,
        ),
    )

    def on_hover(e):
        btn.bgcolor = hover_bg if e.data == "true" else bg
        btn.update()

    btn.on_hover = on_hover
    return btn


def forgot_password(on_reset_password, on_back_to_login):
    email_field = ft.TextField(
        hint_text="Enter your email",
        width=600,
        border_color=BORDER_COLOR,
        focused_border_color=PRIMARY,
        border_radius=12,
        content_padding=20,
        text_size=16,
        color="#111827",
        cursor_color="#111827",
        text_style=ft.TextStyle(color="#111827", size=16),
        hint_style=ft.TextStyle(color="#9CA3AF", size=16),
    )
    email_error = ft.Text("", color=ERROR_COLOR, size=14, visible=False)

    def validate_email(email):
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None

    def on_continue_click(e):
        email = (email_field.value or "").strip()

        if not email:
            email_error.value = "Please enter your email address"
            email_error.visible = True
            e.page.update()
            return
        elif not validate_email(email):
            email_error.value = "Please enter a valid email address"
            email_error.visible = True
            e.page.update()
            return
        else:
            email_error.visible = False

        from app.auth.auth_service import email_is_registered
        if not email_is_registered(email):
            email_error.value = "No account found with this email address. Please register first."
            email_error.visible = True
            e.page.update()
            return

        e.page.update()
        on_reset_password(email)

    return ft.Container(
        width=750,
        bgcolor="white",
        border_radius=28,
        padding=70,
        shadow=ft.BoxShadow(
            blur_radius=40,
            color="#1A000000",
            spread_radius=2,
            offset=ft.Offset(0, 4),
        ),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
            tight=True,
            controls=[
                ft.Icon(ft.Icons.LOCK_RESET, size=72, color=PRIMARY),

                ft.Text(
                    "Forgot Password",
                    size=38,
                    weight=ft.FontWeight.BOLD,
                    color=LABEL_COLOR,
                    text_align=ft.TextAlign.CENTER,
                ),

                ft.Text(
                    "Enter the email address linked to your account.",
                    color=SUBTEXT_COLOR,
                    text_align=ft.TextAlign.CENTER,
                    size=16,
                ),

                ft.Text(
                    "Email Address",
                    color=LABEL_COLOR,
                    weight=ft.FontWeight.W_600,
                    size=15,
                ),

                email_field,
                email_error,

                _hover_btn(
                    text="Continue to Reset Password",
                    on_click=on_continue_click,
                    bg="#7C3AED",
                    hover_bg="#6D28D9",
                    width=600,
                ),

                ft.TextButton(
                    "Back to Login",
                    on_click=lambda e: on_back_to_login(),
                    style=ft.ButtonStyle(
                        color=SUBTEXT_COLOR,
                        text_style=ft.TextStyle(size=15),
                    ),
                ),
            ],
        ),
    )
