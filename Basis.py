"""Ein kleines Snake-Spiel ohne externe Abhaengigkeiten.

Start:
    python main.py

Optionaler Schnelltest (ohne GUI):
    python main.py --self-test
"""

import random
import sys
import tkinter as tk
from dataclasses import dataclass

GRID_WIDTH = 20
GRID_HEIGHT = 20
CELL_SIZE = 24
TICK_MS = 240
SNAKE_COLOR_PAIRS = [
    ("#FF0000", "#22C55E"),  # Rot -> Gruen
    ("#3B82F6", "#F97316"),  # Blau -> Orange
    ("#20B2BA", "#F59E0B"),  # Tuerkis -> Amber
    ("#8B5CF6", "#FACC15"),  # Lila -> Gelb
]
SNAKE_COLOR_NAMES = ["Rot/Gruen", "Blau/Orange", "Tuerkis/Amber", "Lila/Gelb"]
COLOR_NAME_TO_INDEX = {name: idx for idx, name in enumerate(SNAKE_COLOR_NAMES)}
GAME_MODES = ("Klassisch", "Portale")


@dataclass(frozen=True)
class Point:
    x: int
    y: int


DIRECTIONS = {
    "Up": Point(0, -1),
    "Down": Point(0, 1),
    "Left": Point(-1, 0),
    "Right": Point(1, 0),
}

OPPOSITE = {
    "Up": "Down",
    "Down": "Up",
    "Left": "Right",
    "Right": "Left",
}


