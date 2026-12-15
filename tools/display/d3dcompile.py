"""Compile the in-memory Resolve source with Windows' Direct3D compiler."""
import ctypes as ct
from functools import lru_cache
import os


_SYSTEM32 = 0x800  # LOAD_LIBRARY_SEARCH_SYSTEM32
_O3 = 1 << 15      # D3DCOMPILE_OPTIMIZATION_LEVEL3


@lru_cache(maxsize=1)
def require_compiler():
    """Resolve only the Windows copy, never a DLL in the working directory."""
    if os.name != "nt":
        raise ValueError("显示着色器编译需要 Windows")
    try:
        compile_fn = ct.WinDLL("d3dcompiler_47.dll", winmode=_SYSTEM32).D3DCompile
    except (AttributeError, OSError) as exc:
        raise ValueError("无法加载 Windows 系统组件 d3dcompiler_47.dll") from exc
    compile_fn.argtypes = [
        ct.c_char_p, ct.c_size_t, ct.c_char_p, ct.c_void_p, ct.c_void_p,
        ct.c_char_p, ct.c_char_p, ct.c_uint, ct.c_uint,
        ct.POINTER(ct.c_void_p), ct.POINTER(ct.c_void_p),
    ]
    compile_fn.restype = ct.c_int32  # HRESULT
    return compile_fn


def _read_blob(blob):
    if not blob:
        return b""
    # ID3DBlob inherits QueryInterface, AddRef, Release from IUnknown.
    methods = ct.cast(blob, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
    try:
        address = ct.WINFUNCTYPE(ct.c_void_p, ct.c_void_p)(methods[3])(blob)
        size = ct.WINFUNCTYPE(ct.c_size_t, ct.c_void_p)(methods[4])(blob)
        return ct.string_at(address, size)
    finally:
        ct.WINFUNCTYPE(ct.c_uint, ct.c_void_p)(methods[2])(blob)


def compile_resolve(source):
    """No include handler, filesystem access or compiler executable needed."""
    data = source.encode("utf-8")
    code, errors = ct.c_void_p(), ct.c_void_p()
    result = require_compiler()(data, len(data), b"overlay.hlsl", None, None,
                                b"main", b"ps_5_0", _O3, 0, ct.byref(code), ct.byref(errors))
    try:
        diagnostic = _read_blob(errors).rstrip(b"\0").strip()
    finally:
        binary = _read_blob(code)
    if result < 0 or diagnostic or not binary:
        reason = diagnostic.decode("utf-8", errors="replace")[:1300]
        raise ValueError(f"显示着色器编译失败 (0x{result & 0xffffffff:08X})\n{reason}")
    return binary
