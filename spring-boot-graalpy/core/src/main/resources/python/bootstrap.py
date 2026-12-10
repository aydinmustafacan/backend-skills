"""Evaluated by PythonRuntime (Java) before anything else.

Each Gradle module is a jar that carries its Python package under python/<package>/. Python cannot see
inside jars, so this installs an import hook that reads sources through the Java `classpath` object,
then builds the application from every module the classpath announces.
"""
import importlib.abc
import importlib.util
import sys


def _from_host(value):
    """A Java null as None (GraalPy 23.1 passes it as a foreign object that only answers == None); see core.host."""
    return None if value is None or value == None else value  # noqa: E711


class ClasspathImporter(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Finds `a.b` at python/a/b/__init__.py or python/a/b.py on the Java classpath."""

    def __init__(self, classpath, root="python"):
        self._classpath = classpath
        self._root = root
        self._sources = {}

    def find_spec(self, fullname, path=None, target=None):
        base = f"{self._root}/{fullname.replace('.', '/')}"
        for resource, is_package in ((f"{base}/__init__.py", True), (f"{base}.py", False)):
            source = _from_host(self._classpath.read(resource))
            if source is not None:
                self._sources[fullname] = (resource, str(source))
                return importlib.util.spec_from_loader(
                    fullname, self, origin=f"classpath:{resource}", is_package=is_package)
        return None

    def create_module(self, spec):
        return None  # default module creation

    def exec_module(self, module):
        resource, source = self._sources.pop(module.__name__)
        exec(compile(source, f"classpath:{resource}", "exec"), module.__dict__)


def _install_compat_modules():
    """GraalPy 23.1 (the Java 17 build) cannot load its C-based `struct` without GraalVM's LLVM runtime, which
    base64 and secrets import too. Put the pure-Python stand-in (core/compat/struct.py) in its place."""
    try:
        import struct  # noqa: F401
    except SystemError:
        sys.modules.pop("struct", None)
        import importlib
        sys.modules["struct"] = importlib.import_module("core.compat.struct")


def boot(classpath, host_store=None, host_settings=None, warmup=False):
    """Called by Java per context; returns an Application whose `handle` serves requests.

    `host_store` is the Java DocumentStore (MongoDB) shared by all contexts; None means an in-memory store
    private to this app (used for warm-up, and when running without a database).
    `host_settings` is the Java Settings (Spring's Environment), the same for every context.
    `warmup`: build the throwaway warm-up app, whose requests run as core.web.WARMUP.
    """
    host_store, host_settings = _from_host(host_store), _from_host(host_settings)
    if not any(isinstance(f, ClasspathImporter) for f in sys.meta_path):
        sys.meta_path.append(ClasspathImporter(classpath))  # after the stdlib finders
        _install_compat_modules()
    from core.application import Application
    from core.settings import Settings
    from core.store import HostDocumentStore, InMemoryStore
    store = InMemoryStore() if host_store is None else HostDocumentStore(host_store)
    return Application.from_modules([str(name) for name in classpath.modules()], store, Settings(host_settings),
                                     bool(warmup))
