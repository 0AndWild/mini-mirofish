import * as d3 from "d3";
import { useEffect, useRef, useState } from "react";

import type { Entity, GraphData, Relation } from "../types";

type D3Node = Entity &
  d3.SimulationNodeDatum & {
    id: string;
    degree: number;
  };

type D3Link = Omit<Relation, "source" | "target"> &
  d3.SimulationLinkDatum<D3Node> & {
    id: string;
    source: string | D3Node;
    target: string | D3Node;
    originalSource: string;
    originalTarget: string;
  };

type Props = {
  graph: GraphData;
};

const WIDTH = 980;
const HEIGHT = 620;

const typeColor: Record<string, string> = {
  정부기관: "#7c8cff",
  기관: "#ff7a45",
  시민단체: "#33d6a6",
  회사: "#ff5d8f",
  집단: "#f0b75d",
  미디어: "#9d64ff",
  정책: "#ffffff",
  사건: "#5cc8ff",
  사람: "#ff9f6e",
};

export function GraphView({ graph }: Props) {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const simulationRef = useRef<d3.Simulation<D3Node, D3Link> | null>(null);
  const [selectedNode, setSelectedNode] = useState<Entity | null>(null);
  const [selectedLink, setSelectedLink] = useState<Relation | null>(null);

  useEffect(() => {
    if (!svgRef.current || !graph.entities.length) return;

    const { nodes, links } = createGraphData(graph);
    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    svg.attr("viewBox", `0 0 ${WIDTH} ${HEIGHT}`).attr("preserveAspectRatio", "xMidYMid meet");

    const defs = svg.append("defs");
    defs
      .append("pattern")
      .attr("id", "d3-dot-grid")
      .attr("width", 20)
      .attr("height", 20)
      .attr("patternUnits", "userSpaceOnUse")
      .append("circle")
      .attr("cx", 2)
      .attr("cy", 2)
      .attr("r", 1.2)
      .attr("fill", "rgba(237, 242, 238, 0.18)");

    defs
      .append("marker")
      .attr("id", "d3-arrow")
      .attr("markerHeight", 8)
      .attr("markerWidth", 8)
      .attr("orient", "auto")
      .attr("refX", 18)
      .attr("refY", 4)
      .attr("viewBox", "0 0 8 8")
      .append("path")
      .attr("d", "M0,0 L8,4 L0,8 Z")
      .attr("fill", "rgba(236, 239, 232, 0.58)");

    svg.append("rect").attr("width", WIDTH).attr("height", HEIGHT).attr("fill", "url(#d3-dot-grid)");

    const viewport = svg.append("g").attr("class", "d3-viewport");
    const linkLayer = viewport.append("g").attr("class", "d3-link-layer");
    const labelLayer = viewport.append("g").attr("class", "d3-link-label-layer");
    const nodeLayer = viewport.append("g").attr("class", "d3-node-layer");

    const linkSelection = linkLayer
      .selectAll<SVGPathElement, D3Link>("path")
      .data(links)
      .join("path")
      .attr("class", "d3-link")
      .attr("marker-end", "url(#d3-arrow)")
      .on("click", (event, link) => {
        event.stopPropagation();
        setSelectedLink(linkToRelation(link));
        setSelectedNode(null);
      });

    const labelSelection = labelLayer
      .selectAll<SVGTextElement, D3Link>("text")
      .data(links)
      .join("text")
      .attr("class", "d3-link-label")
      .text((link) => link.relation);

    const nodeSelection = nodeLayer
      .selectAll<SVGGElement, D3Node>("g")
      .data(nodes)
      .join("g")
      .attr("class", "d3-node")
      .call(
        d3
          .drag<SVGGElement, D3Node>()
          .on("start", (event, node) => {
            if (!event.active) simulationRef.current?.alphaTarget(0.25).restart();
            node.fx = node.x;
            node.fy = node.y;
          })
          .on("drag", (event, node) => {
            node.fx = clamp(event.x, 36, WIDTH - 36);
            node.fy = clamp(event.y, 36, HEIGHT - 36);
          })
          .on("end", (event, node) => {
            if (!event.active) simulationRef.current?.alphaTarget(0);
            node.fx = null;
            node.fy = null;
          }),
      )
      .on("click", (event, node) => {
        event.stopPropagation();
        setSelectedNode(nodeToEntity(node));
        setSelectedLink(null);
      });

    nodeSelection
      .append("circle")
      .attr("r", (node) => (node.degree >= 4 ? 23 : 17))
      .attr("fill", (node) => typeColor[node.type] ?? "#33d6a6");

    nodeSelection
      .append("text")
      .attr("class", "d3-node-label")
      .attr("y", (node) => (node.degree >= 4 ? -29 : -23))
      .text((node) => node.name);

    nodeSelection
      .append("text")
      .attr("class", "d3-node-type")
      .attr("y", (node) => (node.degree >= 4 ? 37 : 31))
      .text((node) => node.type);

    svg.on("click", () => {
      setSelectedNode(null);
      setSelectedLink(null);
    });

    const zoom = d3
      .zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.35, 3.5])
      .on("zoom", (event) => {
        viewport.attr("transform", event.transform.toString());
      });
    svg.call(zoom);

    simulationRef.current?.stop();
    const simulation = d3
      .forceSimulation<D3Node>(nodes)
      .force(
        "link",
        d3
          .forceLink<D3Node, D3Link>(links)
          .id((node) => node.id)
          .distance((link) => {
            const sourceDegree = isD3Node(link.source) ? link.source.degree : 1;
            const targetDegree = isD3Node(link.target) ? link.target.degree : 1;
            return sourceDegree >= 4 || targetDegree >= 4 ? 150 : 120;
          })
          .strength(0.55),
      )
      .force("charge", d3.forceManyBody<D3Node>().strength(-420))
      .force("center", d3.forceCenter(WIDTH / 2, HEIGHT / 2))
      .force("collide", d3.forceCollide<D3Node>().radius((node) => (node.degree >= 4 ? 66 : 50)))
      .force("x", d3.forceX<D3Node>(WIDTH / 2).strength(0.025))
      .force("y", d3.forceY<D3Node>(HEIGHT / 2).strength(0.025))
      .alpha(0.95)
      .alphaDecay(0.035)
      .on("tick", () => {
        nodeSelection.attr("transform", (node) => {
          node.x = clamp(node.x ?? WIDTH / 2, 36, WIDTH - 36);
          node.y = clamp(node.y ?? HEIGHT / 2, 36, HEIGHT - 36);
          return `translate(${node.x}, ${node.y})`;
        });

        linkSelection.attr("d", (link, index) => linkPath(link, index));
        labelSelection
          .attr("x", (link) => linkMidpoint(link).x)
          .attr("y", (link) => linkMidpoint(link).y - 8);
      });

    simulationRef.current = simulation;

    return () => {
      simulation.stop();
      simulationRef.current = null;
    };
  }, [graph]);

  if (!graph.entities.length) {
    return <EmptyState title="Knowledge Graph" text="문서를 등록한 뒤 그래프를 추출하면 여기에 표시됩니다." />;
  }

  return (
    <div className="graph-layout">
      <div className="graph-canvas graph-svg-canvas">
        <svg className="knowledge-svg d3-knowledge-svg" ref={svgRef} aria-label="Knowledge graph" role="img" />
      </div>
      <div className="inspector">
        <h3>Inspector</h3>
        {selectedNode ? (
          <EntityDetail entity={selectedNode} />
        ) : selectedLink ? (
          <RelationDetail relation={selectedLink} />
        ) : (
          <p>노드를 드래그하고, 빈 공간을 휠 또는 트랙패드로 줌/팬할 수 있습니다.</p>
        )}
        <div className="graph-stats">
          <span>{graph.entities.length} entities</span>
          <span>{graph.relations.length} relations</span>
        </div>
      </div>
    </div>
  );
}

