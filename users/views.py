from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle, UserRateThrottle
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.exceptions import TokenError

from config.audit import log_event

from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
)

User = get_user_model()


SENSITIVE_THROTTLE_CLASSES = (AnonRateThrottle, UserRateThrottle, ScopedRateThrottle)


class RegisterView(APIView):
    permission_classes = [AllowAny]      # anyone can register
    throttle_classes = SENSITIVE_THROTTLE_CLASSES
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)     # 400 if invalid
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = SENSITIVE_THROTTLE_CLASSES
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request,
            username=serializer.validated_data["email"].lower(),
            password=serializer.validated_data["password"],
        )
        if user is None:
            # Same message for wrong email and wrong password, so attackers learn nothing
            raise AuthenticationFailed("Invalid email or password.")

        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
        })


class ScopedTokenRefreshView(TokenRefreshView):
    throttle_classes = SENSITIVE_THROTTLE_CLASSES
    throttle_scope = "refresh"


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = SENSITIVE_THROTTLE_CLASSES
    throttle_scope = "logout"

    def post(self, request):
        serializer = LogoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.validated_data["refresh"].blacklist()
        return Response(status=status.HTTP_205_RESET_CONTENT)


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = SENSITIVE_THROTTLE_CLASSES
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email__iexact=email, is_active=True).first()

        if user:
            uid = urlsafe_base64_encode(str(user.pk).encode())
            token = default_token_generator.make_token(user)
            confirm_url = request.build_absolute_uri(
                reverse("auth-password-reset-confirm")
            )
            send_mail(
                "Reset your Todo API password",
                (
                    "To reset your password, POST to this endpoint:\n"
                    f"{confirm_url}\n\n"
                    "Include uid and token in a JSON body with your new password:\n"
                    f"uid: {uid}\n"
                    f"token: {token}"
                ),
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
            )

        return Response(
            {"detail": "If the account exists, password reset instructions will be sent."},
            status=status.HTTP_202_ACCEPTED,
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = SENSITIVE_THROTTLE_CLASSES
    throttle_scope = "password_reset_confirm"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            decoded_uid = force_str(urlsafe_base64_decode(serializer.validated_data["uid"]))
            user_pk = User._meta.pk.to_python(decoded_uid)
        except (
            DjangoValidationError,
            TypeError,
            ValueError,
            OverflowError,
            UnicodeDecodeError,
        ):
            raise ValidationError({"token": "Invalid or expired password reset token."})

        with transaction.atomic():
            user = User.objects.select_for_update().filter(pk=user_pk, is_active=True).first()
            token = serializer.validated_data["token"]
            if user is None or not default_token_generator.check_token(user, token):
                raise ValidationError({"token": "Invalid or expired password reset token."})

            new_password = serializer.validated_data["new_password"]
            try:
                password_validation.validate_password(new_password, user=user)
            except DjangoValidationError as error:
                raise ValidationError({"new_password": error.messages})

            user.set_password(new_password)
            user.save(update_fields=["password"])
            outstanding_tokens = OutstandingToken.objects.filter(user=user)
            for outstanding_token in outstanding_tokens:
                BlacklistedToken.objects.get_or_create(token=outstanding_token)

        return Response({"detail": "Password has been reset."}, status=status.HTTP_200_OK)

class LogoutView(APIView):
    """Revokes the refresh token, so it can no longer produce new access tokens."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_token = request.data.get("refresh") if isinstance(request.data, dict) else None
        if not raw_token:
            raise ValidationError({"refresh": "This field is required."})
        try:
            token = RefreshToken(raw_token)
        except TokenError:
            raise ValidationError({"refresh": "Invalid or expired token."})
        if str(token["user_id"]) != str(request.user.pk):
            raise ValidationError({"refresh": "Invalid or expired token."})   # not this user's token

        token.blacklist()
        log_event("auth.logout", request=request, channel="api")
        return Response(status=status.HTTP_204_NO_CONTENT)