import { useEffect, useState } from 'react';
import { fetchNetwork } from '../../api/client.js';
import { useTheme } from '../../hooks/themeContext.js';

/**
 * Renders schematic networks (such as Sioux Falls TNTP, coordinate_system="schematic")
 * as an SVG diagram so they are NEVER plotted on a geographic street map.
 */
export default function SchematicNetworkDiagram({ networkId = 'sioux_falls' }) {
  const { isDark } = useTheme();
  const [net, setNet] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    fetchNetwork(networkId)
      .then((res) => {
        if (!active) return;
        setNet(res);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || 'Unable to load schematic network.');
      });
    return () => {
      active = false;
    };
  }, [networkId]);

  if (error) {
    return <p className="text-[12px] text-[#B91C1C]">{error}</p>;
  }
  if (!net || net.coordinate_system !== 'schematic') {
    return (
      <p className="text-[12px] text-muted">
        Loading schematic graph layout...
      </p>
    );
  }

  const width = 520;
  const height = 340;
  const pad = 28;
  const xs = net.nodes.map((n) => n.x);
  const ys = net.nodes.map((n) => n.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const spanX = Math.max(maxX - minX, 1e-6);
  const spanY = Math.max(maxY - minY, 1e-6);

  const project = (node) => ({
    px: pad + ((node.x - minX) / spanX) * (width - 2 * pad),
    py: height - pad - ((node.y - minY) / spanY) * (height - 2 * pad),
  });

  const nodeCoords = Object.fromEntries(
    net.nodes.map((n) => [n.id, project(n)])
  );

  // Draw undirected link pairs once for visual clarity.
  const seenPairs = new Set();
  const drawnLinks = [];
  for (const lnk of net.links || []) {
    const key = [lnk.from, lnk.to].sort().join('--');
    if (seenPairs.has(key)) continue;
    seenPairs.add(key);
    drawnLinks.push(lnk);
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-[12px] text-muted">
        <span>
          {net.name}: {net.node_count} nodes, {net.link_count} directed links
        </span>
        <span className="font-medium text-ink">Schematic diagram (not a map)</span>
      </div>
      <div className="overflow-hidden rounded-control border border-border bg-page">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label={`Schematic graph diagram of ${net.name}`}
          className="h-[240px] w-full"
        >
          {drawnLinks.map((lnk) => {
            const a = nodeCoords[lnk.from];
            const b = nodeCoords[lnk.to];
            if (!a || !b) return null;
            return (
              <line
                key={lnk.id}
                x1={a.px}
                y1={a.py}
                x2={b.px}
                y2={b.py}
                stroke={isDark ? '#475569' : '#94A3B8'}
                strokeWidth="1.5"
              />
            );
          })}
          {net.nodes.map((node) => {
            const p = nodeCoords[node.id];
            return (
              <g key={node.id}>
                <circle
                  cx={p.px}
                  cy={p.py}
                  r="9"
                  fill={isDark ? '#111827' : '#FFFFFF'}
                  stroke={isDark ? '#3B82F6' : '#1A73E8'}
                  strokeWidth="1.5"
                />
                <text
                  x={p.px}
                  y={p.py + 3.5}
                  textAnchor="middle"
                  fontSize="9"
                  fontWeight="600"
                  fill={isDark ? '#F1F5F9' : '#1F2937'}
                  fontFamily="Inter, sans-serif"
                >
                  {node.id}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
