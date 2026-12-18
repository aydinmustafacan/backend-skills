"""Constrained string types for request schemas. Pydantic validates them whenever a schema is built, also
when another module's adapter builds one, so services can rely on them."""

from typing import Annotated

from pydantic import StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=40)]
