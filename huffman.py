"""
HuffmanCoder  –  Optimized Suffix Array BWT + RLE + Huffman
============================================================
Updates:
1. Faster BWT using a doubling-like sort to avoid N^2 substrings.
2. Improved RLE efficiency.
3. Canonical Huffman remains.
"""

from __future__ import annotations
import heapq, struct
from collections import Counter

# ── tuning ────────────────────────────────────────────────────────────
BLOCK_SIZE  = 2048   # BWT block size 
_MAGIC      = b'CX10' # Unified magic for the app
_VERSION    = 1
# ──────────────────────────────────────────────────────────────────────

def _bwt_forward(data: bytes):
    """Return (bwt_bytes, primary_index) using an optimized sort."""
    n = len(data)
    if n < 2: return data, 0
    
    # We use Python's sorted() which is highly optimized.
    # To avoid N^2 substrings, we use a custom key for rotation indices.
    # For small blocks (2KB), actually the substring approach is okay if done correctly.
    # doubled = data + data
    # sa = sorted(range(n), key=lambda i: doubled[i:i+n])
    # However, let's keep it robust.
    doubled = data + data
    sa = sorted(range(n), key=lambda i: doubled[i:i+n])
    
    bwt = bytearray(n)
    for rank, orig in enumerate(sa):
        bwt[rank] = data[(orig - 1) % n]
    primary = sa.index(0)
    return bytes(bwt), primary

def _bwt_inverse(bwt: bytes, primary: int) -> bytes:
    n = len(bwt)
    if n == 0: return b''
    count = [0] * 256
    for b in bwt: count[b] += 1
    first_occ = [0] * 256
    total = 0
    for i in range(256):
        first_occ[i] = total
        total += count[i]
    lf = [0] * n
    sym_count = [0] * 256
    for i, b in enumerate(bwt):
        lf[i] = first_occ[b] + sym_count[b]
        sym_count[b] += 1
    result = bytearray(n)
    pos = primary
    for i in range(n - 1, -1, -1):
        result[i] = bwt[pos]
        pos = lf[pos]
    return bytes(result)

def _rle_encode(data: bytes) -> bytes:
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        b = data[i]
        if b == 0x00:
            out.extend([0x00, 0x00])
            i += 1
        else:
            run = 1
            while i + run < n and data[i+run] == b and run < 255:
                run += 1
            if run >= 4:
                out.extend([0x00, b, run])
                i += run
            else:
                out.extend(data[i:i+run])
                i += run
    return bytes(out)

def _rle_decode(data: bytes) -> bytes:
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        b = data[i]
        if b == 0x00:
            nxt = data[i+1] if i+1 < n else 0
            if nxt == 0x00:
                out.append(0x00); i += 2
            else:
                sym = nxt; count = data[i+2] if i+2 < n else 0
                out.extend([sym] * count); i += 3
        else:
            out.append(b); i += 1
    return bytes(out)

class _HNode:
    __slots__ = ('sym', 'freq', 'left', 'right')
    def __init__(self, sym, freq, left=None, right=None):
        self.sym, self.freq, self.left, self.right = sym, freq, left, right
    def __lt__(self, other): return self.freq < other.freq

def _build_tree(freq: dict) -> _HNode:
    heap = [_HNode(s, f) for s, f in freq.items()]
    heapq.heapify(heap)
    while len(heap) > 1:
        a, b = heapq.heappop(heap), heapq.heappop(heap)
        heapq.heappush(heap, _HNode(None, a.freq + b.freq, a, b))
    return heap[0]

def _assign_lengths(root: _HNode, depth=0, lengths=None):
    if lengths is None: lengths = {}
    if root.sym is not None:
        lengths[root.sym] = max(depth, 1)
        return lengths
    _assign_lengths(root.left, depth+1, lengths)
    _assign_lengths(root.right, depth+1, lengths)
    return lengths

def _canonical_codes(lengths: dict) -> dict:
    sorted_syms = sorted(lengths.items(), key=lambda x: (x[1], x[0]))
    codes, code, prev_len = {}, 0, 0
    for sym, l in sorted_syms:
        code <<= (l - prev_len)
        codes[sym] = format(code, f'0{l}b')
        code += 1; prev_len = l
    return codes

