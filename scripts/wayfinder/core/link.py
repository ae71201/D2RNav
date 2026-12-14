"""Preserve the original x/y light bins in layer z=0 of the wider dispatch."""
import re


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


def fuse_native(module,native):
    """Call the translated native binning function before navigation, retaining the original bindings."""
    module=module.replace('\r\n','\n');native=native.replace('\r\n','\n')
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
