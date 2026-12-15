from pathlib import Path
from struct import pack, unpack
from hashlib import sha256
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_R0

entry = 0x7F100000
asm = '''
    mov r0, #17
    add r0, r0, #25
stop:
    b stop
'''
code = bytes(Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(asm, entry)[0])
footer = pack('<4sIBB6x', b'SAPP', entry, 3, 0)
out = Path('SAPPTEST.BIN')
with out.open('xb') as f:
    f.write(code + footer)
image = out.read_bytes()
assert unpack('<4sIBB6x', image[-16:]) == (b'SAPP', entry, 3, 0)
assert image[:-16] == code and 0 < len(code) <= 4096
cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
cpu.mem_map(entry, 4096)
cpu.mem_write(entry, image[:-16])
cpu.emu_start(entry, entry + len(code), count=100)
value = cpu.reg_read(UC_ARM_REG_R0)
assert value == 42
print(out, len(image), value, sha256(image).hexdigest())
