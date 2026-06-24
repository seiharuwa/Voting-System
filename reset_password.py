import flet as ft
from app.auth.auth_service import update_password

PRIMARY = "#7C3AED"
LABEL_COLOR = "#1F1F1F"
SUBTEXT_COLOR = "#6B7280"
BORDER_COLOR = "#E5E7EB"
ERROR_COLOR = "#DC2626"


def reset_password(on_password_reset, on_back, email=None):
    current_email = email or ""

    new_password_field = ft.TextField(
        hint_text="Enter new password",
        password=True,
        can_reveal_password=True,
        width=600,
        border_color=BORDER_COLOR,
        focused_border_color=PRIMARY,
        border_radius=12,
        content_padding=20,
        text_size=16,
        color=LABEL_COLOR,
        hint_style=ft.TextStyle(color="#9CA3AF", size=16),
        prefix_icon=ft.Icons.LOCK_OUTLINE,
    )
    new_password_error = ft.Text("", color=ERROR_COLOR, size=14, visible=False)

    confirm_password_field = ft.TextField(
        hint_text="Confirm new password",
        password=True,
        can_reveal_password=True,
        width=600,
        border_color=BORDER_COLOR,
        focused_border_color=PRIMARY,
        border_radius=12,
        content_padding=20,
        text_size=16,
        color=LABEL_COLOR,
        hint_style=ft.TextStyle(color="#9CA3AF", size=16),
        prefix_icon=ft.Icons.LOCK_OUTLINE,
    )
    confirm_password_error = ft.Text("", color=ERROR_COLOR, size=14, visible=False)

    def on_submit_click(e):
        new_pass = new_password_field.value
        confirm_pass = confirm_password_field.value
        has_error = False

        if not new_pass or new_pass.strip() == "":
            new_password_error.value = "Please enter a new password"
            new_password_error.visible = True
            has_error = True
        elif len(new_pass) < 6:
            new_password_error.value = "Password must be at least 6 characters"
            new_password_error.visible = True
            has_error = True
        else:
            new_password_error.visible = False

        if not confirm_pass or confirm_pass.strip() == "":
            confirm_password_error.value = "Please confirm your password"
            confirm_password_error.visible = True
            has_error = True
        elif new_pass != confirm_pass:
            confirm_password_error.value = "Passwords do not match"
            confirm_password_error.visible = True
            has_error = True
        else:
            confirm_password_error.visible = False

        e.page.update()

        if not has_error:
            update_password(current_email, new_pass)
            on_password_reset()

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
            horizontal_alignment=ft.CrossAxisAlignment.START,
            spacing=12,
            tight=True,
            controls=[
                ft.Row(
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.LOCK_OUTLINE, size=34, color=PRIMARY),
                        ft.Text(
                            "Reset Password",
                            size=38,
                            weight=ft.FontWeight.BOLD,
                            color=LABEL_COLOR,
                        ),
                    ],
                ),

                ft.Container(height=4),

                ft.Text(
                    "Create a new password for your account. Make sure it's strong and secure.",
                    color=SUBTEXT_COLOR,
                    size=15,
                ),

                ft.Container(height=4),

                ft.Text("New Password", color=LABEL_COLOR, weight=ft.FontWeight.W_600, size=15),
                new_password_field,
                new_password_error,

                ft.Container(height=4),

                ft.Text("Confirm New Password", color=LABEL_COLOR, weight=ft.FontWeight.W_600, size=15),
                confirm_password_field,
                confirm_password_error,

                ft.Container(height=8),

                ft.Container(
                    width=600,
                    height=56,
                    border_radius=12,
                    bgcolor=PRIMARY,
                    on_click=on_submit_click,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=10,
                        controls=[
                            ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color="white", size=20),
                            ft.Text(
                                "Submit & Reset Password",
                                color="white",
                                size=16,
                                weight=ft.FontWeight.W_600,
                            ),
                        ],
                    ),
                ),

                ft.Container(height=4),

                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.TextButton(
                            "Back to Login",
                            on_click=lambda e: on_back(),
                            style=ft.ButtonStyle(
                                color=SUBTEXT_COLOR,
                                text_style=ft.TextStyle(size=15),
                            ),
                        ),
                    ],
                ),
            ],
        ),
    )
