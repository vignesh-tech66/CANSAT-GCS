


# --- CanSat GCS Tkinter UI with Serial/Dummy Data and Live Matplotlib Plots ---
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from PIL import Image, ImageTk
import matplotlib
matplotlib.use('TkAgg')
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import threading
import time
import queue
import os
from config import settings
from serial_comm.port_handler import SerialHandler
from data.dummy_data import generate_dummy_data

class CanSatGCSApp:
    def __init__(self, root):
        self.root = root
        self.root.title(settings.WINDOW_TITLE)
        self.root.geometry(f"{settings.WINDOW_WIDTH}x{settings.WINDOW_HEIGHT}")
        self.root.configure(bg=settings.THEME["background"])
        self.serial_handler = SerialHandler()
        self.use_dummy = False
        self.data_queue = queue.Queue()
        self.mission_log = []
        self._setup_ui()
        self._show_port_modal()

    def _setup_ui(self):
        # Header bar
        header = tk.Frame(self.root, bg="#222", height=60)
        header.pack(side="top", fill="x")
        try:
            logo_img = Image.open(settings.LOGO_PATH)
            logo_img = logo_img.resize((48, 48))
            self.logo = ImageTk.PhotoImage(logo_img)
            logo_label = tk.Label(header, image=self.logo, bg="#222")
            logo_label.pack(side="left", padx=10, pady=5)
        except Exception:
            logo_label = tk.Label(header, text="", bg="#222")
            logo_label.pack(side="left", padx=10, pady=5)
        team_label = tk.Label(header, text=settings.TEAM_NAME, fg="#fff", bg="#222", font=("Segoe UI", 18, "bold"))
        team_label.pack(side="left", padx=10)

        # Main layout
        main = tk.Frame(self.root, bg=settings.THEME["background"])
        main.pack(fill="both", expand=True)


        # Use a grid for equal spacing
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=1)
        main.grid_columnconfigure(2, weight=1)

        # Left panel (4 stacked graphs, equal size)
        left = tk.Frame(main, bg=settings.THEME["background"])
        left.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.left_figs = []
        self.left_axes = []
        self.left_canvases = []
        self.left_titles = ["Altitude", "Temperature", "Pressure", "Velocity"]
        for i, title in enumerate(self.left_titles):
            fig = Figure(figsize=(3, 2), dpi=100)
            ax = fig.add_subplot(111)
            ax.set_title(title, color="#fff", fontsize=10)
            ax.tick_params(axis='x', colors='#aaa')
            ax.tick_params(axis='y', colors='#aaa')
            fig.patch.set_facecolor(settings.THEME["background"])
            ax.set_facecolor(settings.THEME["background"])
            canvas = FigureCanvasTkAgg(fig, master=left)
            canvas.get_tk_widget().pack(pady=5, fill="both", expand=True)
            self.left_figs.append(fig)
            self.left_axes.append(ax)
            self.left_canvases.append(canvas)

        # Center panel (Gyroscope main graph, same size as left graphs)
        center = tk.Frame(main, bg=settings.THEME["background"])
        center.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.gyro_fig = Figure(figsize=(3, 2), dpi=100)
        self.gyro_ax = self.gyro_fig.add_subplot(111)
        self.gyro_ax.set_title("Gyroscope (Pitch, Roll, Yaw)", color="#fff", fontsize=10)
        self.gyro_ax.tick_params(axis='x', colors='#aaa')
        self.gyro_ax.tick_params(axis='y', colors='#aaa')
        self.gyro_fig.patch.set_facecolor(settings.THEME["background"])
        self.gyro_ax.set_facecolor(settings.THEME["background"])
        self.gyro_lines = {
            'x': self.gyro_ax.plot([], [], label='Pitch')[0],
            'y': self.gyro_ax.plot([], [], label='Roll')[0],
            'z': self.gyro_ax.plot([], [], label='Yaw')[0],
        }
        self.gyro_ax.legend(facecolor="#222", edgecolor="#222", labelcolor="#fff")
        self.gyro_canvas = FigureCanvasTkAgg(self.gyro_fig, master=center)
        self.gyro_canvas.get_tk_widget().pack(fill="both", expand=True)

        # Right panel
        right = tk.Frame(main, bg=settings.THEME["background"], width=220)
        right.grid(row=0, column=2, sticky="nsew", padx=10, pady=10)
        # Camera status
        cam_status = tk.Label(right, text="No Camera Output Found", fg="#fff", bg="#444", font=("Consolas", 10), width=24, height=2)
        cam_status.pack(pady=8)
        # Time display
        self.time_label = tk.Label(right, text="--:--:--", fg="#fff", bg="#222", font=("Segoe UI", 22, "bold"), width=12)
        self.time_label.pack(pady=8)
        # Buttons (no Start Mission)
        btn_frame = tk.Frame(right, bg=settings.THEME["background"])
        btn_frame.pack(pady=8)
        self.btn_rec = ttk.Button(btn_frame, text="Start Recording", command=self._start_recording)
        self.btn_rec.grid(row=0, column=0, padx=2)
        self.btn_stop = ttk.Button(btn_frame, text="Stop Recording", command=self._stop_recording)
        self.btn_stop.grid(row=0, column=1, padx=2)
        # Mission log
        log_label = tk.Label(right, text="Mission Log", fg="#fff", bg=settings.THEME["background"], font=("Consolas", 10, "bold"))
        log_label.pack(pady=(10, 0))
        self.log_box = tk.Text(right, height=12, width=28, bg="#181", fg="#0f0", font=("Consolas", 9), state="disabled")
        self.log_box.pack(pady=2)
        # Map integration for GPS
        self.map_label = tk.Label(right, text="Map: --, --", fg="#fff", bg="#222", font=("Consolas", 10), width=28)
        self.map_label.pack(pady=8)

        # Data storage for plots
        self.data_history = {
            'Altitude': [], 'Temperature': [], 'Pressure': [], 'Velocity': [],
            'gyro_x': [], 'gyro_y': [], 'gyro_z': [], 'time': [], 'gps_lat': [], 'gps_lon': []
        }


    def _show_port_modal(self):
        modal = tk.Toplevel(self.root)
        modal.title("Select Serial Port")
        modal.geometry("350x180")
        modal.grab_set()
        modal.transient(self.root)
        tk.Label(modal, text="Select Serial Port:", font=("Segoe UI", 12, "bold")).pack(pady=(18, 5))
        ports = self.serial_handler.list_available_ports()
        port_var = tk.StringVar(value=ports[0] if ports else "")
        combo = ttk.Combobox(modal, textvariable=port_var, values=ports, state="readonly")
        combo.pack(pady=5)
        status_label = tk.Label(modal, text="", fg="#f00")
        status_label.pack(pady=2)

        def refresh_ports():
            ports = self.serial_handler.list_available_ports()
            combo['values'] = ports
            if ports:
                port_var.set(ports[0])
            else:
                port_var.set("")
        ttk.Button(modal, text="Refresh", command=refresh_ports).pack(pady=2)

        def try_connect():
            port = port_var.get()
            if not port:
                status_label.config(text="Please select a port.")
                return
            ok = self.serial_handler.connect(port)
            if ok:
                self._log(f"[INFO] Connected to {port}. Waiting for data...")
                modal.after(2000, lambda: self._check_data_or_dummy(modal))
            else:
                status_label.config(text="Failed to connect. Try another port.")

        ttk.Button(modal, text="Connect", command=try_connect).pack(pady=10)

    def _check_data_or_dummy(self, modal):
        # Try to get data from serial queue
        data = self.serial_handler.get_data()
        if data:
            self._log("[INFO] Serial data received. Starting live mode.")
            self.use_dummy = False
            modal.destroy()
            self._start_data_loop()
        else:
            self._log("[WARN] No serial data. Switching to dummy mode.")
            self.use_dummy = True
            modal.destroy()
            self._start_data_loop()

    def _start_data_loop(self):
        self._update_time()
        self._update_data()

    def _update_time(self):
        now = time.strftime("%H:%M:%S")
        self.time_label.config(text=now)
        self.root.after(1000, self._update_time)

    def _update_data(self):
        # Get data from serial or dummy
        if self.use_dummy:
            data = self._get_dummy_data()
        else:
            data = self.serial_handler.get_data()
        if data:
            self._update_plots(data)
        self.root.after(settings.GRAPH_REFRESH_INTERVAL_MS, self._update_data)

    def _get_dummy_data(self):
        # Use the same format as SerialHandler.generate_dummy_packet
        return self.serial_handler.generate_dummy_packet()

    def _update_plots(self, data):
        # Update left panel plots
        for i, key in enumerate(["altitude", "temperature", "pressure", "vertical_speed"]):
            val = data.get(key, 0)
            title = self.left_titles[i]
            self.data_history[title].append(val)
            if len(self.data_history[title]) > settings.MAX_DATA_POINTS:
                self.data_history[title].pop(0)
            ax = self.left_axes[i]
            ax.clear()
            ax.plot(self.data_history[title], color=settings.THEME["graph_line"])
            ax.set_title(title, color="#fff", fontsize=10)
            ax.tick_params(axis='x', colors='#aaa')
            ax.tick_params(axis='y', colors='#aaa')
            ax.set_facecolor(settings.THEME["background"])
            self.left_canvases[i].draw()
        # Update center gyro plot
        for axis, line in zip(['x', 'y', 'z'], [self.gyro_lines['x'], self.gyro_lines['y'], self.gyro_lines['z']]):
            gyro_val = data.get('gyro', {}).get(axis, 0)
            self.data_history[f'gyro_{axis}'].append(gyro_val)
            if len(self.data_history[f'gyro_{axis}']) > settings.MAX_DATA_POINTS:
                self.data_history[f'gyro_{axis}'].pop(0)
            line.set_data(range(len(self.data_history[f'gyro_{axis}'])), self.data_history[f'gyro_{axis}'])
        self.gyro_ax.relim()
        self.gyro_ax.autoscale_view()
        self.gyro_canvas.draw()
        # Update map label with GPS
        lat = data.get('gps', {}).get('lat', '--')
        lon = data.get('gps', {}).get('lon', '--')
        self.data_history['gps_lat'].append(lat)
        self.data_history['gps_lon'].append(lon)
        self.map_label.config(text=f"Map: {lat}, {lon}")
        # Log time
        t = data.get('time', time.strftime("%H:%M:%S"))
        self.data_history['time'].append(t)

    def _log(self, msg):
        self.log_box.config(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _start_mission(self):
        self._log("[MISSION] Mission started.")

    def _start_recording(self):
        self._log("[RECORD] Data recording started.")

    def _stop_recording(self):
        self._log("[RECORD] Data recording stopped.")


if __name__ == "__main__":
    root = tk.Tk()
    app = CanSatGCSApp(root)
    root.mainloop()
