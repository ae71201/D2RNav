"""Offline invariants. No installed game, editor or GPU required."""

import json
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts.wayfinder.core.captions import labels
from tools.bin_full.compute import portable
from tools.pixel import link, profiles, release


def seed_branch(source, *, pixel, packet=None):
    """Select the requested paths and preserve all other nested shader guards."""
    symbols = {"WF_PIXEL_MAP": pixel}
    if packet is not None:
        symbols["WF_BIN_PACKET"] = packet
    output, stack = [], []
    visible = True
    for line in source.splitlines(keepends=True):
        directive = line.strip().split()
        tag = directive[0] if directive else ""
        if tag in ("#if", "#ifdef", "#ifndef"):
            local = tag != "#if" and len(directive) == 2 and directive[1] in symbols
            stack.append((visible, local))
            if local:
                visible = visible and (symbols[directive[1]] == (tag == "#ifdef"))
                continue
        elif tag in ("#else", "#elif"):
            parent, local = stack[-1]
            if local:
                if tag == "#elif":
                    raise ValueError("Unexpected Pixel seed condition")
                visible = parent and not visible
                continue
        elif tag == "#endif":
            visible, local = stack.pop()
            if local:
                continue
        if visible:
            output.append(line)
    if stack:
        raise ValueError("Unbalanced shader guards")
    return "".join(output)


def unpack(bitmap):
    return bytes((byte >> shift) & 3 for byte in bitmap for shift in (0, 2, 4, 6))