class SnakeGame:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Snake")

        self.mode = "Klassisch"
        self.color_index = 2
        self.snake_head_color, self.background_color = SNAKE_COLOR_PAIRS[self.color_index]
        self.snake_body_color = self._shade_color(self.snake_head_color, 0.88)
        self.menu_window = None

        width_px = GRID_WIDTH * CELL_SIZE
        height_px = GRID_HEIGHT * CELL_SIZE
        self.canvas = tk.Canvas(root, width=width_px, height=height_px, bg=self.background_color, highlightthickness=0)
        self.canvas.pack()

        self.status = tk.Label(root, text="Punkte: 0", anchor="w")
        self.status.pack(fill="x")

        self.running = False
        self.score = 0
        self.direction = "Right"
        self.pending_direction = "Right"

        self._reset_round()

        self.root.bind("<KeyPress>", self._on_key)
        self._draw()
        self.status.config(text="Druecke M fuer Start-Menue")
        self._open_start_menu()

    def _reset_round(self):
        self.score = 0
        self.direction = "Right"
        self.pending_direction = "Right"
        center = Point(GRID_WIDTH // 2, GRID_HEIGHT // 2)
        self.snake = [center, Point(center.x - 1, center.y), Point(center.x - 2, center.y)]
        self.food = self._random_food()

    def _status_text(self) -> str:
        return f"Punkte: {self.score} | Modus: {self.mode} | Farbe: C"

    def _open_start_menu(self):
        if self.menu_window is not None and self.menu_window.winfo_exists():
            self.menu_window.lift()
            self.menu_window.focus_force()
            return

        self.menu_window = tk.Toplevel(self.root)
        self.menu_window.title("Start-Menue")
        self.menu_window.resizable(False, False)
        self.menu_window.transient(self.root)
        self.menu_window.grab_set()
        self.menu_window.protocol("WM_DELETE_WINDOW", self.root.destroy)

        tk.Label(self.menu_window, text="Modus").grid(row=0, column=0, padx=8, pady=6, sticky="w")
        self.menu_mode_var = tk.StringVar(value=self.mode)
        tk.OptionMenu(self.menu_window, self.menu_mode_var, *GAME_MODES).grid(row=0, column=1, padx=8, pady=6, sticky="ew")

        tk.Label(self.menu_window, text="Farbschema").grid(row=1, column=0, padx=8, pady=6, sticky="w")
        self.menu_color_var = tk.StringVar(value=SNAKE_COLOR_NAMES[self.color_index])
        tk.OptionMenu(self.menu_window, self.menu_color_var, *SNAKE_COLOR_NAMES).grid(row=1, column=1, padx=8, pady=6, sticky="ew")

        tk.Button(self.menu_window, text="Start", command=self._start_from_menu).grid(row=2, column=0, columnspan=2, padx=8, pady=(6, 10), sticky="ew")

    def _close_start_menu(self):
        if self.menu_window is not None and self.menu_window.winfo_exists():
            self.menu_window.grab_release()
            self.menu_window.destroy()
        self.menu_window = None

    def _start_from_menu(self):
        self.mode = self.menu_mode_var.get()
        self.color_index = COLOR_NAME_TO_INDEX.get(self.menu_color_var.get(), self.color_index)
        self.snake_head_color, self.background_color = SNAKE_COLOR_PAIRS[self.color_index]
        self.snake_body_color = self._shade_color(self.snake_head_color, 0.88)
        self.canvas.config(bg=self.background_color)

        self._reset_round()
        self.running = True
        self._draw()
        self.status.config(text=self._status_text())
        self._close_start_menu()
        self.canvas.focus_set()
        self.root.after(TICK_MS, self._tick, ())

    def _shade_color(self, hex_color: str, factor: float) -> str:
        color = hex_color.lstrip("#")
        r = max(0, min(255, int(int(color[0:2], 16) * factor)))
        g = max(0, min(255, int(int(color[2:4], 16) * factor)))
        b = max(0, min(255, int(int(color[4:6], 16) * factor)))
        return f"#{r:02X}{g:02X}{b:02X}"

    def _cycle_snake_color(self):
        self.color_index = (self.color_index + 1) % len(SNAKE_COLOR_PAIRS)
        self.snake_head_color, self.background_color = SNAKE_COLOR_PAIRS[self.color_index]
        self.snake_body_color = self._shade_color(self.snake_head_color, 0.88)
        self.canvas.config(bg=self.background_color)
        if self.running:
            self.status.config(text=self._status_text())

    def _on_key(self, event: tk.Event):
        key = event.keysym
        if key.lower() == "m" and not self.running:
            self._open_start_menu()
            return

        if key.lower() == "c":
            self._cycle_snake_color()
            self._draw()
            return

        if key not in DIRECTIONS or not self.running:
            return

        # 180-Grad-Drehung innerhalb eines Ticks verhindern.
        if OPPOSITE[key] != self.direction:
            self.pending_direction = key

    def _random_food(self) -> Point:
        free_cells = [
            Point(x, y)
            for x in range(GRID_WIDTH)
            for y in range(GRID_HEIGHT)
            if Point(x, y) not in self.snake
        ]
        return random.choice(free_cells)

    def _tick(self, *_args):
        if not self.running:
            return

        self.direction = self.pending_direction
        delta = DIRECTIONS[self.direction]
        head = self.snake[0]
        new_head = Point(head.x + delta.x, head.y + delta.y)

        if self.mode == "Portale":
            new_head = Point(new_head.x % GRID_WIDTH, new_head.y % GRID_HEIGHT)
            out_of_bounds = False
        else:
            out_of_bounds = not (0 <= new_head.x < GRID_WIDTH and 0 <= new_head.y < GRID_HEIGHT)
        hit_self = new_head in self.snake

        if out_of_bounds or hit_self:
            self.running = False
            self._draw()
            self.status.config(text=f"Game Over - Punkte: {self.score} | M fuer Menue")
            return

        self.snake.insert(0, new_head)
        if new_head == self.food:
            self.score += 1
            self.food = self._random_food()
        else:
            self.snake.pop()

        self._draw()
        self.status.config(text=self._status_text())
        self.root.after(TICK_MS, self._tick, ())

    def _draw(self):
        self.canvas.delete("all")

        # Futter
        self._draw_cell(self.food, fill="#FF0000")

        # Kopf
        self._draw_cell(self.snake[0], fill=self.snake_head_color)

        # Koerper
        for segment in self.snake[1:]:
            self._draw_cell(segment, fill=self.snake_body_color)

    def _draw_cell(self, p: Point, fill: str):
        x0 = p.x * CELL_SIZE
        y0 = p.y * CELL_SIZE
        x1 = x0 + CELL_SIZE
        y1 = y0 + CELL_SIZE
        self.canvas.create_rectangle(x0, y0, x1, y1, fill=fill, outline="#101010")


def run_self_test():
    snake = [Point(3, 3), Point(2, 3), Point(1, 3)]
    delta = DIRECTIONS["Right"]
    new_head = Point(snake[0].x + delta.x, snake[0].y + delta.y)
    assert new_head == Point(4, 3)
    assert OPPOSITE["Left"] == "Right"


def main():
    if "--self-test" in sys.argv:
        run_self_test()
        return

    root = tk.Tk()
    SnakeGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()

