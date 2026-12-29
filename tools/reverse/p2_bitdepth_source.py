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

print("=== 1. Find all writes to [fp, #-0x38] in 0x538a6900..0x538a7200 ===")
for ins in dis(0x538a6900, 0x900):
    if '-0x38]' in ins.op_str:
        print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")
        if ins.mnemonic.startswith('str'):
            for pre in dis(ins.address - 0x20, 0x24):
                print(f"    pre 0x{pre.address:08x}: {pre.mnemonic:8s} {pre.op_str}")

print("\n=== 2. Check SetupSlvsEcInput 0x53a88fac..0x53a88ff4 & 0x53a89484 (what values 1, 4, 6 mean) ===")
for ins in dis(0x53a88fa8, 0x50):
    print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")
print("--- 0x53a89484 ---")
for ins in dis(0x53a89484, 0x20):
    print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")
