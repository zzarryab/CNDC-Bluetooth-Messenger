import struct
import time

CHUNK_SIZE = 4096  # 4KB chunks for optimal Bluetooth payload stability

def encode_text(message: str) -> bytes:
    msg_bytes = message.encode('utf-8')
    timestamp = int(time.time())
    length = len(msg_bytes)
    # Header 0x01, Big-Endian: Timestamp (I), Message Length (I)
    header = struct.pack(">BII", 0x01, timestamp, length)
    return header + msg_bytes

def encode_file_start(filename: str, filesize: int) -> bytes:
    name_bytes = filename.encode('utf-8')
    name_len = len(name_bytes)
    # Header 0x02, Big-Endian: Total Filesize (I), Name Length (I)
    header = struct.pack(">BII", 0x02, filesize, name_len)
    return header + name_bytes

def encode_file_chunk(chunk_index: int, total_chunks: int, data: bytes) -> bytes:
    data_len = len(data)
    # Header 0x03, Big-Endian: Index (I), Total Chunks (I), Chunk Data Length (I)
    header = struct.pack(">BIII", 0x03, chunk_index, total_chunks, data_len)
    return header + data

def decode_packet(packet_bytes: bytes) -> dict:
    packet_type = packet_bytes[0]
    
    if packet_type == 0x01:
        ts, length = struct.unpack(">II", packet_bytes[1:9])
        msg = packet_bytes[9:9+length].decode('utf-8')
        return {"type": "text", "timestamp": ts, "message": msg}
        
    elif packet_type == 0x02:
        filesize, name_len = struct.unpack(">II", packet_bytes[1:9])
        filename = packet_bytes[9:9+name_len].decode('utf-8')
        return {"type": "file_start", "filesize": filesize, "filename": filename}
        
    elif packet_type == 0x03:
        c_idx, c_tot, d_len = struct.unpack(">III", packet_bytes[1:13])
        data = packet_bytes[13:13+d_len]
        return {"type": "file_chunk", "chunk_index": c_idx, "total_chunks": c_tot, "data": data}
        
    return {"type": "unknown"}