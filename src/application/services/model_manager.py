import threading
from typing import (
    Callable,
    Dict,
    List,
    NamedTuple,
    Optional,
)

from src import log

_LOADING = "Loading..."
_UNLOADING = "Unloading..."


class ManagedModel(NamedTuple):
    name: str
    loaded: Callable[[], bool]
    load: Optional[Callable[[], None]] = None
    unload: Optional[Callable[[], None]] = None
    state: Optional[Callable[[], str]] = None


class ModelManager:
    def __init__(self, can_unload: Optional[Callable[[], bool]] = None) -> None:
        self.__can_unload = can_unload or (lambda: True)
        self.__models: Dict[str, ManagedModel] = {}
        self.__pending: Dict[str, str] = {}
        self.__errors: Dict[str, str] = {}
        self.__lock = threading.Lock()
        self.__action_lock = threading.Lock()

    def register(self, *models: ManagedModel) -> None:
        for model in models:
            self.__models[model.name] = model

    def models(self) -> List[ManagedModel]:
        return list(self.__models.values())

    def state(self, name: str) -> str:
        with self.__lock:
            if name in self.__pending:
                return self.__pending[name]
            if name in self.__errors:
                return self.__errors[name]
        model = self.__models[name]
        if model.state is not None:
            try:
                return model.state()
            except Exception as e:  # pylint: disable=broad-exception-caught
                return f"Error: {str(e)[:80]}"
        return "Loaded" if model.loaded() else "Not loaded"

    def run(self, name: str, action: str) -> bool:
        model = self.__models[name]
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
        with self.__lock:
            if name in self.__pending:
                return False
            self.__pending[name] = _LOADING if action == "load" else _UNLOADING
            self.__errors.pop(name, None)
        return True

    def __execute(self, model: ManagedModel, func: Callable[[], None], action: str) -> None:
        try:
            with self.__action_lock:
                func()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"{model.name}: {action} failed: {e}")
            with self.__lock:
                self.__errors[model.name] = f"Error: {str(e)[:80]}"
        finally:
            with self.__lock:
                self.__pending.pop(model.name, None)
            log.model(f"{model.name}: {self.state(model.name)}")
