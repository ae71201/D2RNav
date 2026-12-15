"""Preserve the original x/y light bins in layer z=0 of the wider dispatch."""
import re
import struct


def extended_product(module):
    """Lower the isolated high-half helper to DXIL UMul without i64 arithmetic."""
    pattern = r'define internal fastcc i32 (@"[^"\n]*hiProduct[^"\n]*")\(i32 %[\w.]+, i32 %[\w.]+\)[^\n]*\{.*?^\}'
    match = re.search(pattern, module, flags=re.M|re.S)
    if not match:
        raise ValueError("DXC did not preserve the high product helper")
    symbol = match[1]
    module = module[:match.start()] + module[match.end():]
    call = r'^  (%[\w.]+) = (?:tail )?call fastcc i32 '+re.escape(symbol)+r'\(i32 ([^,\n]+), i32 ([^\n)]+)\)[^\n]*$'

    def lower(m):
        pair = '%product.'+m[1][1:]
        return (f'  {pair} = call %dx.types.twoi32 @dx.op.binaryWithTwoOuts.i32(i32 42, i32 {m[2]}, i32 {m[3]})\n'
                f'  {m[1]} = extractvalue %dx.types.twoi32 {pair}, 0')

    module, count = re.subn(call, lower, module, flags=re.M)
    if count == 0 or symbol in module or module.count("define void @main() {") != 1:
        raise ValueError("Unexpected call sites for high product")
    main = 'define void @main() {'
    decl = ('%dx.types.twoi32 = type { i32, i32 }\n'
            'declare %dx.types.twoi32 @dx.op.binaryWithTwoOuts.i32(i32, i32, i32) nounwind readnone\n')
    return module.replace(main, decl + main)


def scalar_light_planes(native):
    """Select the known components of the two plane arrays without a per-thread stack."""
    for array, rows, columns in (("%dx.v32.x01", 5, 2), ("%dx.v32.x12", 6, 3)):
        size = rows * 4
        decl = f"  {array} = alloca [{size} x i32], align 4"
        if native.count(decl) != 1:
            raise ValueError("Unexpected native stack array")
        native = native.replace(decl, "")
        ptr = rf"^  (%\d+) = getelementptr \[{size} x i32\], \[{size} x i32\]\* {re.escape(array)}, i32 0, i32 (\d+|%\d+)$"
        values = {}
        loads = []
        for match in list(re.finditer(ptr, native, re.M)):
            slot, index = match.groups()
            if index.startswith("%"):
                loads.append((match[0], slot, index))
                continue
            store = re.search(rf"^  store i32 (\S+), i32\* {slot}, align 4$", native, re.M)
            if not store or int(index) in values:
                raise ValueError("Unexpected native plane store")
            values[int(index)] = store[1]
            # Preserve LLVM unnamed SSA numbering. The unused add has no effects.
            native = native.replace(match[0] + "\n", f"  {slot} = add i32 0, 0\n").replace(store[0], "")
        if len(values) != rows * columns or len(loads) != columns:
            raise ValueError("Unexpected native plane dimensions")
        for line, slot, index in loads:
            offset = re.search(rf"^  {index} = add i32 (%\d+), (\d+)$", native, re.M)
            load = re.search(rf"^  (%\d+) = load i32, i32\* {slot}, align 4$", native, re.M)
            if not offset:
                raise ValueError("Unexpected plane index")
            col = int(offset[2])
            if not 0 <= col < columns or not load:
                raise ValueError("Unexpected plane read")
            code = []
            previous = values[col]
            for i in range(1, rows):
                cond = slot if i == 1 else f"%plane.test.{slot[1:]}.{i}"
                dest = load[1] if i + 1 == rows else f"%plane.value.{slot[1:]}.{i}"
                code.append(f"  {cond} = icmp eq i32 {index}, {4 * i + col}")
                code.append(f"  {dest} = select i1 {cond}, i32 {values[4 * i + col]}, i32 {previous}")
                previous = dest
            native = native.replace(line + "\n" + load[0], "\n".join(code))
        if array in native:
            raise ValueError("Unconverted native plane access")
    return native


