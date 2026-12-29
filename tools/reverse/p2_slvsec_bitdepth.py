import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

with open("firmware/gr4_v121_payload.bin", "rb") as f:
    data = f.read()

BASE = 0x53000000
RTOS_OFF = 0x17d28
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)

def dis(va, sz):
    off = va - BASE + RTOS_OFF
    return list(md.disasm(data[off:off+sz], va))

def find_movw_imm(imm_target):
    hits = []
    for off in range(RTOS_OFF, RTOS_OFF + 0x140ce00, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if (w & 0x0ff00000) == 0x03000000:
            imm = ((w >> 4) & 0xf000) | (w & 0xfff)
            if imm == imm_target:
                hits.append(BASE + off - RTOS_OFF)
    return hits

print("=== 1. Xrefs to SetupSlvsEcInput (0x5438c604 -> 0xc604) & EnableSelectCisBit (0x54004530 -> 0x4530) ===")
for lbl, imm in [("SetupSlvsEcInput", 0xc604), ("EnableSelectCisBit", 0x4530), ("TrainingSlvsEc", 0xe0f0)]:
    hits = find_movw_imm(imm)
    print(f"  {lbl:20s}: {[hex(x) for x in hits[:10]]}")

# Check around EnableSelectCisBit caller (probably inside 0x5388..0x538b)
for h in find_movw_imm(0x4530):
    if 0x53800000 <= h <= 0x53900000:
        print(f"\n--- Around EnableSelectCisBit @ 0x{h:08x} ---")
        for ins in dis(h - 0x40, 0x80):
            print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")

# Check around TrainingSlvsEc / SetupSlvsEcInput
for h in find_movw_imm(0xc604):
    if 0x53a00000 <= h <= 0x53e00000:
        print(f"\n--- Around SetupSlvsEcInput @ 0x{h:08x} ---")
        for ins in dis(h - 0x40, 0x80):
            print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")
        break
