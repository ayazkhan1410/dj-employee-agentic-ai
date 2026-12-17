from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenBlacklistSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView

from accounts.serializers import (
    EmailTokenObtainPairSerializer,
    LoginResponseSerializer,
    RefreshedTokensSerializer,
    SignupResponseSerializer,
    SignupSerializer,
    UserSerializer,
)
from ai_employee.schema import DetailErrorSerializer

EXAMPLE_CREDENTIALS = {"email": "sam@example.com", "password": "Brightcart-Demo-732!"}


@extend_schema_view(post=extend_schema(
    tags=["Authentication"],
    summary="Create an account",
    description="Register with a name, email, and password. Then sign in to get JWTs.",
    auth=[],
    request=SignupSerializer,
    examples=[OpenApiExample(
        "Example signup", value={"name": "Sam Example", **EXAMPLE_CREDENTIALS}, request_only=True,
    )],
    responses={
        201: SignupResponseSerializer,
        400: OpenApiResponse(OpenApiTypes.OBJECT, "Validation errors keyed by field."),
    },
))
class SignupView(generics.CreateAPIView):
    serializer_class = SignupSerializer
    permission_classes = (permissions.AllowAny,)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "message": "Account created successfully.",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema_view(post=extend_schema(
    tags=["Authentication"],
    summary="Sign in and get JWTs",
    description="Sign in by email. Copy the `access` token into Swagger's **Authorize** dialog.",
    auth=[],
    request=EmailTokenObtainPairSerializer,
    examples=[OpenApiExample("Example login", value=EXAMPLE_CREDENTIALS, request_only=True)],
    responses={
        200: LoginResponseSerializer,
        429: OpenApiResponse(
            DetailErrorSerializer, "Too many failed attempts. Retry after 15 minutes."
        ),
        400: OpenApiResponse(OpenApiTypes.OBJECT, "Invalid credentials or missing fields."),
    },
))
class LoginView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer
    permission_classes = (permissions.AllowAny,)


@extend_schema_view(post=extend_schema(
    tags=["Authentication"],
    summary="Refresh the access token",
    description=(
        "Send the `refresh` token to obtain a new `access` token and a new `refresh` token. "
        "The refresh token you sent is blacklisted, so always store the new one."
    ),
    auth=[],
    request=TokenRefreshSerializer,
    responses={
        200: RefreshedTokensSerializer,
        400: OpenApiResponse(OpenApiTypes.OBJECT, "Missing or malformed request body."),
        401: OpenApiResponse(DetailErrorSerializer, "Invalid or expired refresh token."),
    },
))
class RefreshView(TokenRefreshView):
    pass


@extend_schema_view(post=extend_schema(
    tags=["Authentication"],
    summary="Sign out",
    description="Blacklists the `refresh` token so it can never be used again.",
    auth=[],
    request=TokenBlacklistSerializer,
    responses={
        200: OpenApiResponse(OpenApiTypes.OBJECT, "Signed out. Empty object."),
        401: OpenApiResponse(DetailErrorSerializer, "Invalid, expired or already blacklisted token."),
    },
))
class LogoutView(TokenBlacklistView):
    pass


class MeView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    @extend_schema(
        tags=["Authentication"],
        summary="Get the signed-in account",
        responses={200: UserSerializer, 401: DetailErrorSerializer},
    )
    def get(self, request):
        return Response(UserSerializer(request.user).data)
