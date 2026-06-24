import flet as ft


def login_card(on_forgot_password, on_successful_login):
    email_field = ft.TextField(
        hint_text="Enter your email",
        expand=True,
        prefix_icon=ft.Icons.EMAIL_OUTLINED,
        border_color="#E5E7EB",
        focused_border_color="#4F46E5",
        border_radius=8,
        content_padding=ft.Padding(left=14, right=14, top=16, bottom=16),
        bgcolor="white",
        text_size=16,
        color="#111827",
        hint_style=ft.TextStyle(color="#9CA3AF"),
    )
    email_error = ft.Text("", color=ft.Colors.RED, size=13, visible=False)

    password_field = ft.TextField(
        hint_text="Enter your password",
        expand=True,
        prefix_icon=ft.Icons.LOCK_OUTLINE,
        password=True,
        can_reveal_password=True,
        border_color="#E5E7EB",
        focused_border_color="#4F46E5",
        border_radius=8,
        content_padding=ft.Padding(left=14, right=14, top=16, bottom=16),
        bgcolor="white",
        text_size=16,
        color="#111827",
        hint_style=ft.TextStyle(color="#9CA3AF"),
    )
    password_error = ft.Text("", color=ft.Colors.RED, size=13, visible=False)

    def validate_email(email):
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None

    def on_login_click(e):
        email = email_field.value
        password = password_field.value
        has_error = False

        if not email or email.strip() == "":
            email_error.value = "Please enter your email address"
            email_error.visible = True
            has_error = True
        elif not validate_email(email):
            email_error.value = "Please enter a valid email address"
            email_error.visible = True
            has_error = True
        else:
            email_error.visible = False

        if not password or password.strip() == "":
            password_error.value = "Please enter your password"
            password_error.visible = True
            has_error = True
        elif len(password) < 6:
            password_error.value = "Password must be at least 6 characters"
            password_error.visible = True
            has_error = True
        else:
            password_error.visible = False

        page = e.page
        page.update()

        if not has_error:
            from app.auth.auth_service import login_user
            user = login_user(email, password)
            if user:
                name = user[1]
                role = user[3]
                on_successful_login(email, name, role)
            else:
                password_error.value = "Invalid email or password. Please register first if you don't have an account."
                password_error.visible = True
                page.update()

    # ── Login button with hover darkening ─────────────────────
    LOGIN_BG    = "#3730A3"
    LOGIN_HOVER = "#312E81"

    login_btn = ft.Container(
        width=560,
        height=56,
        border_radius=10,
        bgcolor=LOGIN_BG,
        animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
        on_click=on_login_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
            controls=[
                ft.Icon(ft.Icons.LOGIN_ROUNDED, color="white", size=22),
                ft.Text("Login to Account", color="white", size=16, weight=ft.FontWeight.W_600),
            ],
        ),
    )

    def on_login_hover(e):
        login_btn.bgcolor = LOGIN_HOVER if e.data == "true" else LOGIN_BG
        login_btn.update()

    login_btn.on_hover = on_login_hover

    return ft.Container(
        width=560,
        expand_loose=True,
        bgcolor="white",
        border_radius=16,
        padding=ft.Padding(left=36, right=36, top=36, bottom=36),
        shadow=ft.BoxShadow(
            blur_radius=16,
            spread_radius=0,
            color="#20000000",
            offset=ft.Offset(0, 2),
        ),
        content=ft.Column(
            spacing=0,
            expand=True,
            controls=[
                ft.Row(
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.LOGIN_ROUNDED, color="#4F46E5", size=30),
                        ft.Text("Login", size=32, weight=ft.FontWeight.BOLD, color="#111827"),
                    ],
                ),
                ft.Container(height=28),

                ft.Text("Email Address", color="#111827", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(height=8),
                email_field,
                email_error,
                ft.Container(height=20),

                ft.Text("Password", color="#111827", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(height=8),
                password_field,
                password_error,
                ft.Container(height=16),

                ft.TextButton(
                    "Forgot Password?",
                    on_click=lambda e: on_forgot_password(),
                    style=ft.ButtonStyle(
                        color="#4F46E5",
                        padding=ft.Padding(left=0, right=0, top=4, bottom=4),
                        overlay_color=ft.Colors.TRANSPARENT,
                    ),
                ),

                ft.Container(expand=True),
                login_btn,
            ],
        ),
    )