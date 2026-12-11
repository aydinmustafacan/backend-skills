"""Request/response DTOs. These check shape only; rules live in the domain."""

from rest_framework import serializers


class CredentialsRequest(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class UserResponse(serializers.Serializer):
    id = serializers.UUIDField()
    username = serializers.CharField()
    created_at = serializers.DateTimeField()


class AccessTokenResponse(serializers.Serializer):
    access_token = serializers.CharField()
    token_type = serializers.CharField()
    expires_in = serializers.IntegerField()
