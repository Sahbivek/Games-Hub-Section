from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .countries import COUNTRY_CHOICES, normalize_phone
from .models import AVATAR_COLORS
from .security import (
    clear_failed_logins,
    get_client_ip,
    is_login_locked,
    record_failed_login,
    validate_standard_email,
)

Player = get_user_model()


class SignUpForm(forms.ModelForm):
    username = forms.CharField(
        max_length=30,
        min_length=3,
        widget=forms.TextInput(attrs={"placeholder": "Choose a player name", "autocomplete": "username"}),
    )
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(
            attrs={
                "placeholder": "firstname.lastname@gmail.com",
                "autocomplete": "email",
            }
        ),
    )
    phone_number = forms.CharField(
        required=False,
        max_length=25,
        widget=forms.TextInput(attrs={"placeholder": "+9779800000000 (optional if email given)", "autocomplete": "tel"}),
    )
    country = forms.ChoiceField(
        choices=COUNTRY_CHOICES,
        initial="US",
        widget=forms.Select(attrs={"class": "country-select"}),
    )
    password1 = forms.CharField(
        label="Password",
        min_length=8,
        widget=forms.PasswordInput(attrs={"placeholder": "Strong password (min 8 characters)", "autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Repeat password", "autocomplete": "new-password"}),
    )

    class Meta:
        model = Player
        fields = ["username", "email", "phone_number", "country"]

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if not username.replace("_", "").replace("-", "").isalnum():
            raise ValidationError("Username can only contain letters, numbers, hyphens, and underscores.")
        if Player.objects.filter(username__iexact=username).exists():
            raise ValidationError("That player name is already taken.")
        return username

    def clean_email(self):
        email = validate_standard_email(self.cleaned_data.get("email") or "")
        if email and Player.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email or None

    def clean_phone_number(self):
        raw = (self.cleaned_data.get("phone_number") or "").strip()
        if not raw:
            return None
        normalized = normalize_phone(raw)
        digits = normalized.lstrip("+")
        if not digits.isdigit() or len(digits) < 7 or len(digits) > 15:
            raise ValidationError("Enter a valid mobile number (7–15 digits, optional leading +).")
        if Player.objects.filter(phone_number=normalized).exists() or Player.objects.filter(phone_number=digits).exists():
            raise ValidationError("An account with this mobile number already exists.")
        return normalized

    def clean(self):
        cleaned = super().clean()
        email = cleaned.get("email")
        phone = cleaned.get("phone_number")
        pw1 = cleaned.get("password1")
        pw2 = cleaned.get("password2")

        if not email and not phone:
            raise ValidationError("Please provide either a standard Email address or a Mobile number (or both).")
        if pw1:
            tmp_user = Player(
                username=cleaned.get("username") or "",
                email=email or "",
            )
            try:
                validate_password(pw1, user=tmp_user)
            except ValidationError as exc:
                self.add_error("password1", exc)
        if pw1 and pw2 and pw1 != pw2:
            self.add_error("password2", "Passwords do not match.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        idx = sum(ord(c) for c in user.username) % len(AVATAR_COLORS)
        user.avatar_color = AVATAR_COLORS[idx]
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    identifier = forms.CharField(
        label="Email or Mobile Number",
        widget=forms.TextInput(
            attrs={
                "placeholder": "Enter email, mobile number, or username",
                "autocomplete": "username",
                "autofocus": True,
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Enter your password",
                "autocomplete": "current-password",
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get("identifier") or "").strip()
        password = cleaned.get("password")
        ip = get_client_ip(self.request)
        if identifier and password:
            locked, remaining = is_login_locked(ip, identifier)
            if locked:
                mins = max(1, (remaining + 59) // 60)
                raise ValidationError(
                    f"Too many failed login attempts. For your security, login is temporarily locked for ~{mins} minute(s)."
                )
            user = authenticate(self.request, username=identifier, password=password)
            if user is None:
                attempts, now_locked = record_failed_login(ip, identifier)
                if now_locked:
                    raise ValidationError(
                        "Account temporarily locked for 15 minutes due to 5 failed attempts."
                    )
                remaining_tries = max(0, 5 - attempts)
                raise ValidationError(
                    f"Invalid email/mobile number or password. ({remaining_tries} attempt(s) remaining before temporary lockout.)"
                )
            clear_failed_logins(ip, identifier)
            self.user_cache = user
        return cleaned

    def get_user(self):
        return self.user_cache


class ProfileEditForm(forms.ModelForm):
    email = forms.EmailField(required=False)
    phone_number = forms.CharField(required=False, max_length=25)
    country = forms.ChoiceField(choices=COUNTRY_CHOICES)
    bio = forms.CharField(
        required=False,
        max_length=160,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Short bio or favorite opening..."}),
    )

    class Meta:
        model = Player
        fields = ["email", "phone_number", "country", "bio", "avatar_color"]
        widgets = {
            "avatar_color": forms.HiddenInput(),
        }

    def clean_email(self):
        email = validate_standard_email(self.cleaned_data.get("email") or "")
        if email and Player.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Another account already uses this email.")
        return email or None

    def clean_phone_number(self):
        raw = (self.cleaned_data.get("phone_number") or "").strip()
        if not raw:
            return None
        normalized = normalize_phone(raw)
        digits = normalized.lstrip("+")
        if not digits.isdigit() or len(digits) < 7 or len(digits) > 15:
            raise ValidationError("Enter a valid mobile number (7–15 digits).")
        if (
            Player.objects.filter(phone_number__in=[normalized, digits])
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise ValidationError("Another account already uses this mobile number.")
        return normalized

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("email") and not cleaned.get("phone_number"):
            raise ValidationError("Keep at least an email address or a mobile number on your account.")
        return cleaned


class VerifyOTPForm(forms.Form):
    channel = forms.ChoiceField(choices=[("email", "Email"), ("phone", "Mobile")], widget=forms.HiddenInput())
    code = forms.CharField(
        label="6-Digit Verification Code",
        min_length=6,
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Enter 6-digit code",
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
                "maxlength": "6",
                "style": "letter-spacing:0.25em;font-weight:800;font-size:18px;text-align:center;",
            }
        ),
    )

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip()
        if not code.isdigit() or len(code) != 6:
            raise ValidationError("Enter the exact 6-digit numeric verification code.")
        return code
