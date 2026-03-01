#!/usr/bin/env python3
"""
Extract VRX200 DSL firmware from Fritz!Box firmware image.
Handles AVM's big-endian SquashFS with XZ compression.
"""
import struct, sys, hashlib, os, lzma

KNOWN_HASHES = {
    'ab8aeaf0894643356fa66a87304f388f43ee31e3': ('5.9.1.4.0.7-5.9.0.D.0.2', 908888, 'Annex B + Vectoring RELEASE'),
    '41375044e876fe971007c469a96b89a5937610d7': ('5.9.1.4.0.7-5.9.0.D.0.1', 927096, 'Annex A + Vectoring RELEASE'),
    '756553dcb16ffee8bc1a92f13ae1670d6db35a79': ('5.9.0.C.1.7-5.9.0.A.0.2', 905028, 'Annex B + Vectoring Pre-Release'),
    'd80506dd061c3915a65923a7d198df94ada3d745': ('5.9.0.C.1.7-5.9.0.A.0.1', 923280, 'Annex A + Vectoring Pre-Release'),
}

def parse_sqfs_superblock(data):
    """Parse SquashFS 4.0 big-endian superblock."""
    compressors = {1:'gzip', 2:'lzma', 3:'lzo', 4:'xz', 5:'lz4', 6:'zstd'}
    sb = {}
    sb['magic'] = struct.unpack('>I', data[0:4])[0]
    sb['inodes'] = struct.unpack('>I', data[4:8])[0]
    sb['mkfs_time'] = struct.unpack('>I', data[8:12])[0]
    sb['block_size'] = struct.unpack('>I', data[12:16])[0]
    sb['fragments'] = struct.unpack('>I', data[16:20])[0]
    sb['compressor'] = struct.unpack('>H', data[20:22])[0]
    sb['block_log'] = struct.unpack('>H', data[22:24])[0]
    sb['flags'] = struct.unpack('>H', data[24:26])[0]
    sb['no_ids'] = struct.unpack('>H', data[26:28])[0]
    sb['s_major'] = struct.unpack('>H', data[28:30])[0]
    sb['s_minor'] = struct.unpack('>H', data[30:32])[0]
    sb['root_inode'] = struct.unpack('>Q', data[32:40])[0]
    sb['bytes_used'] = struct.unpack('>Q', data[40:48])[0]
    sb['id_table_start'] = struct.unpack('>Q', data[48:56])[0]
    sb['inode_table_start'] = struct.unpack('>Q', data[64:72])[0]
    sb['dir_table_start'] = struct.unpack('>Q', data[72:80])[0]
    sb['frag_table_start'] = struct.unpack('>Q', data[80:88])[0]

    print("SquashFS Superblock:")
    print(f"  Inodes: {sb['inodes']}, Block size: {sb['block_size']}")
    print(f"  Compressor: {compressors.get(sb['compressor'], sb['compressor'])}")
    print(f"  Version: {sb['s_major']}.{sb['s_minor']}, Bytes used: {sb['bytes_used']}")
    print(f"  Inode table: 0x{sb['inode_table_start']:x}")
    print(f"  Dir table:   0x{sb['dir_table_start']:x}")
    print(f"  Frag table:  0x{sb['frag_table_start']:x}")
    return sb

def decompress_metablock(data, offset, endian='big'):
    """Decompress a SquashFS metadata block."""
    if endian == 'big':
        header = struct.unpack('>H', data[offset:offset+2])[0]
    else:
        header = struct.unpack('<H', data[offset:offset+2])[0]
    
    compressed = not (header & 0x8000)
    size = header & 0x7FFF
    block_data = data[offset+2:offset+2+size]
    
    if not compressed:
        return block_data, offset + 2 + size
    
    # Try XZ decompression with various settings
    for filters_args in [
        {'format': lzma.FORMAT_XZ},
        {'format': lzma.FORMAT_AUTO},
        {'format': lzma.FORMAT_RAW, 'filters': [{'id': lzma.FILTER_LZMA2, 'dict_size': 65536}]},
        {'format': lzma.FORMAT_RAW, 'filters': [{'id': lzma.FILTER_LZMA2, 'dict_size': 131072}]},
        {'format': lzma.FORMAT_RAW, 'filters': [{'id': lzma.FILTER_LZMA2, 'dict_size': 262144}]},
    ]:
        try:
            decompressed = lzma.decompress(block_data, **filters_args)
            return decompressed, offset + 2 + size
        except lzma.LZMAError:
            continue
    
    return None, offset + 2 + size

def decompress_data_block(data, offset, block_size, endian='big'):
    """Decompress a SquashFS data block. Returns (decompressed, next_offset)."""
    if endian == 'big':
        size_field = struct.unpack('>I', data[offset:offset+4])[0]
    else:
        size_field = struct.unpack('<I', data[offset:offset+4])[0]
    
    compressed = not (size_field & (1 << 24))
    size = size_field & 0x00FFFFFF
    
    if size == 0:
        return b'', offset + 4
    
    block_data = data[offset:offset+size]
    
    if not compressed:
        return block_data, offset + size
    
    for filters_args in [
        {'format': lzma.FORMAT_XZ},
        {'format': lzma.FORMAT_AUTO},
    ]:
        try:
            decompressed = lzma.decompress(block_data, **filters_args)
            return decompressed, offset + size
        except lzma.LZMAError:
            continue
    
    return None, offset + size

