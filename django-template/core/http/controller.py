"""Base class for every controller."""

from typing import Any

from rest_framework.serializers import Serializer
from rest_framework.viewsets import ViewSet


class Controller(ViewSet):
    """A thin HTTP adapter: parse the request, call a service, shape the response.

    Dependencies arrive through the constructor. Django builds a new controller
    per request by calling ``cls(**initkwargs)`` with the kwargs given to
    ``as_view()``, so the services wired in urls.py reach ``__init__``.

    Django's ``as_view()`` rejects any kwarg that isn't already a class attribute,
    which is why each controller also declares its dependency as a class-level
    placeholder.
    """

    @staticmethod
    def validated(serializer_class: type[Serializer], data: Any) -> dict[str, Any]:
        serializer = serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data
