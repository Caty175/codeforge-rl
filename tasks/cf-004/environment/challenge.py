from collections import deque


def distances(graph, target):
    result = {}
    for start in graph:
        queue = deque([(start, 0)])
        seen = {start}
        result[start] = None
        while queue:
            node, hops = queue.popleft()
            if node == target:
                result[start] = hops
                break
            for other in graph[node]:
                if other not in seen:
                    seen.add(other)
                    queue.append((other, hops + 1))
    return result