class PixelRelease(unittest.TestCase):
    def test_t44_fixed_layout(self):
        # DLSS may leave a smaller viewport inside an output-sized texture.
        for vw, vh, tw, th in ((287, 168, 960, 540), (288, 167, 960, 540),
                               (288, 168, 288, 168), (320, 180, 640, 360),
                               (480, 270, 480, 270), (480, 270, 960, 540),
                               (557, 313, 960, 540), (960, 540, 960, 540)):
            fits = 287.5 / vw <= 1 and 167.5 / vh <= 1
            self.assertEqual(fits, vw >= 288 and vh >= 168)
            if not fits:
                continue
            points = set()
            for j in range(-128, 19712):
                col, row = (j + 128, 0) if j < 0 else (j & 255, 1 + (j >> 8))
                x, y = 32 + col, 12 + 2 * row + (col & 1)
                self.assertLess(x, min(vw, tw))
                self.assertLess(y, min(vh, th))
                dx, dy = x - 32, y - 12
                self.assertFalse((dx ^ dy) & 1)
                self.assertEqual(dx - 128 if dy < 2 else ((dy >> 1) - 1) * 256 + dx, j)
                points.add((x, y))
            self.assertEqual(len(points), 19840)

    def test_t44_paired_word_addresses(self):
        # The first symbol of each pair is on the even row. The two
        # loads at offsets (0,0) and (1,1) must stay inside a 288x168 SRV.
        body = (profiles.UI / "transport.hlsli").read_text(encoding="utf-8")
        self.assertIn("p3Field.Load(at,int2(1,1))", body)
        for base, length in ((0, 896), (9568, 289), (12672, 660)):
            for i in range(length):
                start = base + 2 * (16 * i // 3)
                shift = (32 * i) % 6
                self.assertEqual(3 * (start - base) + shift, 32 * i)
                self.assertIn(shift, (0, 2, 4))
                self.assertEqual(start & 1, 0)
                self.assertLess((start & 255) + 11, 256)
                self.assertLess(15 + 2 * (start >> 8), 168)
                # Test all 36 basis bits, including bits of neighbouring
                # words and the last partial group in each packet.
                for bit in range(36):
                    k = 2 * (bit // 6)
                    pair = 1 << (bit % 6)
                    result = (pair << (3 * k - shift) if k else pair >> shift)
                    self.assertEqual(result & 0xffffffff, ((1 << bit) >> shift) & 0xffffffff)

    def test_promote(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source, target = root / "build.zip", root / "packages" / "mod.zip"
            source.write_bytes(b"previous")
            release.promote(source, target)
            source.write_bytes(b"new")
            with patch.object(release.shutil, "copyfile", side_effect=OSError):
                with self.assertRaises(OSError):
                    release.promote(source, target)
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertEqual(list(target.parent.iterdir()), [target])
            release.promote(source, target)
            self.assertEqual(target.read_bytes(), b"new")

    def test_profiles(self):
        programs = set()
        for lang in profiles.LANGUAGES:
            for mode in profiles.MODES:
                with self.subTest(lang=lang, mode=mode):
                    src, art = profiles.source(lang, mode)
                    self.assertIn(f"#define MAP_MODE {int(mode == 'Map')}", src)
                    self.assertIn(f"#define PANEL_MODE {int(mode in ('Head','Feet'))}", src)
                    self.assertIn(f"prismRows[{len(art)//16}]", src)
                    self.assertIn("#define COW_CACHE 1", src)
                    words = src.split("static const uint omitted[6]={", 1)[1].split("};", 1)[0]
                    mask = [int(word.removesuffix("u")) for word in words.split(",")]
                    hidden = [i for i in range(173) if mask[i // 32] & (1 << (i % 32))]
                    self.assertEqual(hidden, [141, 142, 143, 145, 166])
                    self.assertIn("1.00f*scale-abs(length(d)-4.4f*scale)", src)
                    self.assertIn("coverageCell(px,fixedFarm)", src)
                    self.assertNotIn("unitsFont(", src)
                    self.assertNotIn("#include", src)
                    self.assertLess(len(art), 65536)
                    programs.add(src)
        self.assertEqual(len(programs), 12)
        head = profiles.source("zhCN", "Head")[0]
        feet = profiles.source("zhCN", "Feet")[0]
        self.assertEqual(head.replace("PANEL_Y 0.347000", "PANEL_Y 0.597000"), feet)

    def test_geometry_inputs(self):
        vertex = profiles.read(profiles.UI / "geometry.hlsl")
        self.assertEqual(vertex.count("register("), 1)
        self.assertIn("register(b0)", vertex)
        self.assertNotIn("Texture", vertex)
        self.assertNotIn("SV_ClipDistance", vertex)

    def test_grid_history_staging(self):
        # Grid may read the prior packet only before publishing the next one.
        # The farm precheck precedes staging, and title widths reuse its storage.
        folder = release.compute.HERE / "monster"
        source = profiles.read(folder / "monster.hlsli")
        self.assertIn("#define MONSTER_PRIOR(i) gridHistory(i)", profiles.read(folder / "grid.hlsl"))
        compact = re.sub(r"\s+", "", re.sub(r"//[^\n]*", "", source))
        self.assertIn("if(lane<27u){uintword=lane<8u?lane:lane<16u?lane+72u:"
                      "lane<24u?lane+88u:lane<26u?lane+238u:895u;kinds[lane]=readWord(3u*word);", compact)
        slots = [*range(8), *range(80, 88), *range(104, 112), 262, 263, 895]
        self.assertEqual(len(set(slots)), 27)
        for start, count in ((80, 8), (104, 8), (262, 2)):
            shift = start - slots.index(start)
            self.assertIn(f"if(i-{start}u<{count}u)returnkinds[i-{shift}u];", compact)
        self.assertIn("if(i<8u)returnkinds[i];", compact)
        self.assertIn("if(i==895u)returnkinds[26];returnreadWord(3u*i);", compact)
        fence = "GroupMemoryBarrierWithGroupSync();"
        offset = compact.index("voidsolve(")
        for item in ("cowHeader(readWord(3u*82u))", "stageGridHistory(lane);",
                     "assignSignals(lane,n);", fence, "restoreAffixes(lane,n,player);",
                     "cowAppend(lane,player);", fence, "kinds[lane]=", fence, "uintkind=kinds[lane]"):
            offset = compact.index(item, offset) + len(item)

    def test_bin_seed_compatibility(self):
        # The 595.xx-safe bound depends on rejecting a third missing tile
        # before multiplication. Other consumers still need the wide check.
        nav = release.compute.navigation("zhCN")
        scan = nav.split("void searchCamp(", 1)[1].split("uint batch=", 1)[0]
        self.assertLess(scan.index("if(++missing>2u)"), scan.index("limit*=radix"))
        self.assertIn("uint radix=f>=4?((item>>10)&31):12;", scan)
        bounded, fallback = scan.split("uint radix=", 1)[1].split("#else", 1)
        self.assertIn("#ifdef WF_BIN_PACKET", bounded)
        self.assertIn("if(radix==0u)", bounded)
        self.assertNotIn("/radix", bounded)
        self.assertIn("limit>0xffffffffu/radix", fallback)
        # Avoid the large indexed table and the early-return chain that
        # previously broke AMD long jumps between table banks.
        loader = nav.split("void loadTownQR(", 1)[1].split("#define WF_BIN_PACKET", 1)[0]
        self.assertIn("[branch]if(f<4u)", loader)
        self.assertNotIn("return", loader)
        self.assertNotIn("qrRows[", nav)
        self.assertEqual(loader.count("]=uint4("), 3507)

    def test_pixel_seed_isolation(self):
        from tools.bin_full.compute import build as legacy

        pixel = seed_branch(release.compute.navigation("zhCN"), pixel=True)
        previous = seed_branch(legacy.navigation(), pixel=False, packet=True)
        for token in ("edgeSelections[248]", "loadRetryTags(face);", "int lastPick=0;",
                      "if(bank==2u)models=5;", "uint2 bias=fullProduct(slope.y,inputWord);"):
            self.assertIn(token, pixel)
            self.assertNotIn(token, previous)
        for token in ("edgeMasks[248]", "int coef[18],upper[18];", "if(bank)models=5;",
                      "if(verifyStarts(g,f,false)&&verifyStarts(g,f,true))return true;",
                      "if(!slope.y)return q;"):
            self.assertIn(token, previous)
            self.assertNotIn(token, pixel)
        self.assertEqual(previous.count("loadGuardQR(face,lane);"), 2)
        self.assertEqual(previous.count("searchCamp(job,face,share,task);"), 3)

    def test_bin_qr_batches(self):
        nav = seed_branch(release.compute.navigation("zhCN"), pixel=True)
        self.assertNotIn('#include "search_view.hlsli"', nav)
        # Check the expanded BIN path. Identify each phase by its work,
        # independent of whitespace or additional conditions on the branch.
        code = re.sub(r"\s+", "", re.sub(r"//[^\n]*", "", nav))
        batches = code[code.index("if(!reuse&&aligned){"):code.index("LOOPfor(uintviews=aligned;")]
        call = "searchCamp(job,face,share,task);"
        fence = "GroupMemoryBarrierWithGroupSync();"
        # A full alignment excludes every guard pivot. Check the conditions
        # which allow the fallback table and kernel to be shared.
        self.assertIn("if(face>=5&&present<ruleAt(3)){", code)
        self.assertIn("if(pivot)InterlockedOr(useGuard,1u<<view);", code)
        self.assertIn("boolcomplete=present==ruleAt(3)&&extra==guardSize(face);", code)
        self.assertIn("if(complete)InterlockedOr(fullViews,1u<<view);", code)
        self.assertIn("uintaligned=fullViews?fullViews:ready;", code)
        active = re.sub(r"#ifndefWF_BIN_PACKET.*?#endif", "", batches)
        for loader in ("TownQR", "GuardQR", "CampRetry", "KurastRetry"):
            self.assertEqual(active.count("load" + loader + "("), 1)
        self.assertIn("if(edgePass&&face==5)models=resumeAt==4u?2u:4u;", active)
        self.assertIn("if(edgePass&&face==5)job+=4u*(resumeAt-1u);", active)
        stop = "found&&!partial&&countbits(aligned)==1"
        done = fence + "if(stop)break;"

        def ordered(*parts):
            offset = 0
            for item in parts:
                offset = active.index(item, offset) + len(item)
        self.assertEqual(active.count(call), 1)
        self.assertEqual(active.count(fence), 8)
        ordered("uintselected=kurast&&resumeAt?0u:aligned&~useGuard;", "if(selected){",
                "loadTownQR(face,lane);", fence, "fromGuard=false;",
                "LOOPfor(uintbank=0;bank<3u;bank++){", "LOOPfor(uintviews=selected;",
                "if(bank==2u)models=5;", call, fence, stop, done, "#undefEDGE_RETRY}",
                "if(bank){", "if(!edgePass)" + fence, "if(!edgePass||face!=3u||bank==2u)break;",
                "loadCampRetry(lane);", fence, "}else{", "uintpivots=aligned&useGuard;",
                "if(!pivots){", "boolretry=face>=2&&countbits(fullViews)==1&&"
                "(!found||(kurast&&resumeAt))&&!failed&&!moreWork;", fence,
                "if(retry&&kurast&&resumeAt<4u&&!lane)moreWork=1u;",
                "if(!retry||(kurast&&!resumeAt))break;", "selected=pivots?pivots:fullViews;",
                "edgePass=!pivots;", "fromGuard=pivots!=0u||face>=5;",
                "if(fromGuard)loadGuardQR(face,lane);", "if(edgePass&&face==5)loadKurastRetry(lane);",
                fence, "if(edgePass)" + fence)


    def test_bin_compact_camp_tables(self):
        from tools.pixel.compute.shared_state import _pack_camps

        core = release.compute.core.SOURCE / "seed"
        source = (core / "tables.hlsli").read_text(encoding="utf-8")
        nav = release.compute.navigation()
        def values(shader, name):
            block = shader.split("uint " + name + "[", 1)[1].split("{", 1)[1].split("};", 1)[0]
            return [int(x) for x in re.findall(r"(\d+)u", block)]
        packed = values(nav, "packedCamp")
        self.assertEqual(len(packed), 30)
        pairs = [(word >> shift) & 1023 for word in packed for shift in (0, 10, 20)]
        self.assertEqual([(xy & 31) + 31 * (xy >> 5) for xy in pairs], values(source, "campPositions"))
        offsets = values(source, "campOffsets")
        for key, expected in [("start", offsets[:-1]), ("stop", offsets[1:])]:
            word = int(re.search(key + r"=\((0x[0-9a-f]+)u>>\(f\*8\)\)&255u", nav)[1], 16)
            self.assertEqual(list(word.to_bytes(4, "little")), expected)
        with self.assertRaises(ValueError):
            _pack_camps(source.replace("65u,90u};", "65u,91u};"))

    def test_bin_writer_assignments(self):
        core = release.compute.core.SOURCE / "seed"
        nav = release.compute.navigation()
        for name, file in [("GuardQR", "windows"), ("CampRetry", "edges"), ("KurastRetry", "edges")]:
            def loader(text):
                return text.split("void load" + name + "(", 1)[1].split("\n}", 1)[0]
            old = loader((core / (file + ".hlsli")).read_text(encoding="utf-8"))
            new = loader(nav)
            self.assertGreater(old.count("lookup["), 0)
            pattern = r"lane==(\d+)"
            self.assertEqual(re.sub(pattern, "owner", old), re.sub(pattern, "owner", new))
            self.assertEqual([int(lane) // 3 for lane in re.findall(pattern, old)],
                             list(map(int, re.findall(pattern, new))))

    def test_pixel_qr_distributed_writes(self):
        source = (release.compute.core.SOURCE / "seed/tables.hlsli").read_text(encoding="utf8")
        table = source.split("static const uint4 qrRows[3507]={", 1)[1]
        rows = re.findall(r"uint4\((?:\d+u,){3}\d+u\)", table.split("};", 1)[0])
        spans = re.findall(r"if\(f==(\d+)\)\{at=(\d+);n=(\d+);\}", table)
        loader = release.compute.bin_tables(source).split("void loadTownQR(", 1)[1]
        self.assertIn("if((lane&63u)==0u)", loader)
        self.assertIn("uint slot=8u*f+(lane>>6u);", loader)
        banks = loader.split("[branch]switch(slot){")[1:]
        self.assertEqual(len(banks), 2)
        self.assertEqual(len(spans), 8)
        for face, start, count in (map(int, s) for s in spans):
            cases = re.findall(r"case (\d+)u:(.*?)break;", banks[face // 4], re.S)
            self.assertEqual(len(cases), 32)
            entries = []
            for lane in range(0, 512, 64):
                slot = face * 8 + lane // 64
                body = [s for i, s in cases if int(i) == slot]
                self.assertEqual(len(body), 1)
                entries.extend((int(i), v) for i, v in re.findall(
                    r"lookup\[(\d+)\]=(uint4\([^)]+\));", body[0]))
            self.assertEqual(sorted(entries), list(enumerate(rows[start:start+count], 256)))

    def test_bin_fixed_coordinate_columns(self):
        from scripts.wayfinder.core import navigation

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            config = navigation.CONFIG
            for name in ("maze_waypoints.json", "jungle_waypoints.json"):
                (folder / name).write_bytes((config / name).read_bytes())
            rows = {str(i): [[2, 0, 0], [2, 2048, 2048], [navigation.WAYPOINT, 0, 0]]
                    for i in range(1, 137)}
            (folder / "targets.json").write_text(json.dumps(rows), encoding="utf8")
            selection = folder / "order.json"
            selection.write_text(json.dumps({"1": [navigation.WAYPOINT, 2]}), encoding="utf8")
            with patch.object(navigation, "labels", return_value=navigation.labels()):
                shader = navigation.targets(folder, selection, pixel_map=True)
            fixed = shader.split("void fixedTargets(){", 1)[1].split("\n}", 1)[0]
            self.assertIn("area==1u,1u,", fixed.split("uint fixed1=", 1)[1].split(";", 1)[0])
            self.assertIn("area==1u,134219777u,", fixed.split("uint fixed2=", 1)[1].split(";", 1)[0])
            self.assertIn("if(fixed8)markWaypoint(unpack(fixed8-1u))", fixed)
            self.assertTrue(all(line.count("select(") <= 48 for line in fixed.splitlines()))

    def test_bin_edge_schedule_codes(self):
        from scripts.wayfinder.core.generate_edges import rooms

        nav = seed_branch(release.compute.navigation("zhCN"), pixel=True)
        words = [int(x) for x in re.findall(r"(\d+)u", nav.split("uint edgeSelections[248]={")[1].split("};")[0])]
        self.assertEqual(len(words), 248)
        self.assertIn("loadTownRules(face);\n    loadRetryTags(face);", nav)
        self.assertNotIn("edgeMasks[", nav)
        ranges = {int(i): (int(a), int(n), int(p)) for i, a, n, p in re.findall(
            r"if\(id==(\d+)u\) return uint3\((\d+),(\d+),(\d+)\);", nav)}
        written = {}
        for face, body in re.findall(r"if\(f==(\d+)\)\{(.*?)\n \}", nav.split("void loadRetryTags(")[1].split("\n}")[0], re.S):
            town = nav.split(f"if(townFace=={face}){{")[1].split("return;")[0]
            occupied = {int(x) for x in re.findall(r"lookup\[(\d+)\]=", town)}
            if face == "5":
                occupied.update(range(196, 213))
            slots = {}
            for row, entry in re.findall(r"lookup\[(\d+)\]=uint4\((.*?)\);", body):
                self.assertNotIn(int(row), occupied)
                occupied.add(int(row))
                self.assertLess(int(row), 256)
                for i, x in enumerate(re.findall(r"(\d+)u", entry)):
                    slots[4*int(row)+i] = int(x)
            written[int(face)] = slots
        checked = 0
        for key, tags, _, extra in rooms():
            if not extra:
                continue
            face = int(key[0])
            start, count, first = ranges[2*face+int(key[1]=="G")]
            self.assertEqual(count, len(extra))
            coords = [written[face][first+i] for i in range(len(tags))]
            for tag, v in zip(tags, coords):
                self.assertEqual((v & 1023, v >> 21), (tag & 1023, tag >> 18))
            for word, expected in zip(words[start:start+count], extra):
                actual = tuple(((v >> 10) & 63) + ((word >> ((v >> 16) & 31)) & 31) for v in coords)
                self.assertEqual(actual, expected)
                checked += 1
        self.assertEqual(checked, len(words))

    def test_native_ui_variants(self):
        stock = release.ROOT / "artifacts/vfx-stock-95039/native/ps_ui_p.bin"
        if not stock.exists():
            self.skipTest("Needs the local stock 95039 UI shader")
        native = release.checked(stock, release.STOCK_SHA)
        restore = profiles.read(profiles.UI / "restore.hlsli")
        patch_native = link._native_patch(restore)
        for index in set(range(7)) - set(link.SPRITES):
            with self.subTest(index=index):
                raw = link.code(native, index)
                _, old, original = link.parts(raw)
                _, decl, ops = link.parts(patch_native(raw, index))
                # No new CBV, sampler or texture, including the solid fill.
                resources = [x for x in old if link.opcode(x) in (88, 89, 90)]
                self.assertEqual([x for x in decl if link.opcode(x) in (88, 89, 90)], resources)
                self.assertEqual([x[2] for x in decl if link.opcode(x) == 98], [1, 2, 3])
                prefix, body = ops[:-len(original)], ops[-len(original):]
                # Early native-UV branches may write o0.x and o0.y
                # independently. None may bypass the redirected UV scratch.
                self.assertFalse(any(len(op) >= 3 and (op[1] & 0xfffff000) == 0x102000
                                     for op in prefix))
                opcodes = list(map(link.opcode, prefix))
                self.assertIn(13, opcodes)  # discard
                # The 720p last-column case needs derivatives after the fast
                # path check but before the sign split at the unmoved edge.
                outer = opcodes.index(31)
                inner = opcodes.index(31, outer + 1)
                slopes = [i for i, op in enumerate(opcodes) if op in (122, 124)]
                self.assertTrue(slopes and all(outer < i < inner for i in slopes))
                # Only replace source v1 reads. All swizzles, texture lookups,
                # colour math and native output writes must survive unchanged.
                scratch = link.gl.temps(decl)[1] - 1
                for op in body:
                    for j in range(1, len(op)-1):
                        if op[j] & 0xfffff000 == 0x100000 and op[j+1] == scratch:
                            op[j] += 0x1000
                            op[j+1] = 1
                self.assertEqual(body, original)

    def test_portal_captions(self):
        expected = {
            "zhCN": ["莉莉丝", "超级督瑞尔", "超级衣卒尔"],
            "enUS": ["Lilith", "Uber Duriel", "Uber Izual"],
            "koKR": ["릴리트", "우버 두리엘", "우버 이주알"],
        }
        for lang, titles in expected.items():
            with self.subTest(lang=lang):
                locale = release.ROOT / "tools/display/locales" / (lang + ".json")
                names = labels(None if lang == "zhCN" else locale)
                self.assertEqual(names[170:173], titles)
                chest = {"zhCN": "超级箱", "enUS": "Super Chest", "koKR": "슈퍼 상자"}[lang]
                self.assertEqual(names[148:150], [chest+"×2", chest+"×1"])
                folder = profiles.ASSETS / lang
                table = json.loads(profiles.read(folder / "layout.json"))["tableBytes"]
                font = (folder / "labels.bin").read_bytes()
                hd = (folder / "double.bin").read_bytes()
                runs = [int(n) for n in re.findall(r"(\d+)u", profiles.read(
                    folder / "labels.hlsli").split("labelRuns[")[1])]
                widths = [int(n) for n in re.findall(r"(\d+)u", profiles.read(
                    folder / "widths.hlsli").split("};")[0])]
                # The atlas assigns glyphs in order of first visible use.
                alphabet = list(dict.fromkeys("".join(names).replace(" ", "")))
                for i in (148, 149, 170, 171, 172):
                    self.assertEqual(widths[i], (15 << 8) | (6 + ((runs[i] >> 15) + 1) // 2))
                    pos, count = (runs[i] & 2047) * 16, (runs[i] >> 11 & 15) * 4
                    letters = [v & 511 for v in struct.unpack_from(f"<{count}I", font[:table], pos)
                               if v != 0xffffffff]
                    self.assertEqual("".join(alphabet[v] for v in letters), names[i].replace(" ", ""))
                    for v in letters:
                        self.assertTrue(any(font[table+v*132:table+(v+1)*132]))
                        self.assertTrue(any(hd[v*528:(v+1)*528]))

    def test_ko_map_lossless(self):
        folder = profiles.ASSETS / "koKR"
        table = json.loads(profiles.read(folder / "layout.json"))["tableBytes"]
        blob = (folder / "labels.bin").read_bytes()
        starts = blob[:table]
        letters = [a & 511 for a, in struct.iter_unpack("<I", starts) if a != 0xffffffff]
        count = max(letters) + 1
        packed, width, height = profiles.compact_ink(blob[table:], count, 22, 24)
        self.assertEqual((count, width, height), (219, 19, 20))
        new = unpack(packed)
        restored = bytearray(len(blob[table:]) * 4)
        for tile in range(count):
            for y in range(height):
                src = (tile * height + y) * width
                dst = (tile * 24 + y) * 22
                restored[dst:dst+width] = new[src:src+width]
        self.assertEqual(unpack(blob[table:]), restored)
        self.assertTrue(profiles.source("koKR", "Map")[1].endswith(starts + packed))

    def test_shared_inputs(self):
        common = release.common_files()
        self.assertEqual(len(common), 148)
        self.assertEqual(common["data/global/dataversionbuild.txt"], b"95039")
        self.assertFalse(any("automap" in key or "shaders/" in key for key in common))
        with ZipFile(release.FIXED / "lighting.zip") as archive:
            for path, digest in release.compute.FILTERS.values():
                self.assertEqual(release.sha256(archive.read(path)).hexdigest(), digest)
        for lang in profiles.LANGUAGES:
            widths = profiles.read(profiles.ASSETS / lang / "widths.hlsli")
            self.assertIn(portable.caption_hlsl(widths), release.compute.navigation(lang))

    def test_bin_caption_flags(self):
        for lang in profiles.LANGUAGES:
            nav = release.compute.navigation(lang)
            self.assertNotIn("captionSizes", nav)
            self.assertIn("uint f=WORKSPACE[16*viewID+8+i].w;", nav)
            self.assertIn("float halfW=reserveWidth(f);", nav)
            self.assertIn("float halfH=reserveHeight(f);", nav)
            self.assertIn("float2 extent=float2(reserveWidth(b.w),15.);", nav)
            self.assertNotIn("reserveWidth(id)", nav)
            widths = profiles.read(profiles.ASSETS / lang / "widths.hlsli")
            cells = [int(v) for v in re.findall(r"(\d+)u", widths.split("};")[0])]
            for key, offset in (("W", 0), ("H", 8)):
                body = nav.split(f"uint caption{key}[44]={{")[1].split("};")[0]
                words = [int(n) for n in re.findall(r"(\d+)u", body)]
                self.assertEqual(len(words), 44)
                for f in range(8 * 256):
                    if (f & 255) >= 176:
                        continue
                    actual = words[(f >> 2) & 63] >> ((f & 3) * 8) & 255
                    self.assertEqual(actual, (cells[f & 255] >> offset) & 255)
                if lang == "enUS" and key == "W":
                    ids = (43, 45, 65, 167)
                    self.assertEqual([words[i >> 2] >> (8 * (i & 3)) & 255 for i in ids],
                                     [51, 87, 87, 55])

    def test_map_only_stock_icons(self):
        prefix = "data/hd/global/ui/automap/"
        icons = {"units.sprite": (560, 36), "units.lowend.sprite": (288, 18)}
        self.assertNotIn("MapWalk", profiles.MODES)
        self.assertEqual(release.PRESETS, (*profiles.MODES, "MapWalk"))
        with TemporaryDirectory() as temp:
            work = Path(temp)
            # Only the package layout matters here. Supply stub compiled shaders.
            for name in release.SHARED:
                (work / name).touch()
            lang = work / "zhCN"
            (lang / "compute").mkdir(parents=True)
            for name in release.COMPUTE:
                (lang / "compute" / name).touch()
            for mode in release.PRESETS:
                with self.subTest(mode=mode):
                    (lang / mode).mkdir()
                    (lang / mode / release.UI_NAME).write_bytes(mode.encode())
                    if mode == release.WALK:
                        (lang / mode / release.COMPUTE[0]).write_bytes(b"walk")
                    files = release.files_for(work, lang.name, mode)
                    expected = {prefix + name for name in icons} if mode in ("Map", release.WALK) else set()
                    self.assertEqual({p for p in files if "/automap/" in p}, expected)
                    if mode == release.WALK:
                        normal = release.files_for(work, lang.name, "Map")
                        self.assertEqual(files.keys(), normal.keys())
                        self.assertEqual({k for k in files if files[k] != normal[k]}, {
                            release.SHADERS + release.COMPUTE[0], release.SHADERS + release.UI_NAME,
                        })
                    for path in expected:
                        name = Path(path).name
                        self.assertEqual(files[path], (profiles.ASSETS / "automap" / name).read_bytes())
                        self.assertEqual(struct.unpack_from("<II", files[path], 8), icons[name])

    def test_hud(self):
        self.assertEqual(release.hud("zhCN", "Map"), {})
        self.assertEqual(release.hud("zhCN", release.WALK), {})
        for mode in ("Full", "Head", "Feet"):
            hud = release.hud("zhCN", mode)
            height = 2160 if mode == "Full" else 1080
            self.assertEqual(len(hud), 5)
            self.assertEqual(json.loads(hud[release.OVERLAY])["children"][0]["fields"]["rect"]["y"],
                             -height // 2)
            for div, suffix in ((1, ""), (2, ".lowend")):
                data = hud[release.HUD + suffix + ".sprite"]
                self.assertEqual(struct.unpack_from("<II", data, 8), (6144 // div, height // div))
                self.assertEqual(len(data), 40 + (6144 // div) * (height // div) * 4)


if __name__ == "__main__":
    unittest.main()
