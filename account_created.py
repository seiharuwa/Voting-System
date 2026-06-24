import flet as ft

PRIMARY = "#4F46E5"
GREEN = "#16A34A"
LIGHT_GREEN_BG = "#DCFCE7"
SUBTEXT_COLOR = "#6B7280"

def account_created(on_back_to_login):
    return ft.Container(
        expand=True,
        bgcolor="#F9FAFB",
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True,
            controls=[
                ft.Container(
                    width=500,
                    bgcolor="white",
                    border_radius=20,
                    padding=50,
                    shadow=ft.BoxShadow(
                        blur_radius=30,
                        color="#1A000000",
                        spread_radius=2,
                        offset=ft.Offset(0, 4),
                    ),
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=0,
                        controls=[
                            ft.Container(
                                width=90,
                                height=90,
                                border_radius=45,
                                bgcolor=LIGHT_GREEN_BG,
                                content=ft.Icon(
                                    ft.Icons.CHECK_CIRCLE_OUTLINE,
                                    size=52,
                                    color=GREEN,
                                ),
                            ),
                            ft.Container(height=24),
                            ft.Text(
                                "Account Created!",
                                size=28,
                                weight=ft.FontWeight.BOLD,
                                color="#111827",
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Container(height=14),
                            ft.Text(
                                "Your account has been successfully created and verified.\nYou can now log in to access your account.",
                                color=SUBTEXT_COLOR,
                                size=14,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Container(height=32),
                            ft.Container(
                                width=380,
                                height=54,
                                border_radius=10,
                                bgcolor=PRIMARY,
                                on_click=lambda e: on_back_to_login(),
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.CENTER,
                                    spacing=10,
                                    controls=[
                                        ft.Icon(ft.Icons.LOGIN, color="white", size=20),
                                        ft.Text(
                                            "Back to Login",
                                            color="white",
                                            size=16,
                                            weight=ft.FontWeight.W_600,
                                        ),
                                    ],
                                ),
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )