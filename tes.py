# logic_editor.py
import tkinter as tk
from tkinter import ttk
import itertools

GATE_W = 100
GATE_H = 56

# Цвета
GREEN_INPUT = "#d9ffd9"
GREEN_FINAL = "#c4ffc4"
BLUE_OP = "#d9e5ff"
TOOLBAR_BG = "#e8e8e8"
BTN_BG = "#f2f2f2"

class Gate:
    def __init__(self, gtype, x, y):
        self.type = gtype
        self.x = x
        self.y = y
        self.w = GATE_W
        self.h = GATE_H
        self.output = 0

        if gtype.startswith("IN"):
            self.inputs = []
        elif gtype == "OUT":
            self.inputs = [0]
        elif gtype == "NOT":
            self.inputs = [0]
        else:
            self.inputs = [0, 0]

    def contains(self, px, py):
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h

    def center_out(self):
        return (self.x + self.w, self.y + self.h / 2)

    def input_pos(self, i):
        n = max(1, len(self.inputs))
        py = self.y + (i + 1) * (self.h / (n + 1))
        return (self.x, py)

    def logic(self):
        t = self.type
        if t.startswith("IN"):
            return self.output
        ins = self.inputs

        if t == "OUT":
            self.output = ins[0] if ins else 0
        elif t == "AND":
            self.output = ins[0] & ins[1]
        elif t == "OR":
            self.output = ins[0] | ins[1]
        elif t == "XOR":
            self.output = ins[0] ^ ins[1]
        elif t == "NOT":
            self.output = int(not ins[0])
        elif t == "NAND":
            self.output = int(not (ins[0] & ins[1]))
        elif t == "NOR":
            self.output = int(not (ins[0] | ins[1]))
        return self.output


