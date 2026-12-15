"""Developer-only D3D11 replay of the actual Resolve DXBC. No game or HD13 cache."""
import atexit
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import threading

from PIL import Image


HERE = (Path(sys._MEIPASS) / "tools/display" if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent)
SCENES = {
    "showcase": "网格预览",
    "dense": "库拉集市 · 七目标",
    "near": "靠近小站",
    "arrived": "抵达小站",
    "mixed": "近远混合",
    "town": "流亡营地",
    "boss": "首领与任务 · 模拟",
    "eight": "八目标极限 · 模拟",
}
BACKGROUND_RGB = {"flat": (24, 29, 34), "light": (218, 220, 224)}
_BACKGROUNDS = ("scene", "flat", "light")
_CAPTURES = json.loads((HERE / "scenes/captures.json").read_bytes())
_FRAME = struct.Struct("<1028I")
_LOCK = threading.Lock()
_work = _worker = None

# Independent of the game's route catalog. Each entry is (caption ID, local
# subtile delta X, delta Y). The last one is within the four-subtile arrival
# radius but still projects to the right of the centre crosshair.
SHOWCASE = (
    (168, -64, -64),  # Diablo
    (20, -64, 29),    # Forgotten Tower
    (94, 29, -64),    # Ruined Temple
    (167, 10, 80),    # Waypoint
    (6, 80, 10),      # Black Marsh, approximate exit
    (1, 3, -2),       # Rogue Encampment, arrived
)


