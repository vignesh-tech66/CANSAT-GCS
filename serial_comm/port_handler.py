
# serial_comm/port_handler.py
print("[DEBUG] Loaded serial_comm/port_handler.py")
__all__ = ["SerialHandler"]

import serial
import serial.tools.list_ports
import threading
import queue
import time
import json
from config import settings
import random

class SerialHandler:
    def __init__(self):
        self.serial_port = None
        self.running = False
        self.thread = None
        self.data_queue = queue.Queue()

    def list_available_ports(self):
        """Lists all available COM ports"""
        ports = serial.tools.list_ports.comports()
        return [port.device for port in ports]

    def connect(self, port=settings.SERIAL_PORT, baud=settings.BAUD_RATE):
        """Attempts to connect to the given port"""
        try:
            self.serial_port = serial.Serial(port, baudrate=baud, timeout=1)
            self.running = True
            self.thread = threading.Thread(target=self.read_serial_data, daemon=True)
            self.thread.start()
            print(f"[✓] Connected to {port} at {baud} baud.")
            return True
        except serial.SerialException as e:
            print(f"[X] Serial connection failed: {e}")
            return False

    def disconnect(self):
        """Gracefully disconnect from serial port"""
        self.running = False
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
            print("[!] Serial port closed.")

    def read_serial_data(self):
        """Reads incoming serial data"""
        while self.running:
            try:
                if settings.USE_DUMMY_DATA:
                    time.sleep(1)
                    dummy_data = self.generate_dummy_packet()
                    self.data_queue.put(dummy_data)
                elif self.serial_port and self.serial_port.in_waiting:
                    line = self.serial_port.readline().decode('utf-8').strip()
                    try:
                        data = json.loads(line)
                        self.data_queue.put(data)
                    except json.JSONDecodeError:
                        print(f"[!] Invalid JSON received: {line}")
            except Exception as e:
                print(f"[!] Serial Read Error: {e}")

    def get_data(self):
        """Returns parsed data if available"""
        if not self.data_queue.empty():
            return self.data_queue.get()
        return None

    def generate_dummy_packet(self):
        """Simulated telemetry packet"""
        return {
            "temperature": round(random.uniform(25, 35), 2),
            "pressure": round(random.uniform(980, 1015), 2),
            "altitude": round(random.uniform(100, 150), 2),
            "vertical_speed": round(random.uniform(-5, 5), 2),
            "gyro": {
                "x": round(random.uniform(-2, 2), 2),
                "y": round(random.uniform(-2, 2), 2),
                "z": round(random.uniform(-2, 2), 2)
            },
            "gps": {
                "lat": round(random.uniform(12.9, 13.1), 6),
                "lon": round(random.uniform(80.1, 80.3), 6),
                "sat": random.randint(4, 12)
            },
            "battery": round(random.uniform(70, 100), 1),
            "time": time.strftime("%H:%M:%S")
        }

