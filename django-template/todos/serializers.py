"""Request/response DTOs. These check shape only; rules live in the domain."""

from rest_framework import serializers


class TodoListRequest(serializers.Serializer):
    title = serializers.CharField()


class TodoListResponse(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class CreateTodoItemRequest(serializers.Serializer):
    title = serializers.CharField()


class UpdateTodoItemRequest(serializers.Serializer):
    title = serializers.CharField(required=False)
    completed = serializers.BooleanField(required=False)


class TodoItemResponse(serializers.Serializer):
    id = serializers.UUIDField()
    list_id = serializers.UUIDField()
    title = serializers.CharField()
    completed = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
