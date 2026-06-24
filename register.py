import flet as ft


def register_card(on_successful_register):
    name_field = ft.TextField(
        hint_text="Enter your full name",
        expand=True,
        border_color="#E5E7EB",
        focused_border_color="#16A34A",
        border_radius=8,
        content_padding=ft.Padding(left=14, right=14, top=16, bottom=16),
        bgcolor="white",
        text_size=16,
        color="#111827",
        hint_style=ft.TextStyle(color="#9CA3AF"),
    )
    name_error = ft.Text("", color=ft.Colors.RED, size=13, visible=False)

    email_field = ft.TextField(
        hint_text="Enter your email",
        expand=True,
        prefix_icon=ft.Icons.EMAIL_OUTLINED,
        border_color="#E5E7EB",
        focused_border_color="#16A34A",
        border_radius=8,
        content_padding=ft.Padding(left=14, right=14, top=16, bottom=16),
        bgcolor="white",
        text_size=16,
        color="#111827",
        hint_style=ft.TextStyle(color="#9CA3AF"),
    )
    email_error = ft.Text("", color=ft.Colors.RED, size=13, visible=False)

    address_field = ft.TextField(
        hint_text="Enter your address",
        expand=True,
        prefix_icon=ft.Icons.LOCATION_ON_OUTLINED,
        border_color="#E5E7EB",
        focused_border_color="#16A34A",
        border_radius=8,
        content_padding=ft.Padding(left=14, right=14, top=16, bottom=16),
        bgcolor="white",
        text_size=16,
        color="#111827",
        hint_style=ft.TextStyle(color="#9CA3AF"),
    )
    address_error = ft.Text("", color=ft.Colors.RED, size=13, visible=False)

    password_field = ft.TextField(
        hint_text="Create a password",
        expand=True,
        prefix_icon=ft.Icons.LOCK_OUTLINE,
        password=True,
        can_reveal_password=True,
        border_color="#E5E7EB",
        focused_border_color="#16A34A",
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

    def on_register_click(e):
        name = name_field.value
        email = email_field.value
        address = address_field.value
        password = password_field.value
        has_error = False

        if not name or name.strip() == "":
            name_error.value = "Please enter your full name"
            name_error.visible = True
            has_error = True
        elif len(name.strip()) < 2:
            name_error.value = "Name must be at least 2 characters"
            name_error.visible = True
            has_error = True
        else:
            name_error.visible = False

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

        if not address or address.strip() == "":
            address_error.value = "Please enter your address"
            address_error.visible = True
            has_error = True
        elif len(address.strip()) < 5:
            address_error.value = "Please enter a complete address"
            address_error.visible = True
            has_error = True
        else:
            address_error.visible = False

        if not password or password.strip() == "":
            password_error.value = "Please create a password"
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
            on_successful_register(email, name.strip())

    # ── Register button with hover darkening ───────────────────
    REG_BG    = "#16A34A"
    REG_HOVER = "#15803D"

    reg_btn = ft.Container(
        width=560,
        height=56,
        border_radius=10,
        bgcolor=REG_BG,
        animate=ft.Animation(150, ft.AnimationCurve.EASE_IN_OUT),
        on_click=on_register_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
            controls=[
                ft.Icon(ft.Icons.PERSON_ADD_ALT_1, color="white", size=22),
                ft.Text("Create Account", color="white", size=16, weight=ft.FontWeight.W_600),
            ],
        ),
    )

    def on_reg_hover(e):
        reg_btn.bgcolor = REG_HOVER if e.data == "true" else REG_BG
        reg_btn.update()

    reg_btn.on_hover = on_reg_hover

    return ft.Container(
        width=560,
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
            controls=[
                ft.Row(
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.PERSON_ADD_ALT_1, color="#16A34A", size=30),
                        ft.Text("Register", size=32, weight=ft.FontWeight.BOLD, color="#111827"),
                    ],
                ),
                ft.Container(height=28),

                ft.Text("Name", color="#111827", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(height=8),
                name_field,
                name_error,
                ft.Container(height=20),

                ft.Text("Email", color="#111827", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(height=8),
                email_field,
                email_error,
                ft.Container(height=20),

                ft.Text("Address", color="#111827", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(height=8),
                address_field,
                address_error,
                ft.Container(height=20),

                ft.Text("Password", color="#111827", size=15, weight=ft.FontWeight.BOLD),
                ft.Container(height=8),
                password_field,
                password_error,
                ft.Container(height=24),

                reg_btn,
            ],
        ),
    )