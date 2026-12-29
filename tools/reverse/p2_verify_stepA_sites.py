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

print("=== 1. IsDebug4KMovie (0x538AE1A8) ===")
for ins in dis(0x538AE1A8, 0x18):
    print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")

print("\n=== 2. Kind-5 Phase Buffer (0x536509B0..0x536509D8) ===")
for ins in dis(0x536509B0, 0x28):
    print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")

print("\n=== 3. GetPixelPitchSizeH (0x538AABC8) & V (0x538AAC98) case 0x12 ===")
tgt_h12 = u32(0x538aabe4 + 0x12 * 4)
tgt_v12 = u32(0x538aacb4 + 0x12 * 4)
print(f"  PitchH case 0x12 -> 0x{tgt_h12:08x}:")
for ins in dis(tgt_h12, 0x18):
    print(f"    0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")
print(f"  PitchV case 0x12 -> 0x{tgt_v12:08x}:")
for ins in dis(tgt_v12, 0x18):
    print(f"    0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")

print("\n=== 4. Check where [r4, #0x42] or SLVS-EC bit-depth is set in ImageMapParameterSettingLiveView (0x538a6b00..0x538a7210) ===")
for ins in dis(0x538a6b00, 0x720):
    if '#0x42]' in ins.op_str:
        print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")

print("\n=== 5. Check Map 0x12 exact instructions in InitializeImageMapParameter (0x538a9f90..0x538aa0a8 & 0x538aa560..0x538aa628) ===")
for va in [0x538a9f98, 0x538aa078, 0x538aa080, 0x538aa0a0, 0x538aa570, 0x538aa5d4, 0x538aa5dc, 0x538aa5ec, 0x538aa5fc, 0x538aa614]:
    ins = dis(va, 4)[0]
    print(f"  0x{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}")
