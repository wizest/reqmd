"""Shared graph operations on path-qualified ReqMd section anchors."""

import re
from collections import deque

from update_index import index_path


def windows_drive_path(path):
    """Only unescape a drive delimiter. url2pathname decodes the rest once."""
    return re.sub(r"^(/?[a-zA-Z])%3[aA](?=/|$)", r"\1:", path, count=1)


def graph_for(sections):
    nodes = {(item["path"], item["slug"]): item for item in sections}
    graph = {key: set() for key in nodes}
    broken = set()
    for key, section in nodes.items():
        for label, dest in section["links"]:
            other = (index_path(key[0], dest), dest.partition("#")[2])
            if other not in nodes or nodes[other]["label"] != label:
                broken.add((key, dest))
                continue
            graph[key].add(other)
            graph[other].add(key)
    return graph, broken


def traverse(graph, origins):
    distance = dict.fromkeys(origins, 0)
    queue = deque(sorted(distance))
    while queue:
        here = queue.popleft()
        for other in sorted(graph.get(here, ())):
            if other not in distance:
                depth = distance[other] = distance[here] + 1
                queue.append(other)
                yield here, other, depth