function createGraphData(graph: GraphData) {
  const entities = normalizeEntities(graph);
  const degree = new Map<string, number>();
  for (const entity of entities) {
    degree.set(entity.name, 0);
  }
  for (const relation of graph.relations) {
    degree.set(relation.source, (degree.get(relation.source) ?? 0) + 1);
    degree.set(relation.target, (degree.get(relation.target) ?? 0) + 1);
  }

  const nodes: D3Node[] = entities.map((entity, index) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * index) / Math.max(entities.length, 1);
    const spread = 190 + deterministicJitter(entity.name) * 80;
    return {
      ...entity,
      id: entity.name,
      degree: degree.get(entity.name) ?? 0,
      x: WIDTH / 2 + Math.cos(angle) * spread,
      y: HEIGHT / 2 + Math.sin(angle) * spread,
    };
  });

  const links: D3Link[] = graph.relations.map((relation, index) => ({
    ...relation,
    id: `${relation.source}-${relation.relation}-${relation.target}-${index}`,
    source: relation.source,
    target: relation.target,
    originalSource: relation.source,
    originalTarget: relation.target,
  }));

  return { nodes, links };
}

function normalizeEntities(graph: GraphData) {
  const entityMap = new Map<string, Entity>();
  for (const entity of graph.entities) {
    const name = entity.name?.trim();
    if (!name || entityMap.has(name)) continue;
    entityMap.set(name, { ...entity, name });
  }

  for (const relation of graph.relations) {
    for (const endpoint of [relation.source, relation.target]) {
      const name = String(endpoint || "").trim();
      if (!name || entityMap.has(name)) continue;
      entityMap.set(name, {
        name,
        type: "미분류",
        description: "관계에서 참조되어 자동 추가된 노드입니다.",
      });
    }
  }

  return Array.from(entityMap.values());
}

