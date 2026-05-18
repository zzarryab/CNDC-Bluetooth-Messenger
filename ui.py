import customtkinter as ctk
import serial
import threading
import time
import os
import struct
from datetime import datetime
from tkinter import filedialog
from protocol import decode_packet, encode_text, encode_file_start, encode_file_chunk, CHUNK_SIZE

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class BluetoothChatApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CNDC Desktop Messenger Bridge")
        self.geometry("500integrity_check")
        self.geometry("500x700")
        
        self.serial_conn = None
        self.is_running = False
        self.received_chunks = {}
        self.incoming_file_meta = {}

        self._build_ui()

    def _build_ui(self):
        self.status_label = ctk.CTkLabel(self, text="● Offline", text_color="red", font=("Arial", 16, "bold"))
        self.status_label.pack(pady=12)

        config_frame = ctk.CTkFrame(self)
        config_frame.pack(fill="x", padx=20, pady=5)

        self.info_label = ctk.CTkLabel(config_frame, text="Active Serial Configuration:", font=("Arial", 12, "bold"))
        self.info_label.pack(side="left", padx=10, pady=12)

        self.com_entry = ctk.CTkEntry(config_frame, placeholder_text="COM3", width=80)
        self.com_entry.insert(0, "COM3")  
        self.com_entry.pack(side="left", padx=5)

        self.action_btn = ctk.CTkButton(config_frame, text="Open Port", fg_color="#6f42c1", hover_color="#59339d", command=self.start_bluetooth_thread, width=120)
        self.action_btn.pack(side="right", padx=10)

        self.chat_frame = ctk.CTkScrollableFrame(self, height=420)
        self.chat_frame.pack(fill="both", expand=True, padx=20, pady=10)

        self.progress_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.progress_bar = ctk.CTkProgressBar(self.progress_frame, width=400)
        self.progress_bar.set(0)
        self.progress_label = ctk.CTkLabel(self.progress_frame, text="Transfer Progress: 0%", font=("Arial", 11))

        input_frame = ctk.CTkFrame(self, fg_color="transparent")
        input_frame.pack(fill="x", padx=20, pady=15)

        self.msg_entry = ctk.CTkEntry(input_frame, placeholder_text="Type your message here...", width=320)
        self.msg_entry.pack(side="left", padx=(0, 5))
        self.msg_entry.bind("<Return>", lambda e: self.send_message())

        ctk.CTkButton(input_frame, text="Send", width=65, command=self.send_message).pack(side="left", padx=2)
        ctk.CTkButton(input_frame, text="📎", width=45, fg_color="#28a745", hover_color="#218838", command=self.trigger_file_selection).pack(side="left", padx=2)

    def log_system_event(self, alert_text):
        container = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        container.pack(fill="x", pady=2)
        ctk.CTkLabel(container, text=alert_text, text_color="gray", font=("Arial", 11, "italic")).pack(anchor="center")
        self.chat_frame._parent_canvas.yview_moveto(1.0)

    def draw_bubble(self, sender, text, alignment_side):
        container = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        container.pack(fill="x", pady=4, padx=5)
        
        bubble_color = "#0084ff" if alignment_side == "right" else "#3e3e42"
        anchor_position = "e" if alignment_side == "right" else "w"
        
        bubble = ctk.CTkFrame(container, fg_color=bubble_color, corner_radius=12)
        bubble.pack(anchor=anchor_position)
        
        # Message content label
        ctk.CTkLabel(bubble, text=f"{sender}: {text}", wraplength=280, justify="left", font=("Arial", 13)).pack(padx=12, pady=(8, 2))
        
        # ADDED: Human-readable timestamp string layout tracking expected criteria
        current_time_str = datetime.now().strftime("%I:%M %p")
        timestamp_label = ctk.CTkLabel(bubble, text=current_time_str, text_color="#b0b0b0", font=("Arial", 9, "italic"))
        timestamp_label.pack(anchor="e", padx=10, pady=(0, 4))
        
        self.chat_frame._parent_canvas.yview_moveto(1.0)

    def start_bluetooth_thread(self):
        target_com = self.com_entry.get().strip().upper()
        self.status_label.configure(text="● Connecting...", text_color="orange")
        threading.Thread(target=self.launch_serial_link, args=(target_com,), daemon=True).start()

    def launch_serial_link(self, port_name):
        try:
            self.serial_conn = serial.Serial(port_name, 9600, timeout=1)
            self.is_running = True
            
            self.status_label.configure(text="● Connected", text_color="green")
            self.log_system_event(f"✓ Bluetooth Bridge Activated on {port_name}!")
            self.action_btn.configure(state="disabled")
            
            threading.Thread(target=self.incoming_stream_worker, daemon=True).start()
        except Exception as e:
            self.status_label.configure(text="● Port Error", text_color="red")
            self.log_system_event(f"Could not open {port_name}: {e}")

    def incoming_stream_worker(self):
        while self.is_running:
            try:
                if self.serial_conn.in_waiting > 0:
                    header = self.serial_conn.read(1)
                    if not header:
                        continue
                    
                    packet_type = header[0]
                    
                    if packet_type in [0x01, 0x02, 0x03]:
                        if packet_type == 0x01: 
                            remaining = self.serial_conn.read(8)
                            ts, length = struct.unpack(">II", remaining)
                            payload = self.serial_conn.read(length)
                            packet = decode_packet(header + remaining + payload)
                            self.draw_bubble("Phone", packet["message"], "left")
                            
                        elif packet_type == 0x02: 
                            remaining = self.serial_conn.read(8)
                            filesize, name_len = struct.unpack(">II", remaining)
                            payload = self.serial_conn.read(name_len)
                            packet = decode_packet(header + remaining + payload)
                            self.incoming_file_meta = {"filename": packet["filename"], "filesize": packet["filesize"]}
                            self.received_chunks.clear()
                            self.toggle_progress_bar_visibility(True)
                            self.log_system_event(f"Receiving file: {packet['filename']}")
                            
                        elif packet_type == 0x03: 
                            remaining = self.serial_conn.read(12)
                            c_idx, c_tot, d_len = struct.unpack(">III", remaining)
                            payload = self.serial_conn.read(d_len)
                            packet = decode_packet(header + remaining + payload)
                            
                            self.received_chunks[packet["chunk_index"]] = packet["data"]
                            completion_ratio = len(self.received_chunks) / packet["total_chunks"]
                            self.adjust_progress_ui(completion_ratio)
                            
                            if len(self.received_chunks) == packet["total_chunks"]:
                                self.toggle_progress_bar_visibility(False)
                                destination_path = f"received_{self.incoming_file_meta['filename']}"
                                with open(destination_path, "wb") as file_out:
                                    for idx in range(packet["total_chunks"]):
                                        file_out.write(self.received_chunks[idx])
                                self.log_system_event(f"✅ Saved file asset locally as: {destination_path}")
                    
                    else:
                        time.sleep(0.02) 
                        raw_bytes = header + self.serial_conn.read(self.serial_conn.in_waiting)
                        try:
                            decoded_msg = raw_bytes.decode('utf-8').strip()
                            if decoded_msg:
                                self.draw_bubble("Phone", decoded_msg, "left")
                        except Exception:
                            pass
                else:
                    time.sleep(0.05)
            except:
                break
        
        self.status_label.configure(text="● Offline", text_color="red")
        self.action_btn.configure(state="normal")

    def send_message(self):
        message_text = self.msg_entry.get().strip()
        if not message_text or not self.serial_conn:
            return
        try:
            self.serial_conn.write(encode_text(message_text))
            self.draw_bubble("You", message_text, "right")
            self.msg_entry.delete(0, "end")
        except Exception as e:
            self.log_system_event(f"Send failed: {e}")

    def trigger_file_selection(self):
        if not self.serial_conn:
            return
        file_path = filedialog.askopenfilename()
        if file_path:
            threading.Thread(target=self.file_sender_worker, args=(file_path,), daemon=True).start()

    def file_sender_worker(self, path):
        try:
            filename = os.path.basename(path)
            with open(path, "rb") as target_file:
                file_bytes = target_file.read()
            
            total_bytes = len(file_bytes)
            self.toggle_progress_bar_visibility(True)
            
            self.serial_conn.write(encode_file_start(filename, total_bytes))
            time.sleep(0.2)
            
            chunks = [file_bytes[i:i+CHUNK_SIZE] for i in range(0, total_bytes, CHUNK_SIZE)]
            total_chunks = len(chunks)
            
            for index, chunk in enumerate(chunks):
                self.serial_conn.write(encode_file_chunk(index, total_chunks, chunk))
                self.adjust_progress_ui((index + 1) / total_chunks)
                time.sleep(0.01)
                
            self.log_system_event("✅ File completely sent across Bluetooth!")
        except Exception as e:
            self.log_system_event(f"Transfer Error: {e}")
        self.toggle_progress_bar_visibility(False)

    def toggle_progress_bar_visibility(self, visible):
        if visible:
            self.progress_frame.pack(fill="x", padx=20, pady=5)
            self.progress_bar.pack(pady=2)
            self.progress_label.pack()
        else:
            self.progress_frame.pack_forget()

    def adjust_progress_ui(self, percentage_fraction):
        self.progress_bar.set(percentage_fraction)
        self.progress_label.configure(text=f"Transfer Progress: {int(percentage_fraction * 100)}%")

if __name__ == "__main__":
    app = BluetoothChatApp()
    app.mainloop()