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

def u32(va): return struct.unpack_from("<I", data, va - BASE + RTOS_OFF)[0]
def u16(va): return struct.unpack_from("<H", data, va - BASE + RTOS_OFF)[0]
def u8(va):  return data[va - BASE + RTOS_OFF]

print("=== 1. UpdateCisMode (0x53883e70..0x53883fd0) ===")
for ins in dis(0x53883e70, 0x160):
    print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")

print("\n=== 2. Check LiveViewSequencePlanner (v1.20 0x53661090 + 0x940 = 0x536619d0?) ===")
# Search for cmp r?, #0x12 near 0x53661000..0x53662500
for ins in dis(0x53661000, 0x1500):
    if ins.mnemonic == 'cmp' and '#0x12' in ins.op_str:
        print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")
