import { useMemo } from 'react';
import * as THREE from 'three';

export default function GroundPlane({ rows, cols }) {
  const gridWidth = (cols - 1) * 2 + 2;
  const gridDepth = (rows - 1) * 2 + 2;
  const centerX = (cols - 1);
  const centerZ = (rows - 1);

  // Create grid lines
  const gridLines = useMemo(() => {
    const lines = [];
    const halfW = gridWidth / 2 + 1;
    const halfD = gridDepth / 2 + 1;

    // X-axis lines
    for (let i = 0; i <= rows; i++) {
      const z = i * 2 - 1;
      lines.push({
        key: `x-${i}`,
        start: [-1, 0.01, z],
        end: [gridWidth - 1, 0.01, z],
      });
    }
    // Z-axis lines
    for (let j = 0; j <= cols; j++) {
      const x = j * 2 - 1;
      lines.push({
        key: `z-${j}`,
        start: [x, 0.01, -1],
        end: [x, 0.01, gridDepth - 1],
      });
    }
    return lines;
  }, [rows, cols, gridWidth, gridDepth]);

  return (
    <group>
      {/* Main ground plane */}
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[centerX, -0.05, centerZ]}
        receiveShadow
      >
        <planeGeometry args={[gridWidth + 6, gridDepth + 6]} />
        <meshStandardMaterial
          color="#0f172a"
          metalness={0.1}
          roughness={0.9}
        />
      </mesh>

      {/* Subtle grid overlay */}
      {gridLines.map((line) => {
        const dx = line.end[0] - line.start[0];
        const dz = line.end[2] - line.start[2];
        const length = Math.sqrt(dx * dx + dz * dz);
        const midX = (line.start[0] + line.end[0]) / 2;
        const midZ = (line.start[2] + line.end[2]) / 2;
        const angle = Math.atan2(dx, dz);

        return (
          <mesh
            key={line.key}
            position={[midX, 0.01, midZ]}
            rotation={[0, angle, 0]}
          >
            <boxGeometry args={[0.02, 0.005, length]} />
            <meshBasicMaterial
              color="#1e293b"
              transparent
              opacity={0.5}
            />
          </mesh>
        );
      })}

      {/* Outer border glow */}
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[centerX, 0.005, centerZ]}
      >
        <ringGeometry args={[
          Math.max(gridWidth, gridDepth) * 0.6,
          Math.max(gridWidth, gridDepth) * 0.62,
          64
        ]} />
        <meshBasicMaterial color="#6366f1" transparent opacity={0.15} />
      </mesh>
    </group>
  );
}