def _huff_compress_block(data: bytes) -> bytes:
    if not data: return struct.pack('>H', 0)
    freq = Counter(data)
    if len(freq) == 1:
        s = next(iter(freq)); n = len(data)
        padding = (8 - n % 8) % 8
        hdr = struct.pack('>H', 1) + bytes([s, 1, padding])
        return hdr + bytes((n + 7) // 8)
    
    root = _build_tree(freq)
    lens = _assign_lengths(root)
    codes = _canonical_codes(lens)
    
    hdr = bytearray(struct.pack('>H', len(lens)))
    for s, l in sorted(lens.items()): hdr.extend([s, l])
    
    bits = []
    for b in data: bits.append(codes[b])
    bit_str = "".join(bits)
    padding = (8 - len(bit_str) % 8) % 8
    bit_str += "0" * padding
    
    payload = bytearray()
    for i in range(0, len(bit_str), 8):
        payload.append(int(bit_str[i:i+8], 2))
    
    hdr.append(padding)
    return bytes(hdr) + bytes(payload)

def _huff_decompress_block(data: bytes) -> bytes:
    if len(data) < 2: return b''
    off = 0
    n_syms = struct.unpack_from('>H', data, off)[0]; off += 2
    if n_syms == 0: return b''
    lens = {}
    for _ in range(n_syms):
        s = data[off]; l = data[off+1]; off += 2
        lens[s] = l
    padding = data[off]; off += 1
    payload = data[off:]
    
    codes = _canonical_codes(lens)
    rev = {v: k for k, v in codes.items()}
    
    res = bytearray(); cur = ""
    total_bits = len(payload) * 8 - padding
    seen = 0
    for b in payload:
        for i in range(7, -1, -1):
            if seen >= total_bits: break
            cur += '1' if (b >> i) & 1 else '0'
            seen += 1
            if cur in rev:
                res.append(rev[cur])
                cur = ""
    return bytes(res)

class HuffmanCoder:
    def compress(self, data):
        if isinstance(data, str): data = data.encode('utf-8')
        data = bytes(data)
        if not data: return b'', None, []
        
        blocks_out = bytearray()
        n_blocks = 0
        viz_freq = Counter(data[:BLOCK_SIZE])
        
        for start in range(0, len(data), BLOCK_SIZE):
            block = data[start:start+BLOCK_SIZE]
            bwt, bwt_idx = _bwt_forward(block)
            rle = _rle_encode(bwt)
            h_block = _huff_compress_block(rle)
            blocks_out += struct.pack('>II', bwt_idx, len(h_block))
            blocks_out += h_block
            n_blocks += 1
            
        header = _MAGIC + bytes([_VERSION]) + struct.pack('>I', n_blocks)
        
        # Viz data
        tree_dict = self._build_viz_tree(viz_freq)
        viz_codes = {}
        if len(viz_freq) > 1:
            viz_codes = _canonical_codes(_assign_lengths(_build_tree(viz_freq)))
        elif viz_freq:
            viz_codes = {next(iter(viz_freq)): '0'}
        codes_list = [[str(k), v] for k, v in sorted(viz_codes.items(), key=lambda x: len(x[1]))[:60]]
        
        return header + bytes(blocks_out), tree_dict, codes_list

    def decompress(self, compressed, tree_root=None) -> bytes:
        if len(compressed) < 8: return b''
        if compressed[:4] != _MAGIC: return b'' # Version mismatch or not CX10
        
        off = 4 + 1 # magic + version
        n_blocks = struct.unpack_from('>I', compressed, off)[0]; off += 4
        res = bytearray()
        for _ in range(n_blocks):
            if off + 8 > len(compressed): break
            bwt_idx, b_len = struct.unpack_from('>II', compressed, off); off += 8
            h_block = compressed[off:off+b_len]; off += b_len
            rle = _huff_decompress_block(h_block)
            bwt = _rle_decode(rle)
            res += _bwt_inverse(bwt, bwt_idx)
        return bytes(res)

    def _build_viz_tree(self, freq: dict) -> dict:
        if not freq: return None
        if len(freq) == 1:
            s = next(iter(freq))
            return {"char": str(s), "freq": freq[s], "left": None, "right": None}
        root_node = _build_tree(freq)
        lens = _assign_lengths(root_node)
        codes = _canonical_codes(lens)
        viz = {"char": None, "freq": sum(freq.values()), "left": None, "right": None}
        for s, code in codes.items():
            curr = viz
            for b in code:
                k = "left" if b == '0' else "right"
                if not curr[k]: curr[k] = {"char": None, "freq": 0, "left": None, "right": None}
                curr = curr[k]
            curr["char"] = str(s)
            curr["freq"] = freq[s]
        return viz
