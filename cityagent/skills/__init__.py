"""Evolved skill library. Every public add_*/shape_*/recipe_* function of every module is re-exported."""
import importlib
import pkgutil

for _m in pkgutil.iter_modules(__path__):
    _mod = importlib.import_module(f"{__name__}.{_m.name}")
    for _k, _v in vars(_mod).items():
        if _k.startswith(("add_", "shape_", "recipe_")) and callable(_v):
            globals()[_k] = _v