class LogicEditor:
    def __init__(self, root):
        self.root = root
        root.title("Logic Editor")

        self.main = tk.PanedWindow(root, orient=tk.HORIZONTAL)
        self.main.pack(fill=tk.BOTH, expand=True)

        # ----------- LEFT PANEL -----------
        left_frame = tk.Frame(self.main)
        self.main.add(left_frame, stretch="always")

        # ----------- BEAUTIFUL TOOLBAR -----------
        toolbar = tk.Frame(left_frame, bg=TOOLBAR_BG, height=60)
        toolbar.pack(fill=tk.X)

        def add_button(text, cmd):
            btn = tk.Button(
                toolbar, text=text, command=cmd,
                bg=BTN_BG, relief="raised", bd=2,
                padx=10, pady=4
            )
            btn.pack(side=tk.LEFT, padx=5, pady=6)
            return btn

        add_button("Вход", self.add_input)
        add_button("Выход", lambda: self.add_gate("OUT"))

        for op in ("AND", "OR", "XOR", "NOT", "NAND", "NOR"):
            add_button(op, lambda o=op: self.add_gate(o))

        add_button("Simulate", self.simulate)
        add_button("Clear", self.clear)

        # ----------- CANVAS -----------
        self.canvas = tk.Canvas(left_frame, bg="white")
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # ----------- RIGHT PANEL (Truth Table) -----------
        right_frame = tk.Frame(self.main, width=330)
        self.main.add(right_frame)

        self.tree = ttk.Treeview(right_frame, show="headings")
        self.tree.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        # model
        self.gates = []
        self.wires = []

        # state
        self.pending_from = None
        self.clicked_gate = None
        self.drag_start = None
        self.has_moved = False

        # events
        self.canvas.bind("<ButtonPress-1>", self.on_down)
        self.canvas.bind("<B1-Motion>", self.on_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_up)
        self.canvas.bind("<Double-1>", self.on_double)

        self.redraw()

    # ---------- GATE LOGIC ----------
    def add_gate(self, t):
        g = Gate(t, 80, 80 + len(self.gates) * 70)
        self.gates.append(g)
        self.redraw()

    def add_input(self):
        existing = [g for g in self.gates if g.type.startswith("IN")]
        if len(existing) >= 3:
            return
        name = f"IN{len(existing)+1}"
        g = Gate(name, 40, 40 + len(existing) * 70)
        self.gates.append(g)
        self.redraw()

    def clear(self):
        self.gates.clear()
        self.wires.clear()
        self.pending_from = None
        self.redraw()
        self.update_truth()

    # ---------- MOUSE ----------
    def find_gate(self, x, y):
        for g in reversed(self.gates):
            if g.contains(x, y):
                return g
        return None

    def on_down(self, e):
        self.clicked_gate = self.find_gate(e.x, e.y)
        self.drag_start = (e.x, e.y)
        self.has_moved = False

    def on_move(self, e):
        if not self.clicked_gate:
            return
        dx = e.x - self.drag_start[0]
        dy = e.y - self.drag_start[1]
        if abs(dx) > 4 or abs(dy) > 4:
            self.has_moved = True
            g = self.clicked_gate
            g.x += dx
            g.y += dy
            self.drag_start = (e.x, e.y)
            self.redraw()

    def on_up(self, e):
        g2 = self.find_gate(e.x, e.y)
        if self.has_moved:
            self.clicked_gate = None
            return

        if not self.pending_from:
            self.pending_from = self.clicked_gate
            self.clicked_gate = None
            self.redraw()
            return

        if self.pending_from and g2 and self.pending_from is not g2:
            src = self.pending_from
            dst = g2

            if dst.type.startswith("IN"):
                self.pending_from = None
                self.clicked_gate = None
                self.redraw()
                return

            free = None
            for i in range(len(dst.inputs)):
                used = any(d is dst and idx == i for (_, d, idx) in self.wires)
                if not used:
                    free = i
                    break

            if free is not None:
                self.wires.append((src, dst, free))
                self.simulate(update_table=False)

        self.pending_from = None
        self.clicked_gate = None
        self.redraw()

    def on_double(self, e):
        g = self.find_gate(e.x, e.y)
        if g and g.type.startswith("IN"):
            g.output ^= 1
            self.simulate(update_table=False)
            self.redraw()
            self.update_truth()

    # ---------- SIMULATION ----------
    def propagate_once(self):
        for src, dst, idx in self.wires:
            dst.inputs[idx] = src.output
        for g in self.gates:
            g.logic()

    def simulate(self, update_table=True):
        for _ in range(8):
            self.propagate_once()
        self.redraw()
        if update_table:
            self.update_truth()

    # ---------- TRUTH TABLE ----------
    def update_truth(self):
        inputs = sorted(
            [g for g in self.gates if g.type.startswith("IN")],
            key=lambda g: int(g.type[2:])
        )
        outs = [g for g in self.gates if g.type == "OUT"]

        self.tree.delete(*self.tree.get_children())

        if not inputs or not outs:
            self.tree["columns"] = ("msg",)
            self.tree.heading("msg", text="")
            self.tree.column("msg", anchor="center", width=250)
            self.tree.insert("", "end", values=("Добавьте входы и OUT",))
            return

        cols = [g.type for g in inputs] + [f"OUT{i+1}" for i in range(len(outs))]
        self.tree["columns"] = cols

        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=55, anchor="center")

        import itertools
        for combo in itertools.product([0, 1], repeat=len(inputs)):
            for g, v in zip(inputs, combo):
                g.output = v

            for g in self.gates:
                if not g.type.startswith("IN"):
                    g.inputs = [0] * len(g.inputs)

            for _ in range(8):
                self.propagate_once()

            row = combo + tuple(g.output for g in outs)
            self.tree.insert("", "end", values=row)

    # ---------- DRAW ----------
    def redraw(self):
        self.canvas.delete("all")

        # Wires
        for src, dst, idx in self.wires:
            x1, y1 = src.center_out()
            x2, y2 = dst.input_pos(idx)
            mx = (x1 + x2) / 2
            self.canvas.create_line(x1, y1, mx, y1, mx, y2, x2, y2,
                                    width=2, fill="#222", smooth=True)
            self.canvas.create_oval(x1-4, y1-4, x1+4, y1+4, fill="#222")
            self.canvas.create_oval(x2-4, y2-4, x2+4, y2+4, fill="#222")

        # Highlight
        if self.pending_from:
            g = self.pending_from
            self.canvas.create_rectangle(
                g.x-4, g.y-4, g.x+g.w+4, g.y+g.h+4,
                outline="#ff8800", width=2
            )

        # Gates
        for g in self.gates:
            if g.type.startswith("IN"):
                color = GREEN_INPUT
            elif g.type == "OUT":
                color = GREEN_FINAL
            else:
                color = BLUE_OP

            self.canvas.create_rectangle(g.x, g.y, g.x+g.w, g.y+g.h,
                                         fill=color, outline="#333")

            self.canvas.create_text(g.x+g.w/2, g.y+12,
                                    text=g.type, font=("Arial", 10, "bold"))

            for i in range(len(g.inputs)):
                px, py = g.input_pos(i)
                fill = "#2ecc71" if g.inputs[i] else "white"
                self.canvas.create_oval(px-6, py-6, px+6, py+6,
                                        fill=fill, outline="#222")

            ox, oy = g.center_out()
            out_fill = "#2ecc71" if g.output else "white"
            self.canvas.create_oval(ox-6, oy-6, ox+6, oy+6,
                                    fill=out_fill, outline="#222")

        self.update_truth()


if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("1280x760")
    LogicEditor(root)
    root.mainloop()
