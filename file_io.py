import os
from models import Node, Link


def load_data_from_file(filename):
    if not os.path.exists(filename):
        print(f"ОШИБКА: Файл '{filename}' не найден! Программа ищет его здесь: {os.getcwd()}")
        return 1024.0, [], [], []

    with open(filename, 'r', encoding='utf-8') as f:
        lines = [line.strip() for line in f if line.strip()]

    packet_size = 1024.0
    nodes = []
    load_matrix = []
    links = []
    current_section = None

    for line in lines:
        if line.startswith("["):
            current_section = line
            continue

        if current_section == "[PACKET_SIZE]":
            packet_size = float(line)

        elif current_section == "[NODES]":
            parts = line.split()
            nodes.append(Node(int(parts[0]), parts[1], float(parts[2]), float(parts[3]), float(parts[4])))

        elif current_section == "[MATRIX]":
            load_matrix.append([float(val) for val in line.split()])

        elif current_section == "[LINKS]":
            parts = line.split()
            links.append(Link(len(links) + 1, int(parts[0]), int(parts[1]), float(parts[2])))

    return packet_size, nodes, load_matrix, links