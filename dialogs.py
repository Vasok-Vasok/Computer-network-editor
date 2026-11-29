import tkinter as tk
from tkinter import simpledialog, messagebox
from algorithms import (
    get_node_by_id,
    get_distance,
    calculate_network_delays,
    calculate_route_delays,
    calculate_cable_cost,
)


THEME = {
    "bg_main": "#1e222a",
    "bg_panel": "#252a34",
    "bg_card": "#2c323f",
    "bg_canvas": "#181b22",
    "bg_input": "#1b1f27",
    "grid_line": "#232834",
    "border": "#3a4254",
    "btn_bg": "#323949",
    "btn_hover": "#3f485c",
    "accent": "#3b82f6",
    "accent_hover": "#2563eb",
    "text_main": "#e5e7eb",
    "text_muted": "#9ca3af",
    "link_normal": "#64748b",
    "link_selected": "#38bdf8",
    "link_overload": "#ef4444",
    "link_dijkstra": "#22c55e",
    "node_fill": "#2c3342",
    "node_selected": "#1d4ed8",
    "node_outline": "#94a3b8",
    "success": "#22c55e",
    "danger": "#ef4444",
    "warning": "#f59e0b",
}


def make_dark_button(parent, text, command, accent=False, width=None):
    bg = THEME["accent"] if accent else THEME["btn_bg"]
    hover = THEME["accent_hover"] if accent else THEME["btn_hover"]

    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=THEME["text_main"],
        activebackground=hover,
        activeforeground="#ffffff",
        disabledforeground="#6b7280",
        relief=tk.FLAT,
        bd=0,
        padx=10,
        pady=6,
        cursor="hand2",
        font=("Segoe UI", 9, "bold" if accent else "normal"),
    )
    if width is not None:
        btn.config(width=width)
    return btn


def _create_report_window(parent, title, geometry="560x620"):
    win = tk.Toplevel(parent)
    win.title(title)
    win.geometry(geometry)
    win.configure(bg=THEME["bg_main"])
    return win


def _create_scrolled_text(parent):
    text_frame = tk.Frame(parent, bg=THEME["bg_main"])
    text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

    scrollbar = tk.Scrollbar(text_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    txt = tk.Text(
        text_frame,
        font=("Consolas", 10),
        bg=THEME["bg_input"],
        fg=THEME["text_main"],
        insertbackground=THEME["text_main"],
        relief=tk.FLAT,
        bd=1,
        highlightthickness=1,
        highlightbackground=THEME["border"],
        padx=12,
        pady=10,
        yscrollcommand=scrollbar.set,
    )
    txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=txt.yview)
    return txt


def ask_edit_link_capacity(nodes, link, on_update):
    n1 = get_node_by_id(nodes, link.v1)
    n2 = get_node_by_id(nodes, link.v2)
    if not n1 or not n2:
        return False

    rec_cap = link.recommended_capacity()
    prompt_text = (
        f"Канал: [{n1.name} <---> {n2.name}]\n"
        f"Текущий поток (T): {int(link.traffic)}\n"
        f"Текущая ПС (C): {int(link.capacity)}\n"
        f"Рекомендованная ПС (T * 1.2): {rec_cap}\n\n"
        f"Введите новую пропускную способность:"
    )

    new_cap = simpledialog.askfloat(
        "Выбор пропускной способности",
        prompt_text,
        initialvalue=rec_cap,
        minvalue=1.0,
    )
    if new_cap is not None:
        link.capacity = new_cap
        on_update()
        return True
    return False


def open_capacity_selector(parent, nodes, links, on_update):
    if not links:
        messagebox.showinfo("Каналы", "Сначала создайте связи между узлами.")
        return

    win = _create_report_window(parent, "Выбор пропускной способности каналов", "560x480")

    tk.Label(
        win,
        text="Выберите канал для изменения ПС\n(или кликните ЛКМ по каналу на схеме для редактирования в Инспекторе):",
        bg=THEME["bg_main"],
        fg=THEME["text_main"],
        font=("Segoe UI", 9, "bold"),
        pady=10,
    ).pack()

    frame = tk.Frame(win, bg=THEME["bg_main"])
    frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=5)

    for link in links:
        n1 = get_node_by_id(nodes, link.v1)
        n2 = get_node_by_id(nodes, link.v2)
        if not n1 or not n2:
            continue

        rec_cap = link.recommended_capacity()
        overloaded = link.is_overloaded()
        fg_color = THEME["danger"] if overloaded else THEME["text_main"]

        row = tk.Frame(
            frame,
            bg=THEME["bg_card"],
            highlightthickness=1,
            highlightbackground=THEME["danger"] if overloaded else THEME["border"],
            padx=10,
            pady=6,
        )
        row.pack(fill=tk.X, pady=3)

        info_str = f"[{n1.name} <-> {n2.name}]  |  T: {int(link.traffic)}  |  C: {int(link.capacity)}  |  Рек: {rec_cap}"
        tk.Label(
            row,
            text=info_str,
            bg=THEME["bg_card"],
            fg=fg_color,
            font=("Consolas", 9, "bold" if overloaded else "normal"),
        ).pack(side=tk.LEFT)

        def make_cmd(selected_link=link):
            if ask_edit_link_capacity(nodes, selected_link, on_update):
                win.destroy()
                open_capacity_selector(parent, nodes, links, on_update)

        make_dark_button(row, "Изменить", make_cmd, accent=overloaded).pack(side=tk.RIGHT)


