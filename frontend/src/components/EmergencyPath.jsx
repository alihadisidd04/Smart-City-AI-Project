import { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

export default function EmergencyPath({ path, teamPos, civilians, rescued }) {
  const teamRef = useRef();

  // Animated team marker
  useFrame((state) => {
    if (teamRef.current) {
      teamRef.current.position.y = 1.0 + Math.sin(state.clock.elapsedTime * 5) * 0.2;
      teamRef.current.rotation.y += 0.03;
    }
  });

  // Build path segments
  const segments = useMemo(() => {
    if (!path || path.length < 2) return [];
    const segs = [];
    for (let i = 0; i < path.length - 1; i++) {
      const [r1, c1] = path[i];
      const [r2, c2] = path[i + 1];
      const x1 = c1 * 2, z1 = r1 * 2;
      const x2 = c2 * 2, z2 = r2 * 2;
      const midX = (x1 + x2) / 2;
      const midZ = (z1 + z2) / 2;
      const dx = x2 - x1;
      const dz = z2 - z1;
      const length = Math.sqrt(dx * dx + dz * dz);
      const angle = Math.atan2(dx, dz);
      segs.push({ midX, midZ, length, angle, key: i });
    }
    return segs;
  }, [path]);

  const rescuedSet = useMemo(() => {
    const s = new Set();
    (rescued || []).forEach(([r, c]) => s.add(`${r},${c}`));
    return s;
  }, [rescued]);

  return (
    <group>
      {/* Path segments */}
      {segments.map((seg) => (
        <mesh
          key={seg.key}
          position={[seg.midX, 0.15, seg.midZ]}
          rotation={[0, seg.angle, 0]}
        >
          <boxGeometry args={[0.25, 0.06, seg.length]} />
          <meshStandardMaterial
            color="#06b6d4"
            emissive="#06b6d4"
            emissiveIntensity={0.5}
            transparent
            opacity={0.8}
          />
        </mesh>
      ))}

      {/* Emergency team position */}
      {teamPos && (
        <group position={[teamPos[1] * 2, 0, teamPos[0] * 2]}>
          <mesh ref={teamRef}>
            <octahedronGeometry args={[0.3, 0]} />
            <meshStandardMaterial
              color="#06b6d4"
              emissive="#06b6d4"
              emissiveIntensity={1.0}
              metalness={0.5}
              roughness={0.2}
            />
          </mesh>
          {/* Glow */}
          <mesh position={[0, 1.0, 0]}>
            <sphereGeometry args={[0.5, 12, 12]} />
            <meshBasicMaterial color="#06b6d4" transparent opacity={0.15} />
          </mesh>
        </group>
      )}

      {/* Civilian markers */}
      {(civilians || []).map(([r, c], idx) => {
        const isRescued = rescuedSet.has(`${r},${c}`);
        return (
          <mesh key={`civ-${idx}`} position={[c * 2, 0.3, r * 2]}>
            <sphereGeometry args={[0.18, 10, 10]} />
            <meshStandardMaterial
              color={isRescued ? '#10b981' : '#f59e0b'}
              emissive={isRescued ? '#10b981' : '#f59e0b'}
              emissiveIntensity={0.6}
            />
          </mesh>
        );
      })}
    </group>
  );
}
