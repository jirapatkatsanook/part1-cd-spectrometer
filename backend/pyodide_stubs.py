"""ตัวแทนโมดูลที่ Optiland import แต่การคำนวณรังสีไม่ได้ใช้ (numba = ตัวเร่ง JIT, vtk/matplotlib/seaborn = วาดรูป)
ใช้ใน Pyodide ซึ่งไม่มีแพ็กเกจเหล่านี้; numba.njit/jit คืนฟังก์ชันเดิม (Python ล้วน ผลเท่าเดิม)"""
import importlib.abc, importlib.machinery, sys, types

STUB_ROOTS = {"numba", "vtk", "matplotlib", "seaborn", "requests", "tabulate",
              "mpl_toolkits", "PIL"}


def _jit(*a, **k):
    if a and callable(a[0]) and len(a) == 1 and not k:
        return a[0]
    return lambda f: f


class _Dummy:
    def __init__(self, *a, **k): pass
    def __call__(self, *a, **k): return _Dummy()
    def __getattr__(self, n): return _Dummy()
    def __getitem__(self, k): return _Dummy()
    def __iter__(self): return iter(())
    def __mro_entries__(self, bases): return (object,)


class _Loader(importlib.abc.Loader):
    def create_module(self, spec):
        m = types.ModuleType(spec.name)
        m.__path__ = []
        if spec.name.startswith("numba"):
            m.njit = m.jit = m.register_jitable = m.vectorize = m.generated_jit = _jit
            m.prange = range
        m.__getattr__ = lambda n: _Dummy()
        return m

    def exec_module(self, module): pass


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name.split(".")[0] in STUB_ROOTS:
            return importlib.machinery.ModuleSpec(name, _Loader(), is_package=True)
        return None


def install():
    sys.meta_path.insert(0, _Finder())


def use_numpy_array_path():
    """ไม่มี numba → ให้ Optiland ใช้เส้นทางอาร์เรย์ของ NumPy ที่มีอยู่แล้วใน Optiland (สูตรเดียวกัน)
    แทนลูปสเกลาร์ที่ปกติถูก JIT คอมไพล์"""
    import optiland.backend.numpy_backend.conic as c
    c._can_fuse_numpy = lambda *a, **k: False