def show_flows_report(parent, nodes, links):
    if not any(link.traffic > 0 for link in links):
        messagebox.showinfo("Отчет", "Сначала нажмите «Рассчитать потоки», чтобы распределить трафик.")
        return

    report_win = _create_report_window(parent, "Детализация потоков в каналах", "540x620")
    txt = _create_scrolled_text(report_win)

    total_network_length = 0

    for link in links:
        n1 = get_node_by_id(nodes, link.v1)
        n2 = get_node_by_id(nodes, link.v2)
        if not n1 or not n2:
            continue

        length = int(get_distance(n1, n2))
        total_network_length += length

        txt.insert(tk.END, f"Канал: [{n1.name} <---> {n2.name}]\n")
        txt.insert(tk.END, f"Длина кабеля (L): {length} px\n")
        txt.insert(tk.END, f"Суммарный трафик (T): {int(link.traffic)}\n")
        txt.insert(tk.END, f"Пропускная способность (C): {int(link.capacity)}\n")

        if link.flows_detail:
            txt.insert(tk.END, "Состав потока:\n")
            for detail in link.flows_detail:
                txt.insert(tk.END, f"   -> {detail}\n")
        else:
            txt.insert(tk.END, "Состав потока: (канал пуст)\n")

        txt.insert(tk.END, "\n")

    txt.insert(tk.END, "=" * 44 + "\n")
    txt.insert(tk.END, f"Общая длина проложенного кабеля: {total_network_length} px\n")
    txt.config(state=tk.DISABLED)


def show_delays_report(parent, nodes, links, packet_size):
    if not any(link.traffic > 0 for link in links):
        messagebox.showinfo("Задержки", "Сначала нажмите «Рассчитать потоки», чтобы распределить трафик.")
        return

    overloaded = [link for link in links if link.is_overloaded()]
    if overloaded:
        messagebox.showwarning(
            "Перегрузка каналов",
            "В сети есть перегруженные каналы (выделены красным, T >= C)!\n"
            "Кликните по красному каналу и увеличьте его ПС в Инспекторе справа.",
        )
        return

    avg_delay = calculate_network_delays(links, packet_size)

    report_win = _create_report_window(parent, "Отчет по задержкам в каналах", "540x620")

    summary = tk.Frame(
        report_win, bg=THEME["bg_panel"], padx=12, pady=8,
        highlightthickness=1, highlightbackground=THEME["border"]
    )
    summary.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(10, 5))
    tk.Label(
        summary,
        text=f"Средняя задержка по каналам: {avg_delay:.2f} мс",
        bg=THEME["bg_panel"],
        fg=THEME["link_selected"],
        font=("Segoe UI", 10, "bold"),
    ).pack(anchor="w")

    txt = _create_scrolled_text(report_win)

    for link in links:
        n1 = get_node_by_id(nodes, link.v1)
        n2 = get_node_by_id(nodes, link.v2)
        if not n1 or not n2:
            continue

        if link.traffic > 0:
            delay_str = f"{link.delay:.2f} мс"
        else:
            delay_str = "0.00 мс (канал не используется)"

        txt.insert(tk.END, f"Канал: [{n1.name} <---> {n2.name}]\n")
        txt.insert(tk.END, f"Суммарный поток (T): {int(link.traffic)}\n")
        txt.insert(tk.END, f"Пропускная способность (C): {int(link.capacity)}\n")
        txt.insert(tk.END, f"Размер пакета: {int(packet_size)} бит\n")
        txt.insert(tk.END, f"Задержка канала: {delay_str}\n\n")

    txt.insert(tk.END, "=" * 44 + "\n")
    txt.insert(tk.END, f"Средняя задержка по сети: {avg_delay:.2f} мс\n")
    txt.config(state=tk.DISABLED)


