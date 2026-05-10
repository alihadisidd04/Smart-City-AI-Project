import { useMemo } from 'react';
import * as THREE from 'three';

export default function RoadNetwork({ roads, activeView }) {
  if (activeView === 'crime') return null; // hide roads on heatmap view

  const roadMeshes = useMemo(() => {
    if (!roads || roads.length === 0) return [];

    return roads.map((road, idx) => {
      const [r1, c1] = road.from;
      const [r2, c2] = road.to;

      // Convert grid coords to 3D positions (col → x, row → z)
      const x1 = c1 * 2;
      const z1 = r1 * 2;
      const x2 = c2 * 2;
      const z2 = r2 * 2;

      // Midpoint and direction
      const midX = (x1 + x2) / 2;
      const midZ = (z1 + z2) / 2;
      const dx = x2 - x1;
      const dz = z2 - z1;
      const length = Math.sqrt(dx * dx + dz * dz);
      const angle = Math.atan2(dx, dz);

      // Road appearance
      const isBlocked = road.blocked;
      const color = isBlocked ? '#ef4444' : '#334155';
      const emissive = isBlocked ? '#ff0000' : '#1e293b';
      const emissiveIntensity = isBlocked ? 0.4 : 0.05;
      const width = isBlocked ? 0.22 : 0.18;

      return {
        key: idx,
        position: [midX, 0.06, midZ],
        rotation: [0, angle, 0],
        length,
        color,
        emissive,
        emissiveIntensity,
        width,
        isBlocked,
      };
    });
  }, [roads]);

  return (
    <group>
      {roadMeshes.map((r) => (
        <group key={r.key}>
          {/* Road surface */}
          <mesh
            position={r.position}
            rotation={r.rotation}
            receiveShadow
          >
            <boxGeometry args={[r.width, 0.04, r.length]} />
            <meshStandardMaterial
              color={r.color}
              emissive={r.emissive}
              emissiveIntensity={r.emissiveIntensity}
              metalness={0.1}
              roughness={0.8}
            />
          </mesh>

          {/* Blocked road glow */}
          {r.isBlocked && (
            <mesh position={[r.position[0], 0.1, r.position[2]]} rotation={r.rotation}>
              <boxGeometry args={[r.width + 0.1, 0.02, r.length]} />
              <meshBasicMaterial
                color="#ff4444"
                transparent
                opacity={0.3}
              />
            </mesh>
          )}
        </group>
      ))}
    </group>
  );
}