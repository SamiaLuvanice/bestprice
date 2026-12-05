import sys, zlib, struct, os
def png(path, w, h, noise=True):
    raw = b''.join(b'\x00' + (os.urandom(w*3) if noise else b'\x80'*(w*3)) for _ in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t+d) & 0xffffffff)
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(data)
    print(path, len(data))
png(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4] == 'noise')