def open_matrix_editor(parent, nodes, matrix):
    if not nodes:
        messagebox.showinfo("Матрица нагрузки", "В сети пока нет узлов.")
        return

    win = tk.Toplevel(parent)
    win.title("Матрица нагрузки")
    win.configure(bg=THEME["bg_main"])

    tk.Label(
        win,
        text="Нагрузка между узлами (строка -> столбец). Диагональ всегда 0:",
        bg=THEME["bg_main"],
        fg=THEME["text_main"],
        font=("Segoe UI", 10, "bold"),
        pady=10,
        padx=12,
    ).pack()

    table_frame = tk.Frame(win, bg=THEME["bg_panel"], padx=12, pady=10,
                           highlightthickness=1, highlightbackground=THEME["border"])
    table_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=5)

    n = len(nodes)
    entries = []

    tk.Label(
        table_frame, text="Откуда \\ Куда", bg=THEME["bg_panel"],
        fg=THEME["text_muted"], font=("Segoe UI", 9, "bold"), padx=6
    ).grid(row=0, column=0)

    for j, node in enumerate(nodes):
        tk.Label(
            table_frame,
            text=f"{node.node_id}: {node.name}",
            bg=THEME["bg_panel"],
            fg=THEME["link_selected"],
            font=("Segoe UI", 9, "bold"),
            padx=5,
            pady=4,
        ).grid(row=0, column=j + 1)

    for i, row_node in enumerate(nodes):
        tk.Label(
            table_frame,
            text=f"{row_node.node_id}: {row_node.name}",
            bg=THEME["bg_panel"],
            fg=THEME["link_selected"],
            font=("Segoe UI", 9, "bold"),
            anchor="e",
            padx=6,
        ).grid(row=i + 1, column=0, sticky="e")

        row_entries = []
        for j in range(n):
            entry = tk.Entry(
                table_frame,
                width=8,
                justify="center",
                font=("Consolas", 10),
                bg=THEME["bg_input"],
                fg=THEME["text_main"],
                insertbackground=THEME["text_main"],
                relief=tk.FLAT,
                highlightthickness=1,
                highlightbackground=THEME["border"],
                highlightcolor=THEME["accent"],
            )
            val = matrix[i][j]
            text_val = str(int(val)) if float(val).is_integer() else str(val)
            entry.insert(0, text_val)

            if i == j:
                entry.config(
                    state="disabled",
                    disabledbackground="#181b22",
                    disabledforeground="#64748b",
                )

            entry.grid(row=i + 1, column=j + 1, padx=3, pady=3)
            row_entries.append(entry)
        entries.append(row_entries)

    def save_matrix():
        new_values = []
        for i in range(n):
            new_row = []
            for j in range(n):
                if i == j:
                    new_row.append(0.0)
                    continue

                raw = entries[i][j].get().strip().replace(",", ".")
                try:
                    num = float(raw) if raw else 0.0
                    if num < 0:
                        raise ValueError
                    new_row.append(num)
                except ValueError:
                    messagebox.showerror(
                        "Ошибка ввода",
                        f"Некорректное значение в ячейке [{nodes[i].name} -> {nodes[j].name}].\n"
                        f"Введите неотрицательное число.",
                    )
                    return
            new_values.append(new_row)

        for i in range(n):
            for j in range(n):
                matrix[i][j] = new_values[i][j]

        messagebox.showinfo(
            "Сохранено",
            "Матрица нагрузки обновлена.\nНажмите «Рассчитать потоки», чтобы пересчитать трафик.",
        )
        win.destroy()

    btn_frame = tk.Frame(win, bg=THEME["bg_main"], pady=12)
    btn_frame.pack()
    make_dark_button(btn_frame, "Сохранить", save_matrix, accent=True, width=14).pack(side=tk.LEFT, padx=6)
    make_dark_button(btn_frame, "Отмена", win.destroy, width=12).pack(side=tk.LEFT, padx=6)


