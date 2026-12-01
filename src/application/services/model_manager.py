import threading
from typing import (
    Callable,
    Dict,
    List,
    NamedTuple,
    Optional,
)

from src import log

LOADING = "Loading..."
UNLOADING = "Unloading..."


class ManagedModel(NamedTuple):
    name: str
    loaded: Callable[[], bool]
    load: Optional[Callable[[], None]] = None
    unload: Optional[Callable[[], None]] = None
    state: Optional[Callable[[], str]] = None


class ModelManager:
    def __init__(self, can_unload: Optional[Callable[[], bool]] = None) -> None:
        self.__can_unload = can_unload or (lambda: True)
        self._models: Dict[str, ManagedModel] = {}
        self._pending: Dict[str, str] = {}
        self._errors: Dict[str, str] = {}
        self._lock = threading.Lock()
        self.__action_lock = threading.Lock()

    def register(self, *models: ManagedModel) -> None:
        for model in models:
            self._models[model.name] = model

    def models(self) -> List[ManagedModel]:
        return list(self._models.values())

    def state(self, name: str) -> str:
        with self._lock:
            if name in self._pending:
                return self._pending[name]
            if name in self._errors:
                return self._errors[name]
        model = self._models[name]
        if model.state is not None:
            try:
                return model.state()
            except Exception as e:  # pylint: disable=broad-exception-caught
                return f"Error: {str(e)[:80]}"
        return "Loaded" if model.loaded() else "Not loaded"

    def run(self, name: str, action: str) -> bool:
        model = self._models[name]
        func = getattr(model, action)
        if func is None:
            return False
        if action == "unload" and not self.__can_unload():
            log.warn(f"{model.name} is in use - wait until the current operation finishes")
            return False
        if not self.__mark(name, action):
            return False
        threading.Thread(target=self.__execute, args=(model, func, action), daemon=True).start()
        return True

    def __mark(self, name: str, action: str) -> bool:
        with self._lock:
            if name in self._pending:
                return False
            self._pending[name] = LOADING if action == "load" else UNLOADING
            self._errors.pop(name, None)
        return True

    def __execute(self, model: ManagedModel, func: Callable[[], None], action: str) -> None:
        try:
            with self.__action_lock:
                func()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"{model.name}: {action} failed: {e}")
            with self._lock:
                self._errors[model.name] = f"Error: {str(e)[:80]}"
        finally:
            with self._lock:
                self._pending.pop(model.name, None)
            log.model(f"{model.name}: {self.state(model.name)}")
