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

insns = dis(0x538a9de8, 0xb00)
end_idx = len(insns)

regs = {'r0': ('base', 0)}
mem = {} # off -> (va, val)
def parse_imm(s): return int(s.lstrip('#'), 0)

for ins in insns[:end_idx]:
    m = ins.mnemonic
    parts = [p.strip() for p in ins.op_str.split(',')]
    if m in ('mov', 'movw') and len(parts) == 2:
        dst, src = parts
        if src.startswith('#'): regs[dst] = ('imm', parse_imm(src))
        elif src in regs: regs[dst] = regs[src]
        else: regs.pop(dst, None)
    elif m == 'add' and len(parts) == 3:
        dst, s1, s2 = parts
        if s1 in regs and s2.startswith('#'):
            regs[dst] = (regs[s1][0], regs[s1][1] + parse_imm(s2))
        elif s1 in regs and s2 in regs and regs[s1][0] == 'base' and regs[s2][0] == 'imm':
            regs[dst] = ('base', regs[s1][1] + regs[s2][1])
        else:
            regs.pop(dst, None)
    elif m == 'strh' and len(parts) >= 2:
        val_r = parts[0]
        addr_s = ','.join(parts[1:]).strip()
        val = regs[val_r][1] if (val_r in regs and regs[val_r][0] == 'imm') else None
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
            mem[off] = (ins.address, val)

print("=== Struct A (0x14 bytes/map, base 0x58): Map 0x02, 0x03, 0x0A, 0x12 ===")
maps_a = [("Map02(3x3 3:2)", 0x80), ("Map03(3x3 16:9)", 0x94), ("Map0A(1x1 Full)", 0x120), ("Map12(1x1 4K)", 0x1c0)]
print(f"{'off':>5s} | " + " | ".join(f"{n:16s}" for n, _ in maps_a))
print("-" * 80)
for foff in range(0, 0x14, 2):
    row = []
    for _, b in maps_a:
        if (b + foff) in mem:
            va, v = mem[b + foff]
            row.append(f"{v:4d}(0x{v:04x})")
        else:
            row.append("     ----     ")
    print(f"+0x{foff:02x} | " + " | ".join(f"{c:16s}" for c in row))

print("\n=== Struct B (0x26 bytes/map, Map02=0x4f8, Map03=0x51e, Map12=0x734?) ===")
# Verify Map12 Struct B base: 0x74c has 4736 (0x1280) at +0x18 -> base = 0x74c - 0x18 = 0x734!
# Map02 has 2112 (0x840) at 0x4f8 -> wait 0x4f8 is +0x00 or +0x18? Let's check 0x4f8 - 0x18 = 0x4e0!
maps_b = [("Map02(@0x4e0)", 0x4e0), ("Map03(@0x506)", 0x506), ("Map12(@0x734)", 0x734)]
print(f"{'off':>5s} | " + " | ".join(f"{n:22s}" for n, _ in maps_b))
print("-" * 80)
for foff in range(0, 0x26, 2):
    row = []
    for _, b in maps_b:
        if (b + foff) in mem:
            va, v = mem[b + foff]
            row.append(f"{v:4d}(0x{v:04x})@{va&0xffff:04x}")
        else:
            row.append("       ----       ")
    print(f"+0x{foff:02x} | " + " | ".join(f"{c:22s}" for c in row))