def skip_marker_runs(native, width=4):
    """Skip only private radii, retaining the real lights of each mixed batch.
    The original branch still handles all real lights. Both the light index
    and the packed buffer offset advance so later light lists retain their base.
    """
    if not 2 <= width <= 31:
        raise ValueError("Marker batch width must be a value in 2..31")

    def bits(x):
        return struct.unpack("<I", struct.pack("<f", x))[0]

    # These IDs are from the hash-checked HD13 native.ll. Keep both list
    # cursors in sync when skipping positions, including the end of list 1.
    for loop, tag, stride, limit, cursor, offset, test, inc, advance, prev in [
        (3, 5, 3, 812, 1, 820, 869, 987, 821, 6),
        (5, 10, 4, 1209, 3, 1217, 1266, 1384, 1218, 11),
    ]:
        prefix = f"nav{loop}"
        idx = f"%dx.v32.r19.{cursor}"
        then = f"if{tag}.then"
        end = f"if{tag}.end"
        check = f"  br i1 %{test}, label %{then}, label %{end}"
        if native.count(check) != 1:
            raise ValueError("Unexpected private light filter")
        rows = [
            f"  br i1 %{test}, label %{then}, label %{prefix}.marker",
            "",
            prefix + ".marker:",
            f"  %{prefix}.remain = sub i32 %{limit}, {idx}",
            f"  %{prefix}.can = icmp uge i32 %{prefix}.remain, {width}",
            f"  br i1 %{prefix}.can, label %{prefix}.scan, label %{prefix}.skip",
            "",
            prefix + ".scan:",
        ]
        for j in range(1, width):
            v = f"%{prefix}.{j}"
            rows.extend(
                [
                    f"  {v}.offset = add i32 %{offset}, {j * stride}",
                    f"  {v}.data = call %dx.types.ResRet.f32 @dx.op.bufferLoad.f32(i32 68, %dx.types.Handle %1, i32 {v}.offset, i32 undef)",
                    f"  {v}.radius = extractvalue %dx.types.ResRet.f32 {v}.data, 3",
                ]
            )
        for j in range(1, width):
            v = f"%{prefix}.{j}"
            # Match exactly the finite binary32 radii in the native filter.
            rows.append(f"  {v}.bits = call i32 @dx.op.bitcastF32toI32(i32 127, float {v}.radius)")
            for label, lo, hi in [
                ("rank", 128, 152),
                ("floor", 288, 322),
                ("fixed", 175, 176),
                ("anchor", 224, 228),
                ("actor", 47, 48),
            ]:
                # A unit increment is one fixed bit within each exponent
                # range. Clear only those unit bits needed to encode hi-lo.
                # The range check excludes surplus codes on non-power-of-two spans.
                unit = bits(lo + 1.625) - bits(lo + 0.625)
                clear_mask = 0xFFFFFFFF ^ (((1 << (hi - lo).bit_length()) - 1) * unit)
                rows.extend(
                    [
                        f"  {v}.{label}.idx = sub i32 {v}.bits, {bits(lo + 0.625)}",
                        f"  {v}.{label}.match = and i32 {v}.{label}.idx, {clear_mask}",
                        f"  {v}.{label}.frac = icmp eq i32 {v}.{label}.match, 0",
                    ]
                )
                mask = f"{v}.{label}.frac"
                if (hi - lo + 1) & (hi - lo):
                    rows.extend(
                        [
                            f"  {v}.{label}.range = icmp ule i32 {v}.{label}.idx, {bits(hi + 0.625) - bits(lo + 0.625)}",
                            f"  {v}.{label}.ok = and i1 {v}.{label}.range, {mask}",
                        ]
                    )
                    mask = f"{v}.{label}.ok"
                if label == "rank":
                    valid = mask
                else:
                    rows.append(f"  {v}.{label}.merged = or i1 {valid}, {mask}")
                    valid = f"{v}.{label}.merged"
            # Bit j-1 describes light j after the current one. Clear only
            # proven marker bits. All untested high bits remain set.
            rows.append(f"  {v}.bit = select i1 {valid}, i32 0, i32 {1 << (j - 1)}")
            prior = str(-(1 << (width - 1))) if j == 1 else f"%{prefix}.{j - 1}.keep"
            rows.append(f"  {v}.keep = or i32 {prior}, {v}.bit")
        rows.extend(
            [
                f"  br label %{prefix}.skip",
                "",
                prefix + ".skip:",
                f"  %{prefix}.hop = phi i32 [ -1, %{prefix}.marker ], [ %{prefix}.{width - 1}.keep, %{prefix}.scan ]",
                f"  br label %{end}",
            ]
        )
        # Carry the remaining test results across ordinary lights. The
        # sign bit is always one. FirstbitLo stops at the first untested
        # or real light and AShr fills any vacated positions with ones.
        entry = 0 if loop == 3 else 4
        phi = f"  {idx} = phi i32"
        if native.count(phi) != 1:
            raise ValueError("Unexpected native light loop")
        native = native.replace(
            phi,
            f"  %{prefix}.carry = phi i32 [ -1, %loop{entry}.end ], [ %{prefix}.rest, %{end} ]\n" + phi,
        )
        native = native.replace(check, "\n".join(rows))
        old = f", %loop{loop}.breakc0 ]\n  %{inc} = add i32 {idx}, 1\n  %{inc + 1} = call float @dx.op.bitcastI32toF32(i32 126, i32 %{advance})"
        if native.count(old) != 1:
            raise ValueError("Unexpected light list cursor")
        native = native.replace(
            old,
            f""", %{prefix}.skip ]
  %{prefix}.mask = phi i32 [ %{prefix}.carry, %if{prev}.end ], [ %{prefix}.hop, %{prefix}.skip ]
  %{prefix}.zeros = call i32 @dx.op.unaryBits.i32(i32 32, i32 %{prefix}.mask)
  %{prefix}.delta = add i32 %{prefix}.zeros, 1
  %{prefix}.rest = ashr i32 %{prefix}.mask, %{prefix}.delta
  %{inc} = add i32 {idx}, %{prefix}.delta
  %{prefix}.words = mul i32 %{prefix}.delta, {stride}
  %{prefix}.next = add i32 %{offset - 1}, %{prefix}.words
  %{inc + 1} = call float @dx.op.bitcastI32toF32(i32 126, i32 %{prefix}.next)""",
        )
    return native


