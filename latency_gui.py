# -*- coding: utf-8 -*-
"""
Засіб для аналізу затримки (Latency) у локальних мережах.
Графічний застосунок мовою Python (Tkinter + Matplotlib).
Курсова робота з інформатики.
"""

import re
import platform
import subprocess
import statistics
import tkinter as tk
from tkinter import messagebox, filedialog

try:
    import matplotlib.pyplot as plt
    GRAPH = True
except ImportError:
    GRAPH = False


# ---------------------- Допоміжні функції ----------------------

def _decode(raw):
    """Декодує байти виводу команди, перебираючи можливі кодування."""
    for enc in ("utf-8", "cp866", "cp1251", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore")


def ping_host(host, count, timeout_ms):
    """
    Виконує команду ping до вузла та повертає список затримок (мс).
    Параметри команди відрізняються у Windows та Linux/macOS.
    """
    system = platform.system().lower()

    if system == "windows":
        cmd = ["ping", "-n", str(count), "-w", str(timeout_ms), host]
        # CREATE_NO_WINDOW — не показувати чорне вікно консолі під час ping
        result = subprocess.run(cmd, capture_output=True, creationflags=0x08000000)
        text = _decode(result.stdout)
        # Локалізована Windows друкує «час=14мс» / «время=14мс» у кодуванні cp866.
        # Тому орієнтуємось на ASCII-символи: число перед «TTL» у рядку відповіді.
        delays = []
        for line in text.splitlines():
            if "TTL" not in line.upper():
                continue
            m = re.search(r"[=<]\s*(\d+(?:[.,]\d+)?)[^=<]*TTL", line, re.IGNORECASE)
            if m:
                delays.append(float(m.group(1).replace(",", ".")))
        return delays

    if system == "darwin":
        # macOS: прапорець -W задається в мілісекундах
        cmd = ["ping", "-c", str(count), "-W", str(timeout_ms), host]
    else:
        # Linux: прапорець -W задається в секундах
        cmd = ["ping", "-c", str(count), "-W", str(max(1, timeout_ms // 1000)), host]

    result = subprocess.run(cmd, capture_output=True, text=True)
    pattern = r"time[=<]\s*(\d+\.?\d*)\s*ms"
    return [float(v) for v in re.findall(pattern, result.stdout)]


def quality_text(avg):
    """Класифікує якість зв'язку за середньою затримкою."""
    if avg < 10:
        return "Відмінна"
    if avg < 50:
        return "Добра"
    if avg < 100:
        return "Задовільна"
    return "Погана"


def jitter(delays):
    """Коливання затримки (стандартне відхилення)."""
    if len(delays) < 2:
        return 0.0
    return statistics.pstdev(delays)


# ---------------------- Графічний застосунок ----------------------

class App:

    def __init__(self, root):
        self.root = root
        root.title("Аналізатор затримки у локальній мережі")
        root.geometry("900x600")

        self.entries = {}
        self.last_delays = []
        self.make_ui()

    def make_ui(self):
        main = tk.Frame(self.root, padx=10, pady=10)
        main.pack(fill="both", expand=True)

        left = tk.Frame(main)
        left.pack(side="left", fill="y")

        right = tk.Frame(main)
        right.pack(side="right", fill="both", expand=True)

        tk.Label(
            left,
            text="Параметри аналізу",
            font=("Arial", 14, "bold")
        ).pack(pady=5)

        fields = [
            ("host", "Вузол (IP / ім'я)", "8.8.8.8"),
            ("count", "Кількість пакетів", "10"),
            ("timeout", "Таймаут, мс", "1000"),
        ]

        for key, text, value in fields:
            row = tk.Frame(left)
            row.pack(anchor="w", pady=3)
            tk.Label(row, text=text, width=20, anchor="w").pack(side="left")
            e = tk.Entry(row, width=14)
            e.insert(0, value)
            e.pack(side="left")
            self.entries[key] = e

        box = tk.Frame(left, pady=10)
        box.pack(fill="x")

        buttons = [
            ("Аналізувати", self.analyze),
            ("Графік", self.show_graph),
            ("Зберегти", self.save_report),
            ("Формули", self.show_formulas),
            ("Приклад", self.load_example),
            ("Очистити", self.clear_output),
        ]
        for text, cmd in buttons:
            tk.Button(box, text=text, command=cmd).pack(fill="x", pady=1)

        self.output = tk.Text(right, wrap="word", font=("Consolas", 11))
        self.output.pack(fill="both", expand=True)

    # ------------- Зчитування та перевірка вхідних даних -------------

    def read_int(self, key, name, low, high):
        try:
            value = int(self.entries[key].get())
        except ValueError:
            raise ValueError(f"Поле «{name}» має бути цілим числом")
        if not (low <= value <= high):
            raise ValueError(f"Поле «{name}» має бути в межах {low}..{high}")
        return value

    # ------------------------ Основна логіка ------------------------

    def analyze(self):
        try:
            host = self.entries["host"].get().strip()
            if not host:
                raise ValueError("Введіть адресу вузла")
            count = self.read_int("count", "Кількість пакетів", 1, 100)
            timeout = self.read_int("timeout", "Таймаут, мс", 100, 10000)

            delays = ping_host(host, count, timeout)
            self.last_delays = delays

            self.output.delete("1.0", "end")

            if not delays:
                self.output.insert("end", f"Вузол {host} недоступний "
                                          "або не відповідає.\n")
                return

            received = len(delays)
            loss = (count - received) / count * 100
            avg = sum(delays) / received

            double_line = "=" * 40
            single_line = "-" * 40
            report = "\n".join([
                "АНАЛІЗ ЗАТРИМКИ У ЛОКАЛЬНІЙ МЕРЕЖІ",
                double_line,
                f"Вузол:                 {host}",
                f"Надіслано пакетів:     {count}",
                f"Отримано пакетів:      {received}",
                f"Втрати пакетів:        {loss:.1f} %",
                single_line,
                f"Мінімальна затримка:   {min(delays):.2f} мс",
                f"Максимальна затримка:  {max(delays):.2f} мс",
                f"Середня затримка:      {avg:.2f} мс",
                f"Коливання (jitter):    {jitter(delays):.2f} мс",
                single_line,
                f"Якість зв'язку:        {quality_text(avg)}",
                "",
            ])
            self.output.insert("end", report)

        except ValueError as err:
            messagebox.showerror("Помилка введення", str(err))
        except Exception as err:
            messagebox.showerror("Помилка", str(err))

    def show_graph(self):
        if not GRAPH:
            messagebox.showerror("Помилка", "matplotlib не встановлено")
            return
        if not self.last_delays:
            messagebox.showwarning("Увага", "Спочатку виконайте аналіз")
            return

        x = list(range(1, len(self.last_delays) + 1))
        avg = sum(self.last_delays) / len(self.last_delays)

        plt.plot(x, self.last_delays, marker="o", label="Затримка")
        plt.axhline(avg, color="red", linestyle="--", label="Середнє")
        plt.title("Затримка за номером пакета")
        plt.xlabel("Номер пакета")
        plt.ylabel("Затримка, мс")
        plt.grid(True)
        plt.legend()
        plt.show()

    def save_report(self):
        text = self.output.get("1.0", "end").strip()
        if not text:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text", "*.txt")]
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            messagebox.showinfo("Успіх", "Звіт збережено")

    def show_formulas(self):
        text = """
Середня затримка:   Avg = (t1 + t2 + ... + tn) / n

Втрати пакетів:     Loss = (Nsent - Nrecv) / Nsent * 100%

Коливання (jitter): J = sqrt( (1/n) * Σ (ti - Avg)^2 )

Класифікація якості за середньою затримкою:
  Avg < 10 мс   — Відмінна
  Avg < 50 мс   — Добра
  Avg < 100 мс  — Задовільна
  Avg >= 100 мс — Погана
"""
        self.output.delete("1.0", "end")
        self.output.insert("end", text)

    def load_example(self):
        values = {"host": "8.8.8.8", "count": "10", "timeout": "1000"}
        for key, value in values.items():
            self.entries[key].delete(0, "end")
            self.entries[key].insert(0, value)
        self.analyze()

    def clear_output(self):
        self.output.delete("1.0", "end")


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
