import ast
import math
import operator
import tkinter as tk
from tkinter import ttk


ALLOWED_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}

ALLOWED_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

ALLOWED_FUNCS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "sqrt": math.sqrt,
    "log": math.log10,
    "ln": math.log,
    "exp": math.exp,
    "abs": abs,
}

ALLOWED_CONSTS = {
    "pi": math.pi,
    "e": math.e,
}


def normalize_expression(expression: str) -> str:
    return expression.replace("^", "**")


def safe_eval(expression: str, x_value=None):
    # Evaluate only a strict subset of Python AST for calculator safety.
    tree = ast.parse(normalize_expression(expression), mode="eval")
    return _eval_node(tree.body, x_value)


def _eval_node(node, x_value=None):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value

    if isinstance(node, ast.Name):
        if node.id == "x" and x_value is not None:
            return x_value
        if node.id in ALLOWED_CONSTS:
            return ALLOWED_CONSTS[node.id]
        raise ValueError("Unknown symbol")

    if isinstance(node, ast.UnaryOp) and type(node.op) in ALLOWED_UNARY_OPS:
        return ALLOWED_UNARY_OPS[type(node.op)](_eval_node(node.operand, x_value))

    if isinstance(node, ast.BinOp) and type(node.op) in ALLOWED_BIN_OPS:
        left = _eval_node(node.left, x_value)
        right = _eval_node(node.right, x_value)
        return ALLOWED_BIN_OPS[type(node.op)](left, right)

    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        func_name = node.func.id
        if func_name not in ALLOWED_FUNCS:
            raise ValueError("Function not allowed")
        if len(node.args) != 1:
            raise ValueError("Functions require one argument")
        arg_value = _eval_node(node.args[0], x_value)
        return ALLOWED_FUNCS[func_name](arg_value)

    raise ValueError("Unsupported expression")


class CalculatorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("TI-84 Style Graphing Calculator")
        self.root.geometry("1100x650")
        self.root.minsize(980, 560)

        self.display_var = tk.StringVar(value="")

        self.function_vars = [tk.StringVar(value=""), tk.StringVar(value=""), tk.StringVar(value="")]
        self.window_vars = {
            "xmin": tk.DoubleVar(value=-10.0),
            "xmax": tk.DoubleVar(value=10.0),
            "ymin": tk.DoubleVar(value=-10.0),
            "ymax": tk.DoubleVar(value=10.0),
        }

        self.trace_points = []
        self.trace_index = 0
        self.current_curves = []
        self.pan_start_pixel = None
        self.pan_start_window = None
        self.dark_mode = False

        self.light_theme = {
            "root_bg": "#f5f7fc",
            "panel_bg": "#ffffff",
            "graph_bg": "#f3f6fb",
            "canvas_bg": "#ffffff",
            "canvas_border": "#b9c3d6",
            "status_bg": "#e9eef9",
            "status_fg": "#223554",
            "text_fg": "#1f355a",
            "button_bg": "#f2f4f8",
            "button_fg": "#1f355a",
            "entry_bg": "#ffffff",
            "entry_fg": "#182942",
        }

        self.dark_theme = {
            "root_bg": "#1b2230",
            "panel_bg": "#242e42",
            "graph_bg": "#1f293b",
            "canvas_bg": "#0f1726",
            "canvas_border": "#3f4f6a",
            "status_bg": "#2b364d",
            "status_fg": "#d5def0",
            "text_fg": "#d8e2f5",
            "button_bg": "#33425e",
            "button_fg": "#ebf1ff",
            "entry_bg": "#111a2b",
            "entry_fg": "#eef3ff",
        }

        self._build_ui()
        self.apply_theme()
        self.redraw_graph()

        self.root.bind("<Key>", self.on_key)
        self.root.bind("<Left>", self.trace_left)
        self.root.bind("<Right>", self.trace_right)

    def _build_ui(self):
        self.root.configure(bg=self.light_theme["root_bg"])
        self.root.grid_columnconfigure(0, weight=3)
        self.root.grid_columnconfigure(1, weight=2)
        self.root.grid_rowconfigure(0, weight=1)

        self.graph_frame = tk.Frame(self.root, bg="#f3f6fb")
        self.graph_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.graph_frame.grid_rowconfigure(0, weight=1)
        self.graph_frame.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(self.graph_frame, bg="white", highlightthickness=1, highlightbackground="#b9c3d6")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Configure>", lambda _event: self.redraw_graph())
        self.canvas.bind("<ButtonPress-1>", self.start_pan)
        self.canvas.bind("<B1-Motion>", self.pan_graph)
        self.canvas.bind("<ButtonRelease-1>", self.end_pan)
        self.canvas.bind("<MouseWheel>", self.zoom_graph)
        self.canvas.bind("<Button-4>", self.zoom_graph)
        self.canvas.bind("<Button-5>", self.zoom_graph)

        self.status_var = tk.StringVar(value="Trace: use Left/Right keys")
        self.status_label = tk.Label(self.graph_frame, textvariable=self.status_var, anchor="w", bg="#e9eef9", padx=8)
        self.status_label.grid(row=1, column=0, sticky="ew", pady=(6, 0))

        self.right_frame = tk.Frame(self.root)
        self.right_frame.grid(row=0, column=1, sticky="nsew", padx=(0, 10), pady=10)
        self.right_frame.grid_rowconfigure(2, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)

        self.mode_var = tk.StringVar(value="CALC")
        mode_bar = tk.Frame(self.right_frame)
        mode_bar.grid(row=0, column=0, sticky="ew")
        tk.Button(mode_bar, text="CALC", command=lambda: self.set_mode("CALC"), width=10).pack(side="left", padx=(0, 6))
        tk.Button(mode_bar, text="Y=", command=lambda: self.set_mode("Y"), width=10).pack(side="left")
        self.theme_button = tk.Button(mode_bar, text="Dark Mode", command=self.toggle_dark_mode, width=10)
        self.theme_button.pack(side="left", padx=(6, 0))

        self.mode_info_var = tk.StringVar(value="Mode: CALC")
        self.mode_info_label = tk.Label(self.right_frame, textvariable=self.mode_info_var, anchor="w", fg="#1f355a")
        self.mode_info_label.grid(row=1, column=0, sticky="ew", pady=(8, 8))

        control_notebook = ttk.Notebook(self.right_frame)
        control_notebook.grid(row=2, column=0, sticky="nsew")

        calc_tab = tk.Frame(control_notebook)
        y_tab = tk.Frame(control_notebook)
        win_tab = tk.Frame(control_notebook)
        control_notebook.add(calc_tab, text="Calculator")
        control_notebook.add(y_tab, text="Functions")
        control_notebook.add(win_tab, text="Window")

        self._build_calc_tab(calc_tab)
        self._build_functions_tab(y_tab)
        self._build_window_tab(win_tab)

    def current_theme(self):
        return self.dark_theme if self.dark_mode else self.light_theme

    def toggle_dark_mode(self):
        self.dark_mode = not self.dark_mode
        self.apply_theme()
        self.redraw_graph()

    def apply_theme(self):
        theme = self.current_theme()
        self.root.configure(bg=theme["root_bg"])
        self.graph_frame.configure(bg=theme["graph_bg"])
        self.right_frame.configure(bg=theme["panel_bg"])
        self.canvas.configure(bg=theme["canvas_bg"], highlightbackground=theme["canvas_border"])
        self.status_label.configure(bg=theme["status_bg"], fg=theme["status_fg"])
        self.mode_info_label.configure(bg=theme["panel_bg"], fg=theme["text_fg"])
        self.theme_button.configure(text="Light Mode" if self.dark_mode else "Dark Mode")
        self._apply_widget_theme(self.root, theme)

    def _apply_widget_theme(self, widget, theme):
        for child in widget.winfo_children():
            if isinstance(child, tk.Button):
                child.configure(
                    bg=theme["button_bg"],
                    fg=theme["button_fg"],
                    activebackground=theme["status_bg"],
                    activeforeground=theme["button_fg"],
                    highlightbackground=theme["panel_bg"],
                )
            elif isinstance(child, tk.Entry):
                state = str(child.cget("state"))
                if state == "readonly":
                    child.configure(
                        readonlybackground=theme["entry_bg"],
                        fg=theme["entry_fg"],
                        disabledforeground=theme["entry_fg"],
                        insertbackground=theme["entry_fg"],
                    )
                else:
                    child.configure(
                        bg=theme["entry_bg"],
                        fg=theme["entry_fg"],
                        insertbackground=theme["entry_fg"],
                    )
            elif isinstance(child, tk.Label):
                if child is not self.status_label:
                    child.configure(bg=theme["panel_bg"], fg=theme["text_fg"])
            elif isinstance(child, tk.Frame):
                if child is self.graph_frame:
                    child.configure(bg=theme["graph_bg"])
                else:
                    child.configure(bg=theme["panel_bg"])

            self._apply_widget_theme(child, theme)

    def _build_calc_tab(self, parent):
        display = tk.Entry(
            parent,
            textvariable=self.display_var,
            justify="right",
            font=("Segoe UI", 18),
            bd=7,
            relief="sunken",
            state="readonly",
            readonlybackground="white",
        )
        display.grid(row=0, column=0, columnspan=5, padx=8, pady=8, sticky="nsew")

        buttons = [
            ["sin(", "cos(", "tan(", "(", ")"],
            ["7", "8", "9", "/", "^"],
            ["4", "5", "6", "*", "log("],
            ["1", "2", "3", "-", "ln("],
            ["0", ".", "x", "+", "="],
            ["pi", "e", "<-", "C", "GRAPH"],
        ]

        for row_index, row_values in enumerate(buttons, start=1):
            for col_index, label in enumerate(row_values):
                tk.Button(
                    parent,
                    text=label,
                    font=("Segoe UI", 12),
                    width=5,
                    height=2,
                    command=lambda value=label: self.on_button(value),
                ).grid(row=row_index, column=col_index, padx=4, pady=4, sticky="nsew")

        for i in range(5):
            parent.grid_columnconfigure(i, weight=1)

        for i in range(1, 7):
            parent.grid_rowconfigure(i, weight=1)

    def _build_functions_tab(self, parent):
        tk.Label(
            parent,
            text="Use x as variable. Example: sin(x), x^2, sqrt(abs(x))",
            anchor="w",
        ).grid(row=0, column=0, columnspan=3, sticky="ew", padx=8, pady=(8, 4))

        colors = ["#1f6feb", "#d1242f", "#0a7f46"]
        for i, color in enumerate(colors):
            tk.Label(parent, text=f"Y{i + 1}=", fg=color, font=("Segoe UI", 11, "bold")).grid(
                row=i + 1, column=0, sticky="w", padx=(8, 4), pady=6
            )
            tk.Entry(parent, textvariable=self.function_vars[i], font=("Consolas", 11)).grid(
                row=i + 1, column=1, sticky="ew", padx=4, pady=6
            )
            tk.Button(parent, text="Use", command=lambda idx=i: self.copy_function_to_calc(idx)).grid(
                row=i + 1, column=2, padx=(4, 8), pady=6
            )

        tk.Button(parent, text="Graph Functions", command=self.redraw_graph).grid(
            row=5, column=0, columnspan=3, sticky="ew", padx=8, pady=8
        )

        parent.grid_columnconfigure(1, weight=1)

    def _build_window_tab(self, parent):
        labels = [("Xmin", "xmin"), ("Xmax", "xmax"), ("Ymin", "ymin"), ("Ymax", "ymax")]
        for row_index, (label, key) in enumerate(labels):
            tk.Label(parent, text=label).grid(row=row_index, column=0, sticky="w", padx=8, pady=6)
            tk.Entry(parent, textvariable=self.window_vars[key], font=("Segoe UI", 11)).grid(
                row=row_index, column=1, sticky="ew", padx=8, pady=6
            )

        tk.Button(parent, text="Standard Zoom (-10 to 10)", command=self.set_standard_window).grid(
            row=4, column=0, columnspan=2, sticky="ew", padx=8, pady=(10, 6)
        )
        tk.Button(parent, text="Apply Window + Graph", command=self.redraw_graph).grid(
            row=5, column=0, columnspan=2, sticky="ew", padx=8, pady=6
        )

        parent.grid_columnconfigure(1, weight=1)

    def set_mode(self, mode: str):
        self.mode_var.set(mode)
        self.mode_info_var.set(f"Mode: {'CALC' if mode == 'CALC' else 'Y='}")

    def copy_function_to_calc(self, idx: int):
        expression = self.function_vars[idx].get().strip()
        if expression:
            self.set_display(expression)
            self.set_mode("CALC")

    def set_standard_window(self):
        self.window_vars["xmin"].set(-10.0)
        self.window_vars["xmax"].set(10.0)
        self.window_vars["ymin"].set(-10.0)
        self.window_vars["ymax"].set(10.0)
        self.redraw_graph()

    def set_display(self, text: str):
        self.display_var.set(text)

    def append_char(self, char: str):
        current = self.display_var.get()
        if current.startswith("Error"):
            current = ""
        self.display_var.set(current + char)

    def clear(self):
        self.display_var.set("")

    def backspace(self):
        current = self.display_var.get()
        if current.startswith("Error"):
            self.clear()
            return
        self.display_var.set(current[:-1])

    def evaluate(self):
        expression = self.display_var.get().strip()
        if not expression:
            return

        try:
            result = safe_eval(expression)
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            self.set_display(str(result))
        except ZeroDivisionError:
            self.set_display("Error: division by zero")
        except Exception:
            self.set_display("Error")

    def get_window(self):
        xmin = float(self.window_vars["xmin"].get())
        xmax = float(self.window_vars["xmax"].get())
        ymin = float(self.window_vars["ymin"].get())
        ymax = float(self.window_vars["ymax"].get())
        if xmin >= xmax or ymin >= ymax:
            raise ValueError("Invalid graph window")
        return xmin, xmax, ymin, ymax

    def to_screen(self, x, y, width, height, xmin, xmax, ymin, ymax):
        sx = (x - xmin) / (xmax - xmin) * width
        sy = height - (y - ymin) / (ymax - ymin) * height
        return sx, sy

    def draw_grid(self, width, height, xmin, xmax, ymin, ymax):
        theme = self.current_theme()
        grid_color = "#edf1f7" if not self.dark_mode else "#2f3c52"
        axis_color = "#7386a8" if not self.dark_mode else "#7f98bd"
        tick_color = "#4c5a75" if not self.dark_mode else "#c8d4ec"
        origin_color = "#31486f" if not self.dark_mode else "#d5e2fc"
        label_font = ("Segoe UI", 9)
        x_axis_y = None
        y_axis_x = None

        if ymin <= 0 <= ymax:
            _, x_axis_y = self.to_screen(0, 0, width, height, xmin, xmax, ymin, ymax)
        if xmin <= 0 <= xmax:
            y_axis_x, _ = self.to_screen(0, 0, width, height, xmin, xmax, ymin, ymax)

        for i in range(11):
            gx = xmin + (xmax - xmin) * i / 10
            sx, _ = self.to_screen(gx, 0, width, height, xmin, xmax, ymin, ymax)
            self.canvas.create_line(sx, 0, sx, height, fill=grid_color)

            if i != 5:
                label_y = x_axis_y + 12 if x_axis_y is not None else height - 12
                if label_y > height - 8:
                    label_y = height - 8
                label = f"{gx:.2f}".rstrip("0").rstrip(".")
                self.canvas.create_text(sx, label_y, text=label, font=label_font, fill=tick_color)

        for i in range(11):
            gy = ymin + (ymax - ymin) * i / 10
            _, sy = self.to_screen(0, gy, width, height, xmin, xmax, ymin, ymax)
            self.canvas.create_line(0, sy, width, sy, fill=grid_color)

            if i != 5:
                label_x = y_axis_x - 22 if y_axis_x is not None else 24
                if label_x < 16:
                    label_x = 16
                label = f"{gy:.2f}".rstrip("0").rstrip(".")
                self.canvas.create_text(label_x, sy, text=label, font=label_font, fill=tick_color)

        if xmin <= 0 <= xmax:
            x0, _ = self.to_screen(0, 0, width, height, xmin, xmax, ymin, ymax)
            self.canvas.create_line(x0, 0, x0, height, fill=axis_color, width=2)

        if ymin <= 0 <= ymax:
            _, y0 = self.to_screen(0, 0, width, height, xmin, xmax, ymin, ymax)
            self.canvas.create_line(0, y0, width, y0, fill=axis_color, width=2)

        if xmin <= 0 <= xmax and ymin <= 0 <= ymax:
            x0, y0 = self.to_screen(0, 0, width, height, xmin, xmax, ymin, ymax)
            self.canvas.create_text(x0 + 14, y0 + 12, text="0", font=label_font, fill=origin_color)

    def redraw_graph(self):
        width = max(self.canvas.winfo_width(), 10)
        height = max(self.canvas.winfo_height(), 10)
        self.canvas.delete("all")

        try:
            xmin, xmax, ymin, ymax = self.get_window()
        except Exception:
            self.status_var.set("Invalid window values")
            return

        self.draw_grid(width, height, xmin, xmax, ymin, ymax)

        self.trace_points = []
        self.current_curves = []
        colors = ["#1f6feb", "#d1242f", "#0a7f46"]

        for idx, function_var in enumerate(self.function_vars):
            expression = function_var.get().strip()
            if not expression:
                continue

            points = []
            samples = max(300, width)
            for i in range(samples + 1):
                x = xmin + (xmax - xmin) * i / samples
                try:
                    y = safe_eval(expression, x_value=x)
                    if not isinstance(y, (int, float)) or not math.isfinite(y):
                        points.append(None)
                    else:
                        points.append((x, y))
                except Exception:
                    points.append(None)

            self.current_curves.append((expression, points, colors[idx]))

            segment = []
            for point in points:
                if point is None:
                    if len(segment) > 1:
                        flat = []
                        for px, py in segment:
                            sx, sy = self.to_screen(px, py, width, height, xmin, xmax, ymin, ymax)
                            flat.extend((sx, sy))
                        self.canvas.create_line(*flat, fill=colors[idx], width=2, smooth=True)
                    segment = []
                    continue
                segment.append(point)

            if len(segment) > 1:
                flat = []
                for px, py in segment:
                    sx, sy = self.to_screen(px, py, width, height, xmin, xmax, ymin, ymax)
                    flat.extend((sx, sy))
                self.canvas.create_line(*flat, fill=colors[idx], width=2, smooth=True)

        self.build_trace_points()
        self.draw_trace_marker()

    def build_trace_points(self):
        self.trace_points = []
        for expression, points, color in self.current_curves:
            for point in points:
                if point is not None:
                    self.trace_points.append((expression, point[0], point[1], color))

        self.trace_points.sort(key=lambda item: item[1])
        if self.trace_points:
            self.trace_index = min(self.trace_index, len(self.trace_points) - 1)
        else:
            self.trace_index = 0

    def draw_trace_marker(self):
        self.canvas.delete("trace")
        if not self.trace_points:
            self.status_var.set("No valid points to trace")
            return

        xmin, xmax, ymin, ymax = self.get_window()
        width = max(self.canvas.winfo_width(), 10)
        height = max(self.canvas.winfo_height(), 10)

        expression, x, y, color = self.trace_points[self.trace_index]
        sx, sy = self.to_screen(x, y, width, height, xmin, xmax, ymin, ymax)
        self.canvas.create_oval(sx - 4, sy - 4, sx + 4, sy + 4, fill=color, outline="#1b1b1b", tags="trace")
        self.status_var.set(f"Trace {expression}: x={x:.4f}, y={y:.4f}")

    def start_pan(self, event):
        try:
            self.pan_start_window = self.get_window()
        except Exception:
            self.pan_start_window = None
            return

        self.pan_start_pixel = (event.x, event.y)
        self.canvas.configure(cursor="fleur")

    def pan_graph(self, event):
        if self.pan_start_pixel is None or self.pan_start_window is None:
            return

        width = max(self.canvas.winfo_width(), 1)
        height = max(self.canvas.winfo_height(), 1)

        start_x, start_y = self.pan_start_pixel
        xmin0, xmax0, ymin0, ymax0 = self.pan_start_window

        x_range = xmax0 - xmin0
        y_range = ymax0 - ymin0
        dx = event.x - start_x
        dy = event.y - start_y

        x_shift = dx * x_range / width
        y_shift = dy * y_range / height

        self.window_vars["xmin"].set(xmin0 - x_shift)
        self.window_vars["xmax"].set(xmax0 - x_shift)
        self.window_vars["ymin"].set(ymin0 + y_shift)
        self.window_vars["ymax"].set(ymax0 + y_shift)

        self.redraw_graph()
        self.status_var.set("Panning graph...")

    def end_pan(self, _event):
        self.pan_start_pixel = None
        self.pan_start_window = None
        self.canvas.configure(cursor="")

    def zoom_graph(self, event):
        try:
            xmin, xmax, ymin, ymax = self.get_window()
        except Exception:
            return "break"

        width = max(self.canvas.winfo_width(), 1)
        height = max(self.canvas.winfo_height(), 1)

        mouse_x = min(max(event.x, 0), width)
        mouse_y = min(max(event.y, 0), height)

        x_ratio = mouse_x / width
        y_ratio = 1 - (mouse_y / height)

        x_center = xmin + (xmax - xmin) * x_ratio
        y_center = ymin + (ymax - ymin) * y_ratio

        if hasattr(event, "num") and event.num in (4, 5):
            zoom_in = event.num == 4
        else:
            zoom_in = event.delta > 0

        scale = 0.9 if zoom_in else 1.1

        new_x_range = (xmax - xmin) * scale
        new_y_range = (ymax - ymin) * scale

        new_xmin = x_center - new_x_range * x_ratio
        new_xmax = x_center + new_x_range * (1 - x_ratio)
        new_ymin = y_center - new_y_range * y_ratio
        new_ymax = y_center + new_y_range * (1 - y_ratio)

        self.window_vars["xmin"].set(new_xmin)
        self.window_vars["xmax"].set(new_xmax)
        self.window_vars["ymin"].set(new_ymin)
        self.window_vars["ymax"].set(new_ymax)

        self.redraw_graph()
        self.status_var.set(f"Zoom: x=[{new_xmin:.3g}, {new_xmax:.3g}] y=[{new_ymin:.3g}, {new_ymax:.3g}]")
        return "break"

    def trace_left(self, _event=None):
        if not self.trace_points:
            return "break"
        self.trace_index = (self.trace_index - 1) % len(self.trace_points)
        self.draw_trace_marker()
        return "break"

    def trace_right(self, _event=None):
        if not self.trace_points:
            return "break"
        self.trace_index = (self.trace_index + 1) % len(self.trace_points)
        self.draw_trace_marker()
        return "break"

    def on_button(self, label: str):
        if label == "C":
            self.clear()
        elif label == "<-":
            self.backspace()
        elif label == "=":
            self.evaluate()
        elif label == "GRAPH":
            self.redraw_graph()
        else:
            self.append_char(label)

    def on_key(self, event):
        if event.keysym in ("Return", "KP_Enter"):
            self.evaluate()
            return "break"

        if event.keysym == "BackSpace":
            self.backspace()
            return "break"

        if event.keysym == "Escape":
            self.clear()
            return "break"

        if event.char in "0123456789+-*/().^x":
            self.append_char(event.char)
            return "break"

        return "break"


def main():
    root = tk.Tk()
    CalculatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()