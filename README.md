# CNDC Desktop Messenger Bridge

A real-time, bi-directional custom messaging and file transfer application that operates over a physical Bluetooth Data Link Layer. This system links a desktop application built in Python (`customtkinter`) with a mobile device running a Serial Bluetooth Terminal app using a custom frame-based data-link protocol.

---

## 🛠️ System Architecture & Protocol

This project simulates a custom **Data Link Layer** protocol over a hardware-managed Bluetooth serial link (`RFCOMM` / virtual `COM` port profile).

### Frame Structure (Custom Protocol)
Data transmitted from the Desktop is encapsulated into structured frames via `protocol.py` to handle framing, type classification, and boundary verification:
* **Text Frame (`0x01`)**: `[Type: 1 Byte] [Timestamp: 4 Bytes] [Length: 4 Bytes] [Payload: N Bytes]`
* **File Metadata Sync Frame (`0x02`)**: `[Type: 1 Byte] [File Size: 4 Bytes] [Name Length: 4 Bytes] [Filename Payload]`
* **File Chunk Frame (`0x03`)**: `[Type: 1 Byte] [Chunk Index: 4 Bytes] [Total Chunks: 4 Bytes] [Data Length: 4 Bytes] [Binary Payload]`

### Fallback Receiver Engine
The Desktop app includes a dual-mode background worker thread. If the incoming stream matches custom binary headers (`0x01`-`0x03`), it applies protocol decoding. If the incoming stream consists of raw characters (sent from standard terminal apps), it decodes it as a standard text string automatically, enabling full bi-directional communication.

---

## 📋 Prerequisites & Setup

### 1. Hardware Requirements
* A laptop/PC with an active internal or external Bluetooth radio controller.
* An Android or iOS device with Bluetooth turned on.

### 2. Software Requirements
* **Python 3.8+** installed on the desktop.
* **Serial Bluetooth Terminal** app installed on the mobile device.

### 3. Install Dependencies
Open your project directory in your terminal and run the following command to install the modern UI framework and hardware port wrapper:
```powershell
pip install customtkinter pyserial