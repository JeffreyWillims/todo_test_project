from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import UserRegisterForm
from .utils import generate_telegram_link


def register(request):
    if request.method == "POST":
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            form.save()
            username = form.cleaned_data.get("username")
            messages.success(request, f"Аккаунт {username} создан! Теперь войдите.")
            return redirect("login")
    else:
        form = UserRegisterForm()
    return render(request, "users/register.html", {"form": form})


@login_required
def profile(request):
    # Генерируем ссылку для привязки
    telegram_link = generate_telegram_link(request.user.id)

    # Проверяем, привязан ли уже Telegram
    has_telegram = hasattr(request.user, "telegram_profile")

    return render(
        request,
        "users/profile.html",
        {"telegram_link": telegram_link, "has_telegram": has_telegram},
    )


def oauth_callback(request):
    """
    Промежуточная страница после успешной авторизации OAuth.
    Принимает 'code' и перенаправляет в Telegram.
    """
    code = request.GET.get("code")

    # Формируем Deep Link для бота
    # Бот получит команду: /start <CODE>
    bot_name = getattr(settings, "TELEGRAM_BOT_NAME", "read_workbot")
    telegram_url = f"tg://resolve?domain={bot_name}&start={code}"

    return render(request, "users/oauth_callback.html", {"telegram_url": telegram_url})