function linkPath(link: D3Link, index: number) {
  const source = link.source as D3Node;
  const target = link.target as D3Node;
  const sx = source.x ?? WIDTH / 2;
  const sy = source.y ?? HEIGHT / 2;
  const tx = target.x ?? WIDTH / 2;
  const ty = target.y ?? HEIGHT / 2;
  const mx = (sx + tx) / 2;
  const my = (sy + ty) / 2;
  const dx = tx - sx;
  const dy = ty - sy;
  const length = Math.max(Math.hypot(dx, dy), 1);
  const offset = (index % 2 === 0 ? 1 : -1) * 18;
  const cx = mx + (-dy / length) * offset;
  const cy = my + (dx / length) * offset;
  return `M ${sx} ${sy} Q ${cx} ${cy} ${tx} ${ty}`;
}

function linkMidpoint(link: D3Link) {
  const source = link.source as D3Node;
  const target = link.target as D3Node;
  return {
    x: ((source.x ?? WIDTH / 2) + (target.x ?? WIDTH / 2)) / 2,
    y: ((source.y ?? HEIGHT / 2) + (target.y ?? HEIGHT / 2)) / 2,
  };
}

function nodeToEntity(node: D3Node): Entity {
  return {
    name: node.name,
    type: node.type,
    description: node.description,
  };
}

function linkToRelation(link: D3Link): Relation {
  return {
    source: link.originalSource,
    relation: link.relation,
    target: link.originalTarget,
    evidence: link.evidence,
  };
}

function isD3Node(value: string | D3Node): value is D3Node {
  return typeof value === "object" && value !== null && "degree" in value;
}

function deterministicJitter(value: string) {
  let hash = 0;
  for (let i = 0; i < value.length; i += 1) {
    hash = (hash * 31 + value.charCodeAt(i)) % 997;
  }
  return hash / 997;
}

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value));
}

function EntityDetail({ entity }: { entity: Entity }) {
  return (
    <div className="detail-block">
      <strong>{entity.name}</strong>
      <span>{entity.type}</span>
      <p>{entity.description || "설명이 없습니다."}</p>
    </div>
  );
}

function RelationDetail({ relation }: { relation: Relation }) {
  return (
    <div className="detail-block">
      <strong>
        {String(relation.source)} → {String(relation.target)}
      </strong>
      <span>{relation.relation}</span>
      <p>{relation.evidence || "근거 문장이 없습니다."}</p>
    </div>
  );
}

function EmptyState({ title, text }: { title: string; text: string }) {
  return (
    <div className="empty-state">
      <h3>{title}</h3>
      <p>{text}</p>
    </div>
  );
}
