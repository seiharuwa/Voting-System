import flet as ft
from app.auth.auth_ui import auth_page, AuthState
import os
import sys
from dotenv import load_dotenv

load_dotenv()

def main(page: ft.Page):
    page.title = "Authentication Portal"
    page.bgcolor = "#F3F4F6"
    page.window_width = 1400
    page.window_height = 900
    page.padding = 0
    
    if not os.getenv("EMAIL_USER") or os.getenv("EMAIL_USER") == "your_email@gmail.com":
        print("\n[WARNING] Email not configured!", flush=True)
        print("To send real emails, create a .env file with:", flush=True)
        print("EMAIL_USER=your_email@gmail.com", flush=True)
        print("EMAIL_PASSWORD=your_app_password", flush=True)
        print("For testing, the system will still work but won't send emails.\n", flush=True)
    
    state = AuthState()
    
    def update_page():
        page.clean()
        page.add(
            ft.Container(
                expand=True,
                content=auth_page(
                    page,
                    state,
                    update_page,
                ),
            )
        )
    
    update_page()

if __name__ == "__main__":
    ft.run(main)