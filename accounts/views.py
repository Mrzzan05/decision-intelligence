from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.forms import (
    CustomUserCreationForm,
    EmailAuthenticationForm,
    UserPreferenceForm,
    UserProfileForm,
)
from accounts.models import UserPreference


class UserLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Welcome back, {self.request.user.display_name}!")
        return response


class UserLogoutView(LogoutView):
    next_page = "home"

    def post(self, request, *args, **kwargs):
        messages.info(request, "You have been signed out.")
        return super().post(request, *args, **kwargs)


def signup_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserPreference.objects.get_or_create(user=user)
            login(request, user)
            messages.success(request, "Account created! Welcome to Decision Intelligence.")
            return redirect("home")
    else:
        form = CustomUserCreationForm()

    return render(request, "accounts/signup.html", {"form": form})


@login_required
def profile_view(request: HttpRequest) -> HttpResponse:
    preference, _ = UserPreference.objects.get_or_create(user=request.user)

    if request.method == "POST":
        user_form = UserProfileForm(request.POST, instance=request.user)
        pref_form = UserPreferenceForm(request.POST, instance=preference)
        if user_form.is_valid() and pref_form.is_valid():
            user_form.save()
            pref_obj = pref_form.save(commit=False)
            pref_obj.dark_mode = pref_obj.theme_mode == UserPreference.THEME_DARK
            pref_obj.save()
            messages.success(request, "Your profile and preferences have been saved.")
            return redirect("accounts:profile")
    else:
        user_form = UserProfileForm(instance=request.user)
        pref_form = UserPreferenceForm(instance=preference)

    context = {
        "user_form": user_form,
        "pref_form": pref_form,
    }
    return render(request, "accounts/profile.html", context)


@require_POST
def update_theme_preference_view(request: HttpRequest) -> JsonResponse:
    """
    Persist the user's selected theme_mode ('system', 'light', 'dark')
    into UserPreference when authenticated so DB and UI stay in sync.
    """
    mode = request.POST.get("theme_mode", "").strip().lower()
    valid_modes = {
        UserPreference.THEME_SYSTEM,
        UserPreference.THEME_LIGHT,
        UserPreference.THEME_DARK,
    }
    if mode not in valid_modes:
        return JsonResponse({"error": "Invalid theme_mode"}, status=400)

    if request.user.is_authenticated:
        pref, _ = UserPreference.objects.get_or_create(user=request.user)
        pref.theme_mode = mode
        pref.dark_mode = mode == UserPreference.THEME_DARK
        pref.save(update_fields=["theme_mode", "dark_mode", "updated_at"])

    return JsonResponse({"status": "ok", "theme_mode": mode})