def fuse_native(module,native):
    """Call the translated native binning function before navigation, retaining the original bindings."""
    module=module.replace('\r\n','\n');native=native.replace('\r\n','\n')
    # A four-light window covers short mixed lists and both light strides.
    native = skip_marker_runs(scalar_light_planes(native))
    block=re.search(r'define void @main\(\) \{(.*?)^\}',native,re.M|re.S).group(1)
    block=re.sub(r', ![\w.]+ !\d+','',block)
    # Converter range IDs follow register order. The compiled guide may enumerate SRVs differently.
    rows=re.findall(r'call %dx.types.Handle @dx.op.createHandle\(i32 57, i8 (\d), i32 (\d+), i32 (\d+), i1 false\)',module)
    mapping={(c,bind):rid for c,rid,bind in rows}
    hpat=r'(@dx.op.createHandle\(i32 57, i8 )(\d)(, i32 )(\d+)(, i32 )(\d+)(, i1 false\))'
    block=re.sub(hpat,lambda m:m[1]+m[2]+m[3]+mapping[m[2],m[6]]+m[5]+m[6]+m[7],block)
    defs={m[1] for m in re.finditer(r'^(%[\w.]+) = type',module,re.M)}
    types=[s for s in native.splitlines() if s.startswith('%dx.types.') and ' = type ' in s
           and s.partition(' =')[0] not in defs and s.partition(' =')[0] in block]
    # Never import unused declarations from the converter.
    decl=[]
    for line in native.splitlines():
        if not line.startswith('declare '):continue
        name=re.search(r'(@[\w.]+)\(',line)[1]
        if name+'(' not in block or re.search(r'^declare [^\n]*'+re.escape(name)+r'\(',module,re.M):continue
        attr=re.search(r' #(\d+)$',line)
        if attr:
            native_attr=re.search(r'^attributes #'+attr[1]+r' = (\{.*?\})$',native,re.M)[1]
            same=re.search(r'^attributes #(\d+) = '+re.escape(native_attr)+r'$',module,re.M)
            if same:line=line[:attr.start()]+' #'+same[1]
            else:line=line[:attr.start()]+' '+native_attr.strip('{} ')
        decl.append(line)
    body='\n'.join(types+decl)+'\ndefine internal void @engineLighting() {\n'+block+'\n}\n'
    body+='''\ndefine internal void @runLightingOnce() {
  %z = call i32 @dx.op.threadId.i32(i32 93, i32 2)
  %first = icmp eq i32 %z, 0
  br i1 %first, label %run, label %done
run:
  call void @engineLighting()
  br label %done
done:
  ret void
}
'''
    module=module.replace('define void @main() {',body+'\ndefine void @main() {\n  call void @runLightingOnce()')
    return module