def find_xz_blocks_and_decompress(data, output_dir):
    """Find all XZ compressed blocks and decompress them."""
    xz_magic = b'\xfd7zXZ\x00'
    
    print("\nSearching for XZ compressed blocks...")
    os.makedirs(output_dir, exist_ok=True)
    
    all_decompressed = bytearray()
    offset = 0
    block_count = 0
    firmware_blocks = []
    
    while offset < len(data) - 6:
        idx = data.find(xz_magic, offset)
        if idx == -1:
            break
        
        # Find end of this XZ stream (look for next XZ magic or try sizes)
        next_xz = data.find(xz_magic, idx + 6)
        if next_xz == -1:
            next_xz = len(data)
        
        # Try decompressing the block
        block_data = data[idx:next_xz]
        try:
            decompressed = lzma.decompress(block_data)
            block_count += 1
            
            # Check for firmware-related content
            has_fw = False
            for pattern in [b'lib/firmware', b'dsl_fw', b'xcpe_', b'vr9', b'lantiq']:
                if pattern in decompressed:
                    has_fw = True
                    break
            
            if has_fw:
                print(f"  Block at 0x{idx:08x}: {len(decompressed)} bytes (firmware-related!)")
                firmware_blocks.append(decompressed)
                fn = os.path.join(output_dir, f'fw_block_{block_count:04d}.bin')
                with open(fn, 'wb') as f:
                    f.write(decompressed)
            
            # Check SHA1
            sha1 = hashlib.sha1(decompressed).hexdigest()
            if sha1 in KNOWN_HASHES:
                ver, size, desc = KNOWN_HASHES[sha1]
                print(f"\n  *** FOUND DSL FIRMWARE ***")
                print(f"  Version: {ver} ({desc})")
                fn = os.path.join(output_dir, 'vr9_dsl_fw.bin')
                with open(fn, 'wb') as f:
                    f.write(decompressed)
                return decompressed
            
            all_decompressed.extend(decompressed)
            
        except lzma.LZMAError:
            pass
        
        offset = idx + 6
    
    print(f"  Decompressed {block_count} XZ blocks, total {len(all_decompressed)} bytes")
    
    # Search in concatenated decompressed data
    if all_decompressed:
        print("\nSearching concatenated decompressed data for firmware...")
        reassembled = bytes(all_decompressed)
        
        for pattern in [b'lib/firmware/', b'/lib/firmware/vr9', b'xcpe_', b'dsl']:
            idx = reassembled.find(pattern)
            if idx >= 0:
                ctx = reassembled[max(0,idx-20):idx+60]
                ctx_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in ctx)
                print(f"  Found '{pattern.decode()}' at 0x{idx:x}: {ctx_str}")
        
        # Check all offsets for known firmware
        known_sizes = set(v[1] for v in KNOWN_HASHES.values())
        for off in range(0, len(reassembled) - min(known_sizes), 1):
            for sz in known_sizes:
                if off + sz > len(reassembled):
                    continue
                sha1 = hashlib.sha1(reassembled[off:off+sz]).hexdigest()
                if sha1 in KNOWN_HASHES:
                    ver, size, desc = KNOWN_HASHES[sha1]
                    print(f"\n  *** FOUND DSL FIRMWARE at offset 0x{off:x} ***")
                    print(f"  Version: {ver} ({desc})")
                    fn = os.path.join(output_dir, 'vr9_dsl_fw.bin')
                    with open(fn, 'wb') as f:
                        f.write(reassembled[off:off+sz])
                    return reassembled[off:off+sz]
            if off % (1024*1024) == 0 and off > 0:
                sys.stdout.write(f"  Scanned {off//1024//1024}MB...\r")
                sys.stdout.flush()
        
        # Save for manual review
        fn = os.path.join(output_dir, 'all_decompressed.bin')
        with open(fn, 'wb') as f:
            f.write(reassembled)
        print(f"\n  Saved all decompressed data ({len(reassembled)} bytes) to {fn}")
    
    return firmware_blocks if firmware_blocks else None


def main():
    image_path = sys.argv[1] if len(sys.argv) > 1 else 'var/tmp/filesystem.image'
    output_dir = sys.argv[2] if len(sys.argv) > 2 else 'extracted'
    
    print(f"=== Fritz!Box DSL Firmware Extractor ===")
    with open(image_path, 'rb') as f:
        data = f.read()
    print(f"Image: {image_path} ({len(data)} bytes)")
    
    # Parse superblock
    sb = parse_sqfs_superblock(data)
    
    # Extract via XZ blocks
    result = find_xz_blocks_and_decompress(data, output_dir)
    
    if result and not isinstance(result, list):
        print("\n=== SUCCESS: Firmware extracted! ===")
    else:
        print("\n=== Could not auto-extract. Try freetz-ng tools. ===")

if __name__ == '__main__':
    main()
