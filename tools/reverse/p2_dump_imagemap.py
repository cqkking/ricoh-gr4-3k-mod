import struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

with open("firmware/gr4_v121_payload.bin", "rb") as f:
    data = f.read()

BASE = 0x53000000
RTOS_OFF = 0x17d28
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)

def dis(va, sz):
    off = va - BASE + RTOS_OFF
    return list(md.disasm(data[off:off+sz], va))

# Find where ImageMapParameterSettingLiveViewKb636::InitializeImageMapParameter ends
insns = dis(0x538a9de8, 0xb00)
end_idx = len(insns)
for i, ins in enumerate(insns):
    if ins.mnemonic == 'ldm' and 'pc' in ins.op_str:
        end_idx = i + 1
        print(f"InitializeImageMapParameter ends at 0x{ins.address:08x} ({end_idx} insns)")
        break

# Simple symbolic tracker for r4 + offset writes (strh) and register values
# r4 = base 0; track registers holding (base, val)
regs = {'r0': ('base', 0)}
mem_writes = {} # offset -> (va, val)

def parse_imm(s):
    return int(s.lstrip('#'), 0)

for ins in insns[:end_idx]:
    m = ins.mnemonic
    parts = [p.strip() for p in ins.op_str.split(',')]
    if m in ('mov', 'movw') and len(parts) == 2:
        dst, src = parts
        if src.startswith('#'):
            regs[dst] = ('imm', parse_imm(src))
        elif src in regs:
            regs[dst] = regs[src]
        else:
            regs.pop(dst, None)
    elif m == 'add' and len(parts) == 3:
        dst, s1, s2 = parts
        if s1 in regs and s2.startswith('#'):
            k, v = regs[s1]
            regs[dst] = (k, v + parse_imm(s2))
        elif s1 in regs and s2 in regs and regs[s1][0] == 'base' and regs[s2][0] == 'imm':
            regs[dst] = ('base', regs[s1][1] + regs[s2][1])
        else:
            regs.pop(dst, None)
    elif m == 'strh' and len(parts) >= 2:
        val_r = parts[0]
        addr_s = ','.join(parts[1:]).strip()
        val = regs[val_r][1] if (val_r in regs and regs[val_r][0] == 'imm') else None
        # parse [reg, #imm] or [reg, reg2] or [reg]
        m1 = re.match(r'\[([a-z0-9]+),\s*#(0x[0-9a-f]+|\d+)\]', addr_s)
        m2 = re.match(r'\[([a-z0-9]+),\s*([a-z0-9]+)\]', addr_s)
        m3 = re.match(r'\[([a-z0-9]+)\]', addr_s)
        off = None
        if m1 and m1.group(1) in regs and regs[m1.group(1)][0] == 'base':
            off = regs[m1.group(1)][1] + parse_imm(m1.group(2))
        elif m2 and m2.group(1) in regs and regs[m2.group(1)][0] == 'base' and m2.group(2) in regs and regs[m2.group(2)][0] == 'imm':
            off = regs[m2.group(1)][1] + regs[m2.group(2)][1]
        elif m3 and m3.group(1) in regs and regs[m3.group(1)][0] == 'base':
            off = regs[m3.group(1)][1]
        if off is not None and val is not None:
            mem_writes[off] = (ins.address, val)

print(f"Captured {len(mem_writes)} strh writes into this (r4).")
# Find where 0x1280 (4736), 0x11f0 (4592), 0x840 (2112), 0x810 (2064) were written!
for target_val, label in [(0x1280, "4736 (Map12 total H)"), (0x11f0, "4592 (Map12 active H)"), (0xa18, "2584 (Map12 active V)"), (0xa20, "2592 (Map12 total V)"), (0x840, "2112 (Map2/3 total H)"), (0x810, "2064 (Map2/3 active H)"), (0x488, "1160 (Map2/3 active V)")]:
    hits = [(off, va) for off, (va, v) in sorted(mem_writes.items()) if v == target_val]
    print(f"  {label:24s}: " + ", ".join(f"[+0x{o:03x}]@0x{va:x}" for o, va in hits[:8]))
