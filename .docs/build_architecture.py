"""Populate a tldraw-desktop canvas with the grillgauge architecture diagram.

Node positions and cluster bounding boxes are computed by Graphviz's `dot`
engine (via pygraphviz) so the layout is non-overlapping. tldraw arrows use
`fromId`/`toId` so they route themselves — we only ship node coordinates.

Usage:
    poetry run python .docs/build_architecture.py [--host localhost] [--port 7236] [--doc <id>]

Requires tldraw-desktop running with at least one open canvas. After running,
save the canvas as `.docs/architecture.tldr` from tldraw-desktop.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

import pygraphviz as pgv

BOX_W_IN = 3.6  # 260 px at 72 DPI
BOX_H_IN = 1.8  # 130 px at 72 DPI
MARGIN = 60  # px padding around the whole diagram

NODES: dict[str, dict[str, str]] = {
    "user": {"text": "User", "color": "light-blue"},
    "dashboard": {"text": "Textual Dashboard", "color": "violet"},
    "probe": {"text": "Meat Probe", "color": "light-red"},
    "http": {"text": "HTTP Server", "color": "blue"},
    "ble": {"text": "BLE Monitor Task", "color": "light-blue"},
    "metrics": {"text": "Metrics Collector", "color": "blue"},
    "scraper": {"text": "Scraper", "color": "green"},
    "database": {"text": "Database", "color": "light-green"},
}

CLUSTERS: dict[str, dict] = {
    "service": {
        "label": "Service",
        "color": "blue",
        "members": ["http", "ble", "metrics"],
    },
    "prometheus": {
        "label": "Prometheus",
        "color": "green",
        "members": ["scraper", "database"],
    },
}

EDGES: list[tuple[str, str]] = [
    ("user", "dashboard"),
    ("dashboard", "database"),
    ("scraper", "http"),
    ("scraper", "database"),
    ("ble", "probe"),
    ("ble", "metrics"),
    ("http", "metrics"),
]


def _req(method: str, url: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # nosec B310
            body = resp.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {url} → HTTP {e.code}: {e.read().decode(errors='replace')}")
    except urllib.error.URLError as e:
        sys.exit(f"{method} {url} → {e.reason}")
    if not body:
        return {}
    return json.loads(body)


def resolve_doc(host: str, port: int, doc: str | None) -> str:
    if doc:
        return doc
    docs = _req("GET", f"http://{host}:{port}/api/doc").get("docs", [])
    if not docs:
        sys.exit("No open tldraw-desktop canvases. Open a blank canvas and retry.")
    return docs[0]["id"]


def compute_layout() -> (
    tuple[
        dict[str, tuple[float, float, float, float]],
        dict[str, tuple[float, float, float, float]],
    ]
):
    g = pgv.AGraph(
        directed=True,
        strict=False,
        rankdir="TB",
        compound="true",
        nodesep="0.6",
        ranksep="1.0",
        pad="0.3",
    )
    g.node_attr.update(
        shape="box", fixedsize="true", width=str(BOX_W_IN), height=str(BOX_H_IN)
    )

    clustered = set()
    for cname, cdata in CLUSTERS.items():
        sub = g.add_subgraph(
            name=f"cluster_{cname}", label=cdata["label"], labelloc="t", margin="20"
        )
        for m in cdata["members"]:
            sub.add_node(m, label=NODES[m]["text"])
            clustered.add(m)

    for nid, ndata in NODES.items():
        if nid not in clustered:
            g.add_node(nid, label=ndata["text"])

    for a, b in EDGES:
        g.add_edge(a, b)

    g.layout(prog="dot")

    node_raw: dict[str, tuple[float, float, float, float]] = {}
    max_y = 0.0
    for n in g.nodes():
        x_str, y_str = n.attr["pos"].split(",")
        cx, cy = float(x_str), float(y_str)
        w = float(n.attr["width"]) * 72
        h = float(n.attr["height"]) * 72
        node_raw[str(n)] = (cx, cy, w, h)
        max_y = max(max_y, cy + h / 2)

    cluster_raw: dict[str, tuple[float, float, float, float]] = {}
    for cname in CLUSTERS:
        sub = g.get_subgraph(f"cluster_{cname}")
        bb = sub.graph_attr.get("bb") if sub is not None else None
        if not bb:
            continue
        llx, lly, urx, ury = (float(v) for v in bb.split(","))
        cluster_raw[cname] = (llx, lly, urx, ury)
        max_y = max(max_y, ury)

    nodes_out: dict[str, tuple[float, float, float, float]] = {}
    for nid, (cx, cy, w, h) in node_raw.items():
        x = cx - w / 2 + MARGIN
        y = (max_y - cy) - h / 2 + MARGIN
        nodes_out[nid] = (x, y, w, h)

    clusters_out: dict[str, tuple[float, float, float, float]] = {}
    for cname, (llx, lly, urx, ury) in cluster_raw.items():
        x = llx + MARGIN
        y = (max_y - ury) + MARGIN
        w = urx - llx
        h = ury - lly
        clusters_out[cname] = (x, y, w, h)

    return nodes_out, clusters_out


def build_actions(nodes_pos, clusters_pos) -> list[dict]:
    actions: list[dict] = [{"_type": "clear"}]

    for cname, (x, y, w, h) in clusters_pos.items():
        actions.append(
            {
                "_type": "create",
                "shape": {
                    "_type": "rectangle",
                    "shapeId": f"cluster_{cname}",
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "color": CLUSTERS[cname]["color"],
                    "fill": "pattern",
                    "text": "",
                    "note": "",
                },
            }
        )

    for nid, (x, y, w, h) in nodes_pos.items():
        actions.append(
            {
                "_type": "create",
                "shape": {
                    "_type": "rectangle",
                    "shapeId": nid,
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "color": NODES[nid]["color"],
                    "fill": "semi",
                    "text": NODES[nid]["text"],
                    "note": "",
                },
            }
        )

    for cname, (x, y, _w, _h) in clusters_pos.items():
        actions.append(
            {
                "_type": "create",
                "shape": {
                    "_type": "text",
                    "shapeId": f"label_{cname}",
                    "x": x + 16,
                    "y": y + 10,
                    "anchor": "top-left",
                    "color": CLUSTERS[cname]["color"],
                    "text": CLUSTERS[cname]["label"],
                    "maxWidth": 300,
                    "note": "",
                },
            }
        )

    for a, b in EDGES:
        actions.append(
            {
                "_type": "create",
                "shape": {
                    "_type": "arrow",
                    "shapeId": f"arr_{a}_{b}",
                    "x1": 0,
                    "y1": 0,
                    "x2": 0,
                    "y2": 0,
                    "color": "grey",
                    "fromId": a,
                    "toId": b,
                    "note": "",
                },
            }
        )

    actions.append(
        {
            "_type": "sendToBack",
            "shapeIds": [f"cluster_{c}" for c in clusters_pos],
        }
    )
    return actions


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, default=7236)
    p.add_argument("--doc", default=None, help="Doc id (defaults to first open doc)")
    args = p.parse_args()

    nodes_pos, clusters_pos = compute_layout()

    doc_id = resolve_doc(args.host, args.port, args.doc)
    url = f"http://{args.host}:{args.port}/api/doc/{doc_id}/actions"
    _req("POST", url, {"actions": build_actions(nodes_pos, clusters_pos)})
    print(f"✅ Built architecture diagram on doc {doc_id} using Graphviz layout.")  # noqa: T201


if __name__ == "__main__":
    main()
