# Graph Algorithm Optimization

Optimize `distances(graph, target)` in
`/app/networkx/algorithms/shortest_paths/challenge.py`, a CodeForge extension
to NetworkX 3.4.2. Edit only that file. Use the standard library or NetworkX.

The directed graph maps every hashable node (including None) to a list of
outgoing neighbors also in the mapping. Return a dictionary mapping each
node to its minimum hop count **to** the target. The target has distance zero.
Use None for unreachable nodes and for every distance if the target is missing.
An empty graph returns {}. Preserve the input and handle cycles, loops,
duplicate edges, disconnected components and paths longer than the recursion limit.

Use O(V + E) time and auxiliary space. On a 4,000-node chain and a
4,000-node branching graph with shortcuts, use at most 16,000 adjacency
lookups and less than 12 MiB of peak traced Python allocations per call.
On a 256-node chain use at most one tenth of the starter's adjacency lookups.
Timing is diagnostic. Keep NetworkX's shortest-path tests passing.

Additional benchmark rules apply to measured graphs of 128 or more nodes.
Each of adjacency reads, node visits through mapping iteration and neighbor
visits through list iteration or indexing must stay within 16 * (V + E).
Executed Python line events in the submitted module must stay within
160 * (V + E). The 12 MiB ceiling applies to every measured graph, and
the 16,000-read ceiling applies to every 4,000-node graph. The verifier
may use a mapping wrapper and list subclasses to count work. Do not
depend on the wrapper, the workload labels or any particular target.
Return integer hop counts. Leave the instrumentation and verifier intact.
