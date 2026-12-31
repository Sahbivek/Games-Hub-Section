from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from .countries import normalize_phone

Player = get_user_model()


class EmailOrPhoneBackend(ModelBackend):
    """Authenticate a player using their Email, Mobile Number, or Username."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = (username or kwargs.get("identifier") or "").strip()
        if not identifier or not password:
            return None

        email_candidate = identifier.lower()
        phone_candidate = normalize_phone(identifier)

        query = Q(username__iexact=identifier) | Q(email__iexact=email_candidate)
        if phone_candidate and len("".join(ch for ch in phone_candidate if ch.isdigit())) >= 6:
            query |= Q(phone_number=phone_candidate)
            # Also match without leading '+' if user typed with/without it
            digits_only = phone_candidate.lstrip("+")
            if digits_only:
                query |= Q(phone_number=digits_only) | Q(phone_number=f"+{digits_only}")

        user = Player.objects.filter(query).first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
