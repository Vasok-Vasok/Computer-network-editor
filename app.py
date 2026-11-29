import math
import tkinter as tk
from tkinter import simpledialog, messagebox

from models import Node, Link
from file_io import load_data_from_file
from algorithms import (
    get_node_by_id,
    get_distance,
    build_prim_tree,
    find_shortest_path,
    calculate_path_distance,
    calculate_traffic_flows,
)
from dialogs import (
    THEME,
    make_dark_button,
    open_capacity_selector,
    open_matrix_editor,
    show_flows_report,
    show_delays_report,
    show_route_delays_report,
    show_cable_cost_report,
)


class NetworkTopologyApp:
    def __init__(self, root, filename):
        self.root = root
        self.root.title("Редактор топологии сети")
        self.root.geometry("1260x780")
        self.root.minsize(1040, 660)
        self.root.configure(bg=THEME["bg_main"])

        self.packet_size, self.nodes, self.matrix, self.links = load_data_from_file(filename)
        self._sync_matrix()

        self.highlighted_path_links = []
        self.current_path_nodes = []

        self.node_radius = 25
        self.selected_node = None
        self.selected_link = None
        self.dragged_node = None
        self.right_click_coords = (0, 0)
        self.context_node = None

        self._setup_ui()
        self._setup_bindings()
        self._refresh_all()

    def _setup_ui(self):
        # Нижняя строка состояния
        self.status_bar = tk.Frame(
            self.root, bg=THEME["bg_panel"], height=30,
            highlightthickness=1, highlightbackground=THEME["border"]
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_left = tk.Label(
            self.status_bar, text="", bg=THEME["bg_panel"],
            fg=THEME["text_main"], font=("Segoe UI", 9), padx=12
        )
        self.status_left.pack(side=tk.LEFT)

        self.status_alert = tk.Label(
            self.status_bar, text="", bg=THEME["bg_panel"],
            fg=THEME["success"], font=("Segoe UI", 9, "bold"), padx=10
        )
        self.status_alert.pack(side=tk.LEFT)

        self.status_hint = tk.Label(
            self.status_bar,
            text="ЛКМ узел: Дейкстра / двигать  |  ЛКМ канал: инспектор  |  ПКМ: меню",
            bg=THEME["bg_panel"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 8),
            padx=12,
        )
        self.status_hint.pack(side=tk.RIGHT)

        # Основная трехколоночная область
        self.main_area = tk.Frame(self.root, bg=THEME["bg_main"])
        self.main_area.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self._build_left_sidebar()
        self._build_right_inspector()
        self._build_center_canvas()

        # Контекстное меню ПКМ
        self.menu = tk.Menu(
            self.root, tearoff=0,
            bg=THEME["bg_panel"], fg=THEME["text_main"],
            activebackground=THEME["accent"], activeforeground="#ffffff"
        )
        self.menu.add_command(label="Добавить узел", command=self.add_node)
        self.menu.add_command(label="Удалить узел", command=self.delete_node)
        self.menu.add_separator()
        self.menu.add_command(label="Соединить с...", command=self.add_link)
        self.menu.add_command(label="Удалить связи узла", command=self.delete_links)

    def _build_left_sidebar(self):
        self.left_panel = tk.Frame(
            self.main_area, bg=THEME["bg_panel"], width=215,
            highlightthickness=1, highlightbackground=THEME["border"]
        )
        self.left_panel.pack(side=tk.LEFT, fill=tk.Y)
        self.left_panel.pack_propagate(False)

        tk.Label(
            self.left_panel,
            text="УПРАВЛЕНИЕ СЕТЬЮ",
            bg=THEME["bg_panel"],
            fg=THEME["link_selected"],
            font=("Segoe UI", 10, "bold"),
            pady=12,
        ).pack(fill=tk.X)

        self._add_sidebar_section("ТОПОЛОГИЯ", [
            ("Дерево (Прима)", self.generate_tree_prim, False),
            ("Матрица нагрузки", self.open_matrix, False),
        ])

        self._add_sidebar_section("РАСЧЕТЫ", [
            ("Рассчитать потоки", self.calculate_network, True),
            ("Выбрать ПС канала", self.open_capacity_dialog, False),
        ])

        self._add_sidebar_section("ОТЧЕТЫ", [
            ("Отчет по каналам", lambda: show_flows_report(self.root, self.nodes, self.links), False),
            ("Задержки каналов", lambda: show_delays_report(self.root, self.nodes, self.links, self.packet_size), False),
            ("Задержки маршрутов", self.open_route_delays, False),
            ("Стоимость кабеля", lambda: show_cable_cost_report(self.root, self.nodes, self.links), False),
        ])

    def _add_sidebar_section(self, title, buttons):
        section = tk.Frame(self.left_panel, bg=THEME["bg_panel"], padx=12, pady=6)
        section.pack(fill=tk.X)

        tk.Label(
            section,
            text=title,
            bg=THEME["bg_panel"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(4, 6))

        for text, cmd, is_accent in buttons:
            btn = make_dark_button(section, text, cmd, accent=is_accent)
            btn.pack(fill=tk.X, pady=3)

        tk.Frame(self.left_panel, bg=THEME["border"], height=1).pack(fill=tk.X, padx=12, pady=6)

    def _build_center_canvas(self):
        self.canvas_frame = tk.Frame(self.main_area, bg=THEME["bg_canvas"])
        self.canvas_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            self.canvas_frame, bg=THEME["bg_canvas"], highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Плашка маршрута Дейкстры в правом верхнем углу холста
        self.info_label = tk.Label(
            self.canvas,
            text="",
            bg=THEME["bg_card"],
            fg=THEME["text_main"],
            font=("Segoe UI", 9, "bold"),
            justify=tk.LEFT,
            padx=12,
            pady=8,
            highlightthickness=1,
            highlightbackground=THEME["link_dijkstra"],
        )
        self.info_label.place_forget()

    def _build_right_inspector(self):
        self.right_panel = tk.Frame(
            self.main_area, bg=THEME["bg_panel"], width=295,
            highlightthickness=1, highlightbackground=THEME["border"]
        )
        self.right_panel.pack(side=tk.RIGHT, fill=tk.Y)
        self.right_panel.pack_propagate(False)

        tk.Label(
            self.right_panel,
            text="ИНСПЕКТОР КАНАЛА",
            bg=THEME["bg_panel"],
            fg=THEME["link_selected"],
            font=("Segoe UI", 10, "bold"),
            pady=12,
        ).pack(fill=tk.X)

        # Карточка параметров выбранного канала
        self.insp_card = tk.Frame(
            self.right_panel, bg=THEME["bg_card"], padx=12, pady=12,
            highlightthickness=1, highlightbackground=THEME["border"]
        )
        self.insp_card.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

        # Заголовок канала и бейдж статуса
        header_row = tk.Frame(self.insp_card, bg=THEME["bg_card"])
        header_row.pack(fill=tk.X, pady=(0, 8))

        self.insp_title_lbl = tk.Label(
            header_row, text="Канал не выбран", bg=THEME["bg_card"],
            fg=THEME["text_main"], font=("Segoe UI", 10, "bold"), anchor="w"
        )
        self.insp_title_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.insp_status_lbl = tk.Label(
            header_row, text="", bg=THEME["bg_card"],
            fg=THEME["text_muted"], font=("Segoe UI", 8, "bold"), padx=6, pady=2
        )
        self.insp_status_lbl.pack(side=tk.RIGHT)

        self.insp_hint_lbl = tk.Label(
            self.insp_card,
            text="Кликните ЛКМ по любому каналу\nна схеме, чтобы посмотреть его\nметрики и изменить ПС.",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9),
            justify=tk.LEFT,
            anchor="w",
        )
        self.insp_hint_lbl.pack(fill=tk.X, pady=6)

        # Контейнер метрик канала (показывается, когда канал выбран)
        self.insp_details_frame = tk.Frame(self.insp_card, bg=THEME["bg_card"])

        self.insp_length_lbl = self._add_metric_row(self.insp_details_frame, "Длина (L):")
        self.insp_traffic_lbl = self._add_metric_row(self.insp_details_frame, "Поток (T):")
        self.insp_delay_lbl = self._add_metric_row(self.insp_details_frame, "Задержка:")

        tk.Frame(self.insp_details_frame, bg=THEME["border"], height=1).pack(fill=tk.X, pady=10)

        tk.Label(
            self.insp_details_frame,
            text="Пропускная способность (C):",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill=tk.X)

        edit_row = tk.Frame(self.insp_details_frame, bg=THEME["bg_card"])
        edit_row.pack(fill=tk.X, pady=(5, 6))

        self.cap_entry = tk.Entry(
            edit_row,
            font=("Consolas", 10),
            bg=THEME["bg_input"],
            fg=THEME["text_main"],
            insertbackground=THEME["text_main"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=THEME["border"],
            highlightcolor=THEME["accent"],
            width=10,
        )
        self.cap_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
        self.cap_entry.bind("<Return>", lambda e: self.apply_inspector_capacity())

        self.btn_apply_cap = make_dark_button(
            edit_row, "Применить", self.apply_inspector_capacity, accent=True
        )
        self.btn_apply_cap.pack(side=tk.RIGHT, padx=(6, 0))

        self.btn_apply_rec = make_dark_button(
            self.insp_details_frame, "Применить рек. (×1.2)", self.apply_recommended_capacity
        )
        self.btn_apply_rec.pack(fill=tk.X, pady=(2, 8))

        tk.Label(
            self.insp_details_frame,
            text="Состав потока:",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill=tk.X, pady=(4, 4))

        flows_box = tk.Frame(self.insp_details_frame, bg=THEME["bg_input"])
        flows_box.pack(fill=tk.BOTH, expand=True)

        flows_scroll = tk.Scrollbar(flows_box)
        flows_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.insp_flows_text = tk.Text(
            flows_box,
            height=7,
            font=("Consolas", 8),
            bg=THEME["bg_input"],
            fg=THEME["text_main"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=THEME["border"],
            padx=6,
            pady=6,
            yscrollcommand=flows_scroll.set,
            state=tk.DISABLED,
        )
        self.insp_flows_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        flows_scroll.config(command=self.insp_flows_text.yview)

        # Нижняя карточка: Сводка сети
        self.summary_card = tk.Frame(
            self.right_panel, bg=THEME["bg_card"], padx=12, pady=10,
            highlightthickness=1, highlightbackground=THEME["border"]
        )
        self.summary_card.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(0, 10))

        tk.Label(
            self.summary_card,
            text="СВОДКА СЕТИ",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 6))

        self.sum_cable_lbl = self._add_metric_row(self.summary_card, "Общая длина кабеля:")
        self.sum_overload_lbl = self._add_metric_row(self.summary_card, "Перегрузок:")
        self.sum_delay_lbl = self._add_metric_row(self.summary_card, "Средняя задержка:")

    def _add_metric_row(self, parent, label_text):
        row = tk.Frame(parent, bg=THEME["bg_card"])
        row.pack(fill=tk.X, pady=2)

        tk.Label(
            row, text=label_text, bg=THEME["bg_card"],
            fg=THEME["text_muted"], font=("Segoe UI", 9), anchor="w"
        ).pack(side=tk.LEFT)

        val_lbl = tk.Label(
            row, text="—", bg=THEME["bg_card"],
            fg=THEME["text_main"], font=("Consolas", 9, "bold"), anchor="e"
        )
        val_lbl.pack(side=tk.RIGHT)
        return val_lbl

    def _setup_bindings(self):
        self.canvas.bind("<Button-1>", self.on_left_click)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_left_release)
        self.canvas.bind("<Button-3>", self.on_right_click)
        self.canvas.bind("<Configure>", lambda e: self.draw_network())

    def _refresh_all(self, reset_entry=True):
        if self.selected_link not in self.links:
            self.selected_link = None
        self.draw_network()
        self._update_inspector(reset_entry=reset_entry)
        self._update_summary_and_status()

    def _update_inspector(self, reset_entry=True):
        link = self.selected_link
        if not link:
            self.insp_title_lbl.config(text="Канал не выбран")
            self.insp_status_lbl.config(text="", bg=THEME["bg_card"])
            self.insp_details_frame.pack_forget()
            self.insp_hint_lbl.pack(fill=tk.X, pady=6)
            return

        n1 = get_node_by_id(self.nodes, link.v1)
        n2 = get_node_by_id(self.nodes, link.v2)
        if not n1 or not n2:
            self.selected_link = None
            self._update_inspector()
            return

        self.insp_hint_lbl.pack_forget()
        self.insp_details_frame.pack(fill=tk.BOTH, expand=True)

        self.insp_title_lbl.config(text=f"{n1.name} <-> {n2.name}")

        overloaded = link.is_overloaded()
        if overloaded:
            self.insp_status_lbl.config(text="ПЕРЕГРУЗКА", bg=THEME["danger"], fg="#ffffff")
        elif link.traffic > 0:
            self.insp_status_lbl.config(text="НОРМА", bg="#166534", fg="#dcfce7")
        else:
            self.insp_status_lbl.config(text="ПУСТ", bg=THEME["btn_bg"], fg=THEME["text_muted"])

        dist = int(get_distance(n1, n2))
        self.insp_length_lbl.config(text=f"{dist} px")
        self.insp_traffic_lbl.config(text=f"{int(link.traffic)} ед.")

        if link.traffic <= 0:
            self.insp_delay_lbl.config(text="0.00 мс", fg=THEME["text_muted"])
        elif overloaded:
            self.insp_delay_lbl.config(text="Перегрузка", fg=THEME["danger"])
        else:
            delay_val = self.packet_size / (link.capacity - link.traffic)
            self.insp_delay_lbl.config(text=f"{delay_val:.2f} мс", fg=THEME["success"])

        if reset_entry:
            self.cap_entry.delete(0, tk.END)
            cap_str = str(int(link.capacity)) if float(link.capacity).is_integer() else str(link.capacity)
            self.cap_entry.insert(0, cap_str)

        rec_cap = link.recommended_capacity()
        self.btn_apply_rec.config(text=f"Применить рек. (×1.2): {rec_cap}")

        self.insp_flows_text.config(state=tk.NORMAL)
        self.insp_flows_text.delete("1.0", tk.END)
        if link.flows_detail:
            for item in link.flows_detail:
                self.insp_flows_text.insert(tk.END, f"• {item}\n")
        else:
            self.insp_flows_text.insert(tk.END, "Нет активных потоков.\nНажмите «Рассчитать потоки».")
        self.insp_flows_text.config(state=tk.DISABLED)

    def _update_summary_and_status(self):
        total_length = 0
        overloaded_count = 0
        active_delays = []

        for link in self.links:
            n1 = get_node_by_id(self.nodes, link.v1)
            n2 = get_node_by_id(self.nodes, link.v2)
            if n1 and n2:
                total_length += int(get_distance(n1, n2))

            if link.is_overloaded():
                overloaded_count += 1
            elif link.traffic > 0:
                active_delays.append(self.packet_size / (link.capacity - link.traffic))

        self.sum_cable_lbl.config(text=f"{total_length} px")

        if overloaded_count > 0:
            self.sum_overload_lbl.config(text=str(overloaded_count), fg=THEME["danger"])
            self.sum_delay_lbl.config(text="Перегрузка", fg=THEME["danger"])
            self.status_alert.config(text=f"Перегрузок: {overloaded_count}", fg=THEME["danger"])
        else:
            self.sum_overload_lbl.config(text="0", fg=THEME["success"])
            if active_delays:
                avg_d = sum(active_delays) / len(active_delays)
                self.sum_delay_lbl.config(text=f"{avg_d:.2f} мс", fg=THEME["link_selected"])
            else:
                self.sum_delay_lbl.config(text="—", fg=THEME["text_muted"])
            self.status_alert.config(text="Сеть в норме", fg=THEME["success"])

        self.status_left.config(
            text=f"Узлов: {len(self.nodes)}   |   Каналов: {len(self.links)}   |   Кабель: {total_length} px"
        )

    def apply_inspector_capacity(self):
        if not self.selected_link:
            return
        raw = self.cap_entry.get().strip().replace(",", ".")
        try:
            new_cap = float(raw)
            if new_cap <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите положительное число для пропускной способности.")
            return

        self.selected_link.capacity = new_cap
        self._refresh_all(reset_entry=True)

    def apply_recommended_capacity(self):
        if not self.selected_link:
            return
        self.selected_link.capacity = float(self.selected_link.recommended_capacity())
        self._refresh_all(reset_entry=True)

    def _sync_matrix(self):
        n = len(self.nodes)
        while len(self.matrix) < n:
            self.matrix.append([0.0] * n)
        if len(self.matrix) > n:
            del self.matrix[n:]

        for i in range(n):
            while len(self.matrix[i]) < n:
                self.matrix[i].append(0.0)
            if len(self.matrix[i]) > n:
                del self.matrix[i][n:]
            self.matrix[i][i] = 0.0

    def open_matrix(self):
        self._sync_matrix()
        open_matrix_editor(self.root, self.nodes, self.matrix)

    def open_capacity_dialog(self):
        open_capacity_selector(self.root, self.nodes, self.links, self._refresh_all)

    def open_route_delays(self):
        self._sync_matrix()
        show_route_delays_report(self.root, self.nodes, self.links, self.matrix, self.packet_size)

    def generate_tree_prim(self):
        if not self.nodes:
            return
        self.links = build_prim_tree(self.nodes, default_capacity=50.0)
        self.highlighted_path_links.clear()
        self.current_path_nodes.clear()
        self.selected_link = None
        self.info_label.place_forget()
        self._refresh_all()

    def run_dijkstra(self, start_node, end_node):
        path = find_shortest_path(self.nodes, self.links, start_node.node_id, end_node.node_id)
        self.highlighted_path_links = []
        self.current_path_nodes = path

        if len(path) < 2:
            messagebox.showinfo("Маршрут", f"Нет пути между узлами {start_node.node_id} и {end_node.node_id}.")
            self.info_label.place_forget()
            return

        for i in range(len(path) - 1):
            u_id, v_id = path[i], path[i + 1]
            for link in self.links:
                if (link.v1 == u_id and link.v2 == v_id) or (link.v1 == v_id and link.v2 == u_id):
                    self.highlighted_path_links.append(link.link_id)
                    break

        self._update_path_label()

    def _update_path_label(self):
        total_distance = calculate_path_distance(self.nodes, self.current_path_nodes)
        path_names = [get_node_by_id(self.nodes, nid).name for nid in self.current_path_nodes]
        path_str = " -> ".join(path_names)
        self.info_label.config(text=f"Маршрут Дейкстры\nПуть: {path_str}\nРасстояние: {int(total_distance)} px")
        self.info_label.place(relx=0.98, rely=0.02, anchor="ne")

    def calculate_network(self):
        if not self.nodes or not self.links:
            return

        self._sync_matrix()
        has_unreachable, overloaded = calculate_traffic_flows(self.nodes, self.links, self.matrix)

        if has_unreachable:
            messagebox.showwarning("Внимание", "Не для всех узлов найден маршрут. Сеть не является связной!")

        self.highlighted_path_links.clear()
        self.info_label.place_forget()

        # Если есть перегрузка и ничего не выбрано, сразу покажем первый перегруженный канал в Инспекторе
        if overloaded and (self.selected_link is None or not self.selected_link.is_overloaded()):
            self.selected_link = overloaded[0]

        self._refresh_all()

        if overloaded:
            messagebox.showwarning(
                "Перегрузка сети",
                f"Обнаружено перегруженных каналов: {len(overloaded)} шт. (выделены красным).\n"
                f"Увеличьте их пропускную способность в панели Инспектора справа.",
            )

    def get_node_at(self, x, y):
        for node in self.nodes:
            if math.hypot(node.x - x, node.y - y) <= self.node_radius:
                return node
        return None

    def get_link_at(self, x, y):
        for link in self.links:
            n1 = get_node_by_id(self.nodes, link.v1)
            n2 = get_node_by_id(self.nodes, link.v2)
            if not n1 or not n2:
                continue

            mid_x, mid_y = (n1.x + n2.x) / 2, (n1.y + n2.y) / 2
            if abs(x - mid_x) <= 60 and abs(y - mid_y) <= 14:
                return link

            dx, dy = n2.x - n1.x, n2.y - n1.y
            seg_len_sq = dx * dx + dy * dy
            if seg_len_sq == 0:
                continue
            t = max(0.0, min(1.0, ((x - n1.x) * dx + (y - n1.y) * dy) / seg_len_sq))
            proj_x = n1.x + t * dx
            proj_y = n1.y + t * dy
            if math.hypot(x - proj_x, y - proj_y) <= 8:
                return link
        return None

    def _draw_grid(self):
        w = max(self.canvas.winfo_width(), 900)
        h = max(self.canvas.winfo_height(), 700)
        step = 40
        for x in range(0, w, step):
            self.canvas.create_line(x, 0, x, h, fill=THEME["grid_line"], width=1)
        for y in range(0, h, step):
            self.canvas.create_line(0, y, w, y, fill=THEME["grid_line"], width=1)

    def draw_network(self):
        self.canvas.delete("all")
        self._draw_grid()

        # Отрисовка каналов
        for link in self.links:
            n1 = get_node_by_id(self.nodes, link.v1)
            n2 = get_node_by_id(self.nodes, link.v2)
            if not n1 or not n2:
                continue

            overloaded = link.is_overloaded()
            is_selected = link == self.selected_link

            if link.link_id in self.highlighted_path_links:
                color, width = THEME["link_dijkstra"], 5
            elif overloaded:
                color, width = THEME["link_overload"], 4
            elif is_selected:
                color, width = THEME["link_selected"], 4
            else:
                color, width = THEME["link_normal"], 2.5

            if is_selected and not overloaded and link.link_id not in self.highlighted_path_links:
                self.canvas.create_line(n1.x, n1.y, n2.x, n2.y, width=8, fill="#1e3a5f")
            elif is_selected and overloaded:
                self.canvas.create_line(n1.x, n1.y, n2.x, n2.y, width=8, fill="#5f1e24")

            self.canvas.create_line(n1.x, n1.y, n2.x, n2.y, width=width, fill=color)

            mid_x, mid_y = (n1.x + n2.x) / 2, (n1.y + n2.y) / 2
            dist = int(get_distance(n1, n2))
            text_info = f"L:{dist} | C:{int(link.capacity)}"
            if link.traffic > 0:
                text_info += f" | T:{int(link.traffic)}"

            bg_width = max(44, len(text_info) * 3.7)
            if overloaded:
                outline_color = THEME["link_overload"]
                text_color = "#fca5a5"
            elif is_selected:
                outline_color = THEME["link_selected"]
                text_color = "#bae6fd"
            elif link.link_id in self.highlighted_path_links:
                outline_color = THEME["link_dijkstra"]
                text_color = "#bbf7d0"
            else:
                outline_color = THEME["border"]
                text_color = THEME["text_main"]

            self.canvas.create_rectangle(
                mid_x - bg_width, mid_y - 11, mid_x + bg_width, mid_y + 11,
                fill=THEME["bg_panel"], outline=outline_color, width=1.5 if is_selected else 1
            )
            self.canvas.create_text(
                mid_x, mid_y, text=text_info, fill=text_color, font=("Consolas", 8, "bold")
            )

        # Отрисовка узлов
        for node in self.nodes:
            is_sel = node == self.selected_node
            fill_color = THEME["node_selected"] if is_sel else THEME["node_fill"]
            outline_color = THEME["link_selected"] if is_sel else THEME["node_outline"]

            # Легкая тень
            self.canvas.create_oval(
                node.x - self.node_radius + 2, node.y - self.node_radius + 3,
                node.x + self.node_radius + 2, node.y + self.node_radius + 3,
                fill="#0f1117", outline=""
            )
            self.canvas.create_oval(
                node.x - self.node_radius, node.y - self.node_radius,
                node.x + self.node_radius, node.y + self.node_radius,
                fill=fill_color, outline=outline_color, width=2.5 if is_sel else 2
            )

            # Центральная точка узла
            self.canvas.create_oval(
                node.x - 3, node.y - 3, node.x + 3, node.y + 3,
                fill=THEME["danger"], outline=THEME["danger"]
            )

            self.canvas.create_text(
                node.x, node.y - 13, text=str(node.node_id),
                fill="#ffffff", font=("Segoe UI", 9, "bold")
            )
            self.canvas.create_text(
                node.x, node.y + 12, text=node.name,
                fill=THEME["text_main"], font=("Segoe UI", 8)
            )
            self.canvas.create_text(
                node.x, node.y + 36, text=f"R: {int(node.capacity)}",
                fill=THEME["text_muted"], font=("Consolas", 7)
            )

    def on_left_click(self, event):
        node = self.get_node_at(event.x, event.y)
        if node:
            self.dragged_node = node
            if self.selected_node and self.selected_node != node:
                self.run_dijkstra(self.selected_node, node)
                self.selected_node = None
            else:
                self.selected_node = node
                self.highlighted_path_links = []
                self.info_label.place_forget()
            self.draw_network()
            return

        clicked_link = self.get_link_at(event.x, event.y)
        if clicked_link:
            self.selected_link = clicked_link
            self.selected_node = None
            self._refresh_all(reset_entry=True)
            return

        self.selected_node = None
        self.selected_link = None
        self.highlighted_path_links = []
        self.info_label.place_forget()
        self._refresh_all()

    def on_mouse_drag(self, event):
        if self.dragged_node:
            self.dragged_node.x = event.x
            self.dragged_node.y = event.y
            if self.highlighted_path_links and self.current_path_nodes:
                self._update_path_label()
            self._refresh_all(reset_entry=False)

    def on_left_release(self, event):
        self.dragged_node = None

    def on_right_click(self, event):
        self.right_click_coords = (event.x, event.y)
        self.context_node = self.get_node_at(event.x, event.y)

        if self.context_node:
            self.menu.entryconfig("Добавить узел", state="disabled")
            self.menu.entryconfig("Удалить узел", state="normal")
            can_connect = self.selected_node and self.selected_node != self.context_node
            self.menu.entryconfig("Соединить с...", state="normal" if can_connect else "disabled")
            self.menu.entryconfig("Удалить связи узла", state="normal")
        else:
            self.menu.entryconfig("Добавить узел", state="normal")
            self.menu.entryconfig("Удалить узел", state="disabled")
            self.menu.entryconfig("Соединить с...", state="disabled")
            self.menu.entryconfig("Удалить связи узла", state="disabled")

        self.menu.tk_popup(event.x_root, event.y_root)

    def add_node(self):
        new_id = max([n.node_id for n in self.nodes] + [0]) + 1
        name = simpledialog.askstring("Новый узел", "Введите имя узла:")
        if name:
            capacity = simpledialog.askfloat("Новый узел", "Пропускная способность маршрутизатора:", initialvalue=5000)
            if capacity:
                new_node = Node(new_id, name, self.right_click_coords[0], self.right_click_coords[1], capacity)
                self.nodes.append(new_node)
                self._sync_matrix()
                self._refresh_all()

    def delete_node(self):
        if self.context_node:
            idx = self.nodes.index(self.context_node)
            self.links = [
                l for l in self.links
                if l.v1 != self.context_node.node_id and l.v2 != self.context_node.node_id
            ]
            self.nodes.pop(idx)

            if idx < len(self.matrix):
                self.matrix.pop(idx)
                for row in self.matrix:
                    if idx < len(row):
                        row.pop(idx)

            if self.selected_node == self.context_node:
                self.selected_node = None
            self.highlighted_path_links.clear()
            self.info_label.place_forget()
            self._refresh_all()

    def add_link(self):
        if self.selected_node and self.context_node and self.selected_node != self.context_node:
            exists = any(
                (l.v1 == self.selected_node.node_id and l.v2 == self.context_node.node_id) or
                (l.v2 == self.selected_node.node_id and l.v1 == self.context_node.node_id)
                for l in self.links
            )
            if exists:
                messagebox.showinfo("Связь", "Эти узлы уже соединены.")
                return

            cap = simpledialog.askfloat(
                "Новая связь",
                f"Введите пропускную способность канала [{self.selected_node.name} <-> {self.context_node.name}]:",
                initialvalue=50.0,
                minvalue=1.0,
            )
            if cap is not None:
                new_link_id = max([l.link_id for l in self.links] + [0]) + 1
                new_link = Link(new_link_id, self.selected_node.node_id, self.context_node.node_id, cap)
                self.links.append(new_link)
                self.selected_link = new_link
                self._refresh_all()

    def delete_links(self):
        if self.context_node:
            self.links = [
                l for l in self.links
                if l.v1 != self.context_node.node_id and l.v2 != self.context_node.node_id
            ]
            self.highlighted_path_links.clear()
            self.info_label.place_forget()
            self._refresh_all()