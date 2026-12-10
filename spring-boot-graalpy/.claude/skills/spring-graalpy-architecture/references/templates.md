# Templates

These templates use a hypothetical module `notes`. Replace `notes`/`Note` with the real name.

## New module checklist

1. `settings.gradle.kts`: add `"notes"` to `include(...)`.
2. `notes/build.gradle.kts`:
   ```kotlin
   // A self-contained feature module: knows only core (through security, which every feature module uses).
   dependencies {
       api(project(":security"))
   }
   ```
3. `notes/src/main/resources/META-INF/graalpy-module`: a file containing the single line `notes`.
4. The Python package goes in `notes/src/main/resources/python/notes/`:
   `__init__.py`, `models.py`, `repository.py`, `service.py`, `controller.py`, `module.py`
   (plus `ports.py` if it needs something from outside). The templates below use this flat layout. For a
   module with several subdomains, use the `shopping` layout instead (`<subdomain>/{models,repositories,
   services,controllers}/` plus a `wiring.py`, with `module.py` combining `SUBDOMAINS`). See the subdomain
   templates at the end of this file.
5. `application/build.gradle.kts`: add `runtimeOnly(project(":notes"))`. Java never references module code, so the
   dependency is runtime-only.
6. Add tests to `application/src/test/java/dev/graalpy/application/`, then run `./gradlew build`.

## models.py

```python
from dataclasses import dataclass, field


@dataclass
class Note:
    owner_id: int
    text: str
    tags: list[str] = field(default_factory=list)
    version: int = 0          # only if concurrent updates are possible
    id: int | None = None     # always last; None until saved
```

## repository.py

```python
from core import Repository
from notes.models import Note


class NoteRepository(Repository[Note]):
    collection = "notes"

    def find_by_owner(self, owner_id: int) -> list[Note]:
        return self.find_all(owner_id=owner_id)
```

## service.py

```python
from core import NotFoundError, ValidationError, retry_on_conflict
from notes.models import Note
from notes.repository import NoteRepository


class NoteService:
    def __init__(self, notes: NoteRepository):          # constructor injection by type hint
        self._notes = notes

    def create(self, owner_id: int, text: str) -> Note:
        if not text.strip():
            raise ValidationError("text must not be empty")
        return self._notes.save(Note(owner_id, text.strip()))

    def get(self, note_id: int) -> Note:
        note = self._notes.find(note_id)
        if note is None:
            raise NotFoundError.of("note", note_id)
        return note

    @retry_on_conflict()                                # versioned read-modify-write
    def append(self, note_id: int, text: str) -> Note:
        note = self.get(note_id)                         # re-read on every attempt
        note.text += "\n" + text
        return self._notes.save(note)
```

## controller.py

```python
from core import Controller, Request, created, get, post
from notes.service import NoteService


class NoteController(Controller):
    prefix = "/notes"

    def __init__(self, notes: NoteService):
        self._notes = notes

    @post()
    def create(self, request: Request):
        body = request.json("text")
        return created(self._notes.create(request.int_field("owner_id"), body["text"]))

    @get("/{id}")
    def find(self, request: Request):                    # never name it get/post/put/delete
        return self._notes.get(request.int_param("id"))
```

## module.py

```python
from notes.controller import NoteController
from notes.repository import NoteRepository
from notes.service import NoteService

DEPENDS = ("core", "security")


def configure(container):
    container.bind(NoteRepository).bind(NoteService).bind(NoteController)


CONTROLLERS = (NoteController,)

WARMUP = (                                               # runs on an EMPTY in-memory store
    ("POST", "/notes", {"owner_id": 1, "text": "warm up"}),
    ("GET", "/notes/1", None),
)

INDEXES = (
    ("notes", {"owner_id": 1}, {}),
)
```

## Port with a default (in the module that needs something)

```python
# notes/ports.py
from abc import ABC, abstractmethod


class Reminders(ABC):
    @abstractmethod
    def remind(self, owner_id: int, text: str) -> None: ...


class NoReminders(Reminders):
    def remind(self, owner_id: int, text: str) -> None:
        pass

# notes/module.py, in configure():  container.bind(Reminders, NoReminders)
# notes/service.py:                  def __init__(self, notes: NoteRepository, reminders: Reminders)
```

## Adapter (in the composing module, e.g. general)

```python
# general/adapters.py
from core import Lazy
from notes.ports import Reminders
from todos.service import TodoService


class TodoReminders(Reminders):
    def __init__(self, todos: Lazy[TodoService]):   # Lazy only if this closes a constructor cycle
        self._todos = todos

    def remind(self, owner_id: int, text: str) -> None:
        self._todos.get().create(owner_id, text, tags=["reminder"])

# general/module.py:  DEPENDS gains "notes";  configure(): container.bind(Reminders, TodoReminders)
# general/build.gradle.kts:  implementation(project(":notes"))
```

## Integration test (application/src/test/java/dev/graalpy/application/ApplicationTest.java)

```java
@Test
void notesCanBeCreatedAndRead() {
    var created = http.post("/notes", "{\"owner_id\":1,\"text\":\"hello\"}");
    assertThat(created.status()).isEqualTo(201);
    assertThat(http.get("/notes/999").status()).isEqualTo(404);
}
```

## Subdomain layout (module that grows)

```python
# notes/module.py: only combines subdomains
from notes.drafts import wiring as drafts
from notes.published import wiring as published

DEPENDS = ("core", "security")
SUBDOMAINS = (drafts, published)


def configure(container):
    for subdomain in SUBDOMAINS:
        subdomain.configure(container)


CONTROLLERS = tuple(c for s in SUBDOMAINS for c in s.CONTROLLERS)
INDEXES = tuple(i for s in SUBDOMAINS for i in s.INDEXES)
WARMUP = tuple(w for s in SUBDOMAINS for w in s.WARMUP)
```

```python
# notes/drafts/wiring.py: same contract as a flat module.py, minus DEPENDS
from notes.drafts.controllers.draft_controller import DraftController
from notes.drafts.repositories.draft_repository import DraftRepository
from notes.drafts.services.draft_service import DraftService


def configure(container):
    container.bind(DraftRepository).bind(DraftService).bind(DraftController)


CONTROLLERS = (DraftController,)
INDEXES = (("drafts", {"owner_id": 1}, {}),)
WARMUP = (("GET", "/drafts", None),)
```

Files: `notes/drafts/__init__.py`, `notes/drafts/{models,repositories,services,controllers}/__init__.py`, then
one class per file: `models/draft.py`, `repositories/draft_repository.py`, `services/draft_service.py`,
`controllers/draft_controller.py`.