def show_route_delays_report(parent, nodes, links, matrix, packet_size):
    if not any(link.traffic > 0 for link in links):
        messagebox.showinfo("Задержки по маршрутам", "Сначала нажмите «Рассчитать потоки», чтобы распределить трафик.")
        return

    overloaded = [link for link in links if link.is_overloaded()]
    if overloaded:
        messagebox.showwarning(
            "Перегрузка каналов",
            "В сети есть перегруженные каналы (выделены красным, T >= C)!\n"
            "Сначала увеличьте их пропускную способность.",
        )
        return

    routes, avg_route_delay, avg_weighted_delay = calculate_route_delays(nodes, links, matrix, packet_size)

    report_win = _create_report_window(parent, "Отчет по задержкам маршрутов", "600x650")

    summary_frame = tk.Frame(
        report_win, bg=THEME["bg_panel"], padx=12, pady=10,
        highlightthickness=1, highlightbackground=THEME["border"]
    )
    summary_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(10, 5))

    tk.Label(
        summary_frame,
        text=f"Всего маршрутов: {len(routes)}   |   Средняя задержка по маршрутам: {avg_route_delay:.2f} мс",
        bg=THEME["bg_panel"],
        fg=THEME["link_selected"],
        font=("Segoe UI", 10, "bold"),
    ).pack(anchor="w")

    tk.Label(
        summary_frame,
        text=f"Средневзвешенная задержка (с учетом нагрузки): {avg_weighted_delay:.2f} мс",
        bg=THEME["bg_panel"],
        fg=THEME["text_muted"],
        font=("Segoe UI", 9),
    ).pack(anchor="w", pady=(2, 0))

    txt = _create_scrolled_text(report_win)

    for idx, r in enumerate(routes, start=1):
        path_str = " -> ".join(r["path_names"])
        txt.insert(tk.END, f"{idx}. {r['from']} -> {r['to']} (нагрузка: {int(r['load'])} ед.)\n")
        txt.insert(tk.END, f"   Путь: {path_str}\n")

        if len(r["hop_delays"]) > 1:
            hops_str = " + ".join(f"{d:.2f}" for d in r["hop_delays"])
            txt.insert(tk.END, f"   Задержка маршрута: {hops_str} = {r['delay']:.2f} мс\n\n")
        else:
            txt.insert(tk.END, f"   Задержка маршрута: {r['delay']:.2f} мс\n\n")

    txt.insert(tk.END, "=" * 48 + "\n")
    txt.insert(tk.END, f"Всего маршрутов: {len(routes)}\n")
    txt.insert(tk.END, f"Средняя задержка по маршрутам: {avg_route_delay:.2f} мс\n")
    txt.insert(tk.END, f"Средневзвешенная задержка: {avg_weighted_delay:.2f} мс\n")
    txt.config(state=tk.DISABLED)


def show_cable_cost_report(parent, nodes, links):
    if not links:
        messagebox.showinfo("Стоимость кабеля", "В сети пока нет проложенных каналов.")
        return

    win = _create_report_window(parent, "Расчет стоимости кабеля", "540x560")

    top_frame = tk.Frame(
        win, bg=THEME["bg_panel"], pady=10, padx=12,
        highlightthickness=1, highlightbackground=THEME["border"]
    )
    top_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(10, 5))

    tk.Label(
        top_frame, text="Стоимость за 1 px:", bg=THEME["bg_panel"],
        fg=THEME["text_main"], font=("Segoe UI", 10, "bold")
    ).pack(side=tk.LEFT)

    price_entry = tk.Entry(
        top_frame,
        width=10,
        font=("Consolas", 10),
        justify="center",
        bg=THEME["bg_input"],
        fg=THEME["text_main"],
        insertbackground=THEME["text_main"],
        relief=tk.FLAT,
        highlightthickness=1,
        highlightbackground=THEME["border"],
        highlightcolor=THEME["accent"],
    )
    price_entry.insert(0, "10")
    price_entry.pack(side=tk.LEFT, padx=10)

    txt = _create_scrolled_text(win)

    def recalculate(event=None):
        raw = price_entry.get().strip().replace(",", ".")
        try:
            price = float(raw)
            if price < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка ввода", "Введите корректное неотрицательное число.")
            return

        items, total_length, total_cost = calculate_cable_cost(nodes, links, price)

        txt.config(state=tk.NORMAL)
        txt.delete("1.0", tk.END)

        txt.insert(tk.END, f"Цена за 1 px: {price:.2f}\n")
        txt.insert(tk.END, "-" * 42 + "\n\n")

        for item in items:
            txt.insert(tk.END, f"Канал: [{item['from']} <---> {item['to']}]\n")
            txt.insert(tk.END, f"Длина: {item['length']} px  |  Стоимость: {item['cost']:.2f}\n\n")

        txt.insert(tk.END, "=" * 42 + "\n")
        txt.insert(tk.END, f"Общая длина кабеля: {total_length} px\n")
        txt.insert(tk.END, f"Итоговая стоимость кабеля: {total_cost:.2f}\n")
        txt.config(state=tk.DISABLED)

    make_dark_button(top_frame, "Рассчитать", recalculate, accent=True).pack(side=tk.LEFT, padx=4)
    price_entry.bind("<Return>", recalculate)
    price_entry.focus_set()

    recalculate()