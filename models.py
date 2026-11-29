import math


class Node:
    def __init__(self, node_id, name, x, y, capacity):
        self.node_id = int(node_id)
        self.name = name
        self.x = float(x)
        self.y = float(y)
        self.capacity = float(capacity)


class Link:
    def __init__(self, link_id, v1, v2, capacity):
        self.link_id = int(link_id)
        self.v1 = int(v1)
        self.v2 = int(v2)
        self.capacity = float(capacity)
        self.traffic = 0.0
        self.delay = 0.0
        self.flows_detail = []

    def is_overloaded(self):
        return self.traffic > 0 and self.traffic >= self.capacity

    def recommended_capacity(self):
        return math.ceil(self.traffic * 1.2) if self.traffic > 0 else 50