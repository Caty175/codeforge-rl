from collections import deque


def distances(graph, target):
    result = dict.fromkeys(graph)
    if target not in graph:
        return result
    parents = {node: [] for node in graph}
    for node, edges in graph.items():
        for other in edges:
            parents[other].append(node)
    queue = deque([target])
    result[target] = 0
    while queue:
        node = queue.popleft()
        for parent in parents[node]:
            if result[parent] is None:
                result[parent] = result[node] + 1
                queue.append(parent)
    return result