def _synthetic(scene):
    # Offsets are local subtiles. Preserve two separate instances of ID 92.
    if scene == "showcase":
        points = SHOWCASE
        approximate = 1 << 4
    elif scene == "boss":
        points = [(6, -30, -62), (20, -80, -45), (142, 13, -1), (156, 32, 70), (167, -66, 77)]
        approximate = 1
    else:
        points = [(94, -84, -24), (95, -31, -69), (81, 9, -82), (92, 67, -40),
                  (92, 89, 48), (79, 59, 109), (167, -53, 109), (142, -74, 31)]
        approximate = 0x24
    w = [0] * 1028
    w[4+236] = 0x57460103
    w[4+239] = 25 if scene == "boss" else 80
    flags = 1 if scene == "boss" else 3
    w[4+225] = flags | ((1 << len(points)) - 1) << 8 | approximate << 16
    w[4+227] = w[4+228] = 200 | 200 << 16
    w[4+241] = 400 | 400 << 16
    for i, (label, x, y) in enumerate(points):
        w[4+244+i] = (200+x) | (200+y) << 16
        w[4+252+i//4] |= label << (8*(i % 4))
    return _FRAME.pack(*w)


def capture(mode, scene, direct=False):
    """Return a 4112-byte offline replay record, with the original Edge cache if requested."""
    if mode not in ("edge", "head", "feet") or scene not in SCENES:
        raise ValueError("Unknown preview mode or scene")
    if scene in ("showcase", "boss", "eight"):
        return _synthetic(scene)
    record = _CAPTURES[scene]
    words = [0] * 1028
    words[220:260] = record["bin0"]
    for start in (512, 768, 1024):
        words[start:start+4] = record["replica"]
    use_cache = mode == "edge" and not direct
    if use_cache:
        words[428:512] = record["edge"]
    data = _FRAME.pack(*words)
    if hashlib.sha256(data).hexdigest() != record["edge_sha256" if use_cache else "panel_sha256"]:
        raise ValueError(f"Changed preview capture: {scene}")
    return data


def _compile(folder):
    env = dict(os.environ, TEMP=str(folder), TMP=str(folder))
    setup = ""
    if not (shutil.which("cl") and env.get("INCLUDE")):
        vs = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        if not vs.is_file():
            raise RuntimeError("预览需要 MSVC x64 和 Windows SDK，请安装 Visual Studio C++ 桌面开发工具。")
        path = subprocess.check_output([
            vs, "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
            "-property", "installationPath", "-utf8",
        ], encoding="utf8", creationflags=subprocess.CREATE_NO_WINDOW, timeout=15).strip()
        if not path:
            raise RuntimeError("预览需要 MSVC x64 和 Windows SDK。")
        env["NAV_VCVARS"] = str(Path(path) / "VC/Auxiliary/Build/vcvars64.bat")
        setup = 'call "%NAV_VCVARS%" >nul || exit /b 1\n'
    shutil.copyfile(HERE / "offscreen.cpp", folder / "offscreen.cpp")
    shutil.copyfile(HERE / "scenes/backdrop.hlsl", folder / "backdrop.hlsl")
    (folder / "build.cmd").write_text(
        "@echo off\n" + setup
        + "cl /nologo /utf-8 /std:c++20 /EHsc /O2 /MT offscreen.cpp /link d3d11.lib d3dcompiler.lib\n",
        encoding="ascii")
    result = subprocess.run(["cmd.exe", "/d", "/c", "build.cmd"], env=env, cwd=folder,
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=90)
    if result.returncode:
        raise RuntimeError((result.stdout + result.stderr).decode("mbcs", errors="replace")[-2000:])


def _start():
    global _work, _worker
    if _worker is not None:
        return _worker
    if getattr(sys, "frozen", False):
        program = HERE / "offscreen.exe"
        folder = HERE / "scenes"
        if not program.is_file() or not (folder / "backdrop.hlsl").is_file():
            raise RuntimeError("缺少内置 D3D11 预览资源，请重新获取完整的生成器")
    else:
        if _work is None:
            tmp = tempfile.TemporaryDirectory(prefix="d2rnav-display-")
            try:
                _compile(Path(tmp.name))
            except Exception:
                tmp.cleanup()
                raise
            _work = tmp
        folder = Path(_work.name)
        program = folder / "offscreen.exe"
    args = [program]
    if os.getenv("D2RNAV_DISPLAY_WARP") == "1":
        args.append("warp")
    _worker = subprocess.Popen(args, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
    # Release the child before the temporary folder or PyInstaller bundle goes away.
    atexit.unregister(close)
    atexit.register(close)
    return _worker


def _stop():
    global _worker
    if _worker is None:
        return ""
    proc, _worker = _worker, None
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=5)
    message = proc.stderr.read().decode(errors="replace").strip()
    for stream in (proc.stdin, proc.stdout, proc.stderr):
        try:
            stream.close()
        except BrokenPipeError:
            pass
    return message


def close():
    """Release the GPU and private build directory, including on normal server exit."""
    global _work
    with _LOCK:
        _stop()
        if _work is not None:
            _work.cleanup()
            _work = None


def render_rgb(shader, mode, scene, width, height, *, direct=False, background="scene"):
    """Draw the exact PS body on a local GPU or WARP, without CSS or resampling."""
    if (type(width) is not int or type(height) is not int or not 640 <= width <= 4096
            or not 480 <= height <= 2160 or background not in _BACKGROUNDS):
        raise ValueError("Invalid preview resolution or background")
    if not isinstance(shader, bytes) or not 32 <= len(shader) <= 2**21 or (
            shader[:4] != b"DXBC" or struct.unpack_from("<I", shader, 24)[0] != len(shader)):
        raise ValueError("Expected compiled Resolve DXBC")
    frame = capture(mode, scene, direct)
    header = struct.pack("<4I", width, height, _BACKGROUNDS.index(background), len(shader))
    with _LOCK:
        proc = _start()
        timeout = threading.Timer(30, proc.kill)
        timeout.daemon = True
        timeout.start()
        try:
            proc.stdin.write(header + frame + shader)
            proc.stdin.flush()
            pixels = proc.stdout.read(width * height * 4)
            if len(pixels) != width * height * 4:
                raise OSError("Incomplete framebuffer")
        except OSError as exc:
            reason = _stop()
            raise RuntimeError(reason or "D3D11 preview failed or timed out") from exc
        finally:
            timeout.cancel()
    return Image.frombytes("RGB", (width, height), pixels, "raw", "RGBX")


def render_frame(shader, mode, scene, width, height, *, direct=False, background="scene"):
    """Return lossless PNG bytes at native resolution."""
    image = render_rgb(shader, mode, scene, width, height, direct=direct, background=background)
    buffer = io.BytesIO()
    image.save(buffer, "PNG", compress_level=1)
    return buffer.getvalue()
