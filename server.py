import socket
import threading
import struct
import os
import time
from protocol import decode_packet, encode_text, encode_file_start, encode_file_chunk, CHUNK_SIZE

def run_server():
    # Use native Bluetooth AF_BLUETOOTH with RFCOMM protocol profile
    server_sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    
    # Port 4 or 9 bypasses the reserved Windows WinError 10013 permissions restriction
    port = 4 
    try:
        server_sock.bind(("", port))
        server_sock.listen(1)
        print("=========================================")
        print(f" BLUETOOTH RFCOMM SERVER ACTIVE (PORT {port})")
        print("=========================================")
        print("Status: Waiting for phone to pair and connect...")
    except Exception as e:
        print(f"Bluetooth Binding Failed: {e}")
        return

    try:
        client_sock, client_info = server_sock.accept()
        print(f"✓ Connected over Bluetooth to device: {client_info}")
    except Exception as e:
        print(f"Connection error: {e}")
        return

    def receive_handler():
        received_chunks = {}
        file_meta = {}
        while True:
            try:
                header = client_sock.recv(1)
                if not header:
                    print("\n[Disconnected] Peer closed Bluetooth link.")
                    break
                
                if header[0] == 0x01:  # Text message
                    remaining = client_sock.recv(8)
                    ts, length = struct.unpack(">II", remaining)
                    payload = client_sock.recv(length)
                    packet = decode_packet(header + remaining + payload)
                    print(f"\n← Phone: {packet['message']}")
                    print("You: ", end="", flush=True)

                elif header[0] == 0x02:  # File metadata
                    remaining = client_sock.recv(8)
                    filesize, fname_len = struct.unpack(">II", remaining)
                    payload = client_sock.recv(fname_len)
                    packet = decode_packet(header + remaining + payload)
                    file_meta = {"filename": packet["filename"], "filesize": packet["filesize"]}
                    received_chunks.clear()
                    print(f"\n[FILE] Incoming Bluetooth transfer: {packet['filename']} ({packet['filesize']} bytes)")

                elif header[0] == 0x03:  # File chunk
                    remaining = client_sock.recv(12)
                    c_idx, c_tot, d_len = struct.unpack(">III", remaining)
                    payload = client_sock.recv(d_len)
                    packet = decode_packet(header + remaining + payload)
                    
                    received_chunks[packet["chunk_index"]] = packet["data"]
                    progress = int((len(received_chunks) / packet["total_chunks"]) * 100)
                    print(f"\r[FILE] Bluetooth Download Progress: {progress}%", end="", flush=True)

                    if len(received_chunks) == packet["total_chunks"]:
                        out_name = f"received_{file_meta['filename']}"
                        with open(out_name, "wb") as f:
                            for i in range(packet["total_chunks"]):
                                f.write(received_chunks[i])
                        print(f"\n[FILE] Success! Saved asset to {out_name}")
                        print("You: ", end="", flush=True)
            except:
                print("\n[Error] Lost connection link over Bluetooth.")
                break

    threading.Thread(target=receive_handler, daemon=True).start()

    print("Type your message below and press Enter. (Type 'exit' to quit)\n")
    while True:
        msg = input("You: ").strip()
        if msg.lower() == 'exit':
            break
        if msg and client_sock:
            try:
                client_sock.sendall(encode_text(msg))
            except Exception as e:
                print(f"Delivery failed: {e}")
                break

    client_sock.close()
    server_sock.close()

if __name__ == "__main__":
    run_server()