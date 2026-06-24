import flet as ft
from app.auth.login import login_card
from app.auth.register import register_card
from app.auth.account_created import account_created
from app.auth.forgot_password import forgot_password
from app.auth.reset_password import reset_password
from app.auth.password_reset_success import password_reset_success
from app.dashboard.user_dashboard import user_dashboard
from app.dashboard.admin_dashboard import admin_dashboard

class AuthState:
    def __init__(self):
        self.current_step = "auth"
        self.user_email = ""
        self.user_name = ""
        self.user_role = "voter"

class AuthPage:
    def __init__(self, page, state: AuthState, page_update_callback):
        self.page = page
        self.state = state
        self.page_update_callback = page_update_callback
    
    def show_account_created(self):
        self.state.current_step = "account_created"
        self.page_update_callback()
    
    def show_reset_password(self):
        self.state.current_step = "reset_password"
        self.page_update_callback()
    
    def show_reset_success(self):
        self.state.current_step = "reset_success"
        self.page_update_callback()
    
    def show_home(self):
        self.state.current_step = "home"
        self.page_update_callback()
    
    def show_forgot_password(self):
        self.state.current_step = "forgot_password"
        self.page_update_callback()
    
    def show_login(self):
        self.state.current_step = "auth"
        self.page_update_callback()
    
    def handle_successful_login(self, email, name, role="voter"):
        self.state.user_email = email
        self.state.user_name = name
        self.state.user_role = role
        print(f"User {email} logged in successfully with role: {role}")
        
        if role == "admin":
            self.state.current_step = "admin_dashboard"
        else:
            self.state.current_step = "home"
        self.page_update_callback()
    
    def handle_register_success(self, email, name):
        self.state.user_email = email
        self.state.user_name = name
        self.show_account_created()
    
    def handle_password_reset(self, email):
        self.state.user_email = email
        self.show_reset_password()
    
    def build(self):
        print(f"Current step: {self.state.current_step}")
        
        if self.state.current_step == "auth":
            return ft.Container(
                expand=True,
                bgcolor="#F9FAFB",
                padding=40,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=20,
                    controls=[
                        ft.Text(
                            "User Authentication Portal",
                            size=40,
                            weight=ft.FontWeight.BOLD,
                            color="#111827",
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Text(
                            "Secure login, registration, and password recovery",
                            color="#000000",
                            size=16,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Container(height=20),
                        ft.Text(
                            "Login or Create Account",
                            size=22,
                            weight=ft.FontWeight.BOLD,
                            color="#111827",
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Container(
                            width=100,
                            height=4,
                            bgcolor="#4F46E5",
                            border_radius=10,
                        ),
                        ft.Container(height=30),
                        ft.Row(
                            alignment=ft.MainAxisAlignment.CENTER,
                            vertical_alignment=ft.CrossAxisAlignment.START,
                            spacing=30,
                            controls=[
                                login_card(
                                    self.show_forgot_password, 
                                    self.handle_successful_login
                                ),
                                register_card(
                                    self.handle_register_success
                                ),
                            ],
                        ),
                    ],
                ),
            )
        
        elif self.state.current_step == "account_created":
            return ft.Container(
                expand=True,
                bgcolor="#F9FAFB",
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,
                    controls=[account_created(self.show_login)],
                ),
            )
        
        elif self.state.current_step == "forgot_password":
            return ft.Container(
                expand=True,
                bgcolor="#F9FAFB",
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,
                    controls=[
                        ft.Column(
                            alignment=ft.MainAxisAlignment.CENTER,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            expand=True,
                            controls=[
                                forgot_password(
                                    self.handle_password_reset,
                                    self.show_login
                                ),
                            ],
                        ),
                    ],
                ),
            )
        
        elif self.state.current_step == "reset_password":
            return ft.Container(
                expand=True,
                bgcolor="#F9FAFB",
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,
                    controls=[
                        ft.Column(
                            alignment=ft.MainAxisAlignment.CENTER,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            expand=True,
                            controls=[
                                reset_password(
                                    self.show_reset_success,
                                    self.show_login,
                                    self.state.user_email
                                ),
                            ],
                        ),
                    ],
                ),
            )
        
        elif self.state.current_step == "reset_success":
            return ft.Container(
                expand=True,
                bgcolor="#F9FAFB",
                content=ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    expand=True,
                    controls=[password_reset_success(self.show_login)],
                ),
            )
        
        elif self.state.current_step == "home":
            return user_dashboard(
                self.page,
                self.state,
                self.page_update_callback
            )
        
        elif self.state.current_step == "admin_dashboard":
            return admin_dashboard(
                self.page,
                self.state,
                self.page_update_callback
            )
        
        return ft.Text("Error: No step found")

def auth_page(page, state: AuthState, page_update_callback):
    auth = AuthPage(page, state, page_update_callback)
    return auth.build()