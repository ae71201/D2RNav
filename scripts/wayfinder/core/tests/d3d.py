"""D3D12 replay. Keep shader disk caches and all outputs inside the test directory."""
import hashlib
import struct
import subprocess

from fixtures import ART, OUT

RUNNER = ART / "PathMaster200Review/replay.exe"
BASELINE = "28e0aeb2cb0d22b0719d1ea3211a5b367b0d4c4c7e7fadc6c2aae55474bebb0c"
WORDS = struct.Struct("<40I")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(shader, data, *, baseline):
    OUT.mkdir(exist_ok=True, parents=True)
    code = shader.read_bytes()
    digest = sha(code)
    if baseline and digest != BASELINE:
        raise ValueError(f"The HD13 fixture changed: {digest}")
    inputs = "".join(f.line for f in data).encode("ascii")
    key = sha(bytes.fromhex(digest)+hashlib.sha256(RUNNER.read_bytes()).digest()+inputs)
    path = OUT / ("reference-"+key+".bin" if baseline else "candidate-"+key+".bin")
    if not (baseline and path.is_file()):
        target = OUT / (digest+".dxil")
        target.write_bytes(code)
        print("D3D12", shader, len(data), "frames", flush=True)
        result = subprocess.run([RUNNER, target], cwd=OUT, input=inputs,
                                capture_output=True, timeout=600)
        if result.returncode:
            raise RuntimeError(f"replay exited {result.returncode}: {result.stderr[-800:]!r}")
        lines = result.stdout.splitlines()
        if len(lines) != len(data):
            raise ValueError(f"Expected {len(data)} rows, got {len(lines)}")
        buf = bytearray()
        for line in lines:
            values = [0]*40
            for word in line.split(b" END ")[0].split():
                if word.startswith(b"0:"):
                    _, pos, value = map(int, word.split(b":"))
                    if pos >= 216:
                        values[pos-216] = value
            buf.extend(WORDS.pack(*values))
        path.write_bytes(buf)
    raw = path.read_bytes()
    if len(raw) != WORDS.size*len(data):
        raise ValueError(f"Truncated replay: {path}")
    return digest, key, [(0,)*216+row for row in WORDS.iter_unpack(raw)]


def validate_reference(data, rows):
    errors = []
    for n, (f, r) in enumerate(zip(data, rows, strict=True)):
        g = r[217] if r[216] == 0x54334d31 and r[218] == (r[217]^0xffffffff) else None
        level = r[239] if r[236] == 0x4e415631 else None
        bounds = (r[240]&65535, r[240]>>16, r[241]&65535, r[241]>>16)
        if f.seed != g or level != f.level or (f.bounds and f.bounds != bounds):
            errors.append([n, f.group, f.seed, g, f.level, level, list(f.bounds), list(bounds)])
    return errors
