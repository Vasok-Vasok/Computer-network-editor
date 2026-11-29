import math
from models import Link


def get_node_by_id(nodes, node_id):
    for node in nodes:
        if node.node_id == node_id:
            return node
    return None


def get_distance(n1, n2):
    return math.hypot(n1.x - n2.x, n1.y - n2.y)


def build_prim_tree(nodes, default_capacity=50.0):
    if not nodes:
        return []

    links = []
    connected = [nodes[0]]
    unconnected = nodes[1:]

    while unconnected:
        min_dist = float('inf')
        best_c_node = None
        best_u_node = None

        for c_node in connected:
            for u_node in unconnected:
                dist = get_distance(c_node, u_node)
                if dist < min_dist:
                    min_dist = dist
                    best_c_node = c_node
                    best_u_node = u_node

        if best_u_node and best_c_node:
            new_link_id = len(links) + 1
            links.append(Link(new_link_id, best_c_node.node_id, best_u_node.node_id, default_capacity))
            connected.append(best_u_node)
            unconnected.remove(best_u_node)

    return links


def find_shortest_path(nodes, links, start_id, end_id):
    distances = {n.node_id: float('inf') for n in nodes}
    if start_id not in distances or end_id not in distances:
        return []

    distances[start_id] = 0.0
    parents = {n.node_id: None for n in nodes}
    unvisited = {n.node_id for n in nodes}

    adj = {n.node_id: [] for n in nodes}
    for link in links:
        adj[link.v1].append(link.v2)
        adj[link.v2].append(link.v1)

    while unvisited:
        current = min(unvisited, key=lambda node_id: distances[node_id])
        if distances[current] == float('inf') or current == end_id:
            break

        unvisited.remove(current)
        curr_node = get_node_by_id(nodes, current)

        for neighbor in adj.get(current, []):
            if neighbor in unvisited:
                neighbor_node = get_node_by_id(nodes, neighbor)
                new_dist = distances[current] + get_distance(curr_node, neighbor_node)
                if new_dist < distances[neighbor]:
                    distances[neighbor] = new_dist
                    parents[neighbor] = current

    path = []
    curr = end_id
    if parents[curr] is not None or curr == start_id:
        while curr is not None:
            path.append(curr)
            curr = parents[curr]
        path.reverse()

    return path


def calculate_path_distance(nodes, path):
    total_distance = 0.0
    for i in range(len(path) - 1):
        n1 = get_node_by_id(nodes, path[i])
        n2 = get_node_by_id(nodes, path[i + 1])
        if n1 and n2:
            total_distance += get_distance(n1, n2)
    return total_distance


def calculate_traffic_flows(nodes, links, matrix):
    for link in links:
        link.traffic = 0.0
        link.flows_detail = []

    has_unreachable = False

    for i in range(len(nodes)):
        for j in range(len(nodes)):
            if i == j or i >= len(matrix) or j >= len(matrix[i]):
                continue

            load = matrix[i][j]
            if load <= 0:
                continue

            n1 = nodes[i]
            n2 = nodes[j]
            path = find_shortest_path(nodes, links, n1.node_id, n2.node_id)

            if len(path) < 2:
                has_unreachable = True
                continue

            for k in range(len(path) - 1):
                u, v = path[k], path[k + 1]
                for link in links:
                    if (link.v1 == u and link.v2 == v) or (link.v1 == v and link.v2 == u):
                        link.traffic += load
                        link.flows_detail.append(f"{n1.name} отправляет в {n2.name}: {load} ед.")
                        break

    overloaded = [link for link in links if link.is_overloaded()]
    return has_unreachable, overloaded


def calculate_network_delays(links, packet_size):
    total_delay = 0.0
    active_channels = 0

    for link in links:
        if link.traffic > 0:
            link.delay = packet_size / (link.capacity - link.traffic)
            total_delay += link.delay
            active_channels += 1
        else:
            link.delay = 0.0

    avg_delay = total_delay / active_channels if active_channels > 0 else 0.0
    return avg_delay

def calculate_route_delays(nodes, links, matrix, packet_size):
    calculate_network_delays(links, packet_size)
    routes = []

    for i in range(len(nodes)):
        for j in range(len(nodes)):
            if i == j:
                continue

            load = 0.0
            if i < len(matrix) and j < len(matrix[i]):
                load = matrix[i][j]

            n1 = nodes[i]
            n2 = nodes[j]
            path = find_shortest_path(nodes, links, n1.node_id, n2.node_id)
            if len(path) < 2:
                continue

            route_delay = 0.0
            hop_delays = []
            for k in range(len(path) - 1):
                u, v = path[k], path[k + 1]
                for link in links:
                    if (link.v1 == u and link.v2 == v) or (link.v1 == v and link.v2 == u):
                        route_delay += link.delay
                        hop_delays.append(link.delay)
                        break

            path_names = [get_node_by_id(nodes, nid).name for nid in path]
            routes.append({
                "from": n1.name,
                "to": n2.name,
                "load": load,
                "path_names": path_names,
                "hop_delays": hop_delays,
                "delay": route_delay,
            })

    total_delay = 0.0
    weighted_sum = 0.0
    total_load = 0.0
    for r in routes:
        total_delay += r["delay"]
        if r["load"] > 0:
            weighted_sum += r["delay"] * r["load"]
            total_load += r["load"]

    avg_route_delay = total_delay / len(routes) if routes else 0.0
    avg_weighted_delay = weighted_sum / total_load if total_load > 0 else 0.0

    return routes, avg_route_delay, avg_weighted_delay


def calculate_cable_cost(nodes, links, price_per_px):
    items = []
    total_length = 0
    total_cost = 0.0

    for link in links:
        n1 = get_node_by_id(nodes, link.v1)
        n2 = get_node_by_id(nodes, link.v2)
        if not n1 or not n2:
            continue

        length = int(get_distance(n1, n2))
        cost = length * price_per_px
        total_length += length
        total_cost += cost
        items.append({
            "from": n1.name,
            "to": n2.name,
            "length": length,
            "cost": cost,
        })

    return items, total_length, total_cost