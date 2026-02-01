from django.contrib.auth import views as auth_views
from django.urls import path

from . import api_views, views

urlpatterns = [
    path("register/", views.register, name="register"),
    # Используем встроенные в Django Class-Based Views для входа/выхода
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="users/login.html"),
        name="login",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(template_name="users/logout.html"),
        name="logout",
    ),
    path("profile/", views.profile, name="profile"),
    path("api/link/", api_views.LinkTelegramView.as_view(), name="api-link"),
    path("oauth_callback/", views.oauth_callback, name="oauth_callback"),
    path("api/oauth_link/", api_views.OAuthLinkView.as_view(), name="api-oauth-link"),
]
