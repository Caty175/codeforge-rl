import networkx as nx


def distances(graph, target):
    # NetworkX reserves None. Index all labels so None is a valid input node.
    ids = {node: i for i, node in enumerate(graph)}
    if target not in ids:
        return dict.fromkeys(graph)
    directed = nx.DiGraph()
    directed.add_nodes_from(ids.values())
    directed.add_edges_from(
        (ids[u], ids[v]) for u, neighbors in graph.items() for v in neighbors
    )
    lengths = dict(nx.single_target_shortest_path_length(directed, ids[target]))
    return {node: lengths.get(index) for node, index in ids.items()}
