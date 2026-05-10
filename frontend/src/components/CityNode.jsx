import { useRef, useState, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

/* ── Color palette per building type ── */
const TYPE_COLORS = {
  Residential:    '#6366f1',
  Industrial:     '#f59e0b',
  Hospital:       '#ef4444',
  School:         '#3b82f6',
  PowerPlant:     '#8b5cf6',
  AmbulanceDepot: '#ec4899',
};

const TYPE_EMISSIVE = {
  Hospital:       '#ff2222',
  AmbulanceDepot: '#ff44aa',
  PowerPlant:     '#7c3aed',
};

/* ── Helper: risk → color for heatmap ── */
function riskColor(riskIndex) {
  if (riskIndex >= 0.7) return '#ef4444';
  if (riskIndex >= 0.4) return '#f59e0b';
  return '#10b981';
}

export default function CityNode({
  node,
  activeView,
  isAmbulance,
  isPolice,
  isRescueTarget,
  isRescued,
  onHover,
}) {
  const meshRef = useRef();
  const glowRef = useRef();
  const [hovered, setHovered] = useState(false);

  // ── Position in 3D: col → x, row → z (spacing = 2) ──
  const x = node.col * 2;
  const z = node.row * 2;

  // ── Building height based on type + population density ──
  const baseHeight = useMemo(() => {
    const pop = node.population_density || 50;
    switch (node.type) {
      case 'Residential':    return 0.5 + (pop / 200) * 2.5;
      case 'Industrial':     return 0.6 + (pop / 40) * 1.2;
      case 'Hospital':       return 1.5 + (pop / 60) * 1.0;
      case 'School':         return 0.8 + (pop / 100) * 0.8;
      case 'PowerPlant':     return 1.0 + (pop / 15) * 0.8;
      case 'AmbulanceDepot': return 0.6 + (pop / 20) * 0.5;
      default:               return 0.6;
    }
  }, [node.type, node.population_density]);

  // ── Building width based on type ──
  const width = useMemo(() => {
    switch (node.type) {
      case 'Hospital':       return 1.3;
      case 'Industrial':     return 1.4;
      case 'PowerPlant':     return 1.2;
      case 'School':         return 1.2;
      case 'AmbulanceDepot': return 1.0;
      default:               return 0.9;
    }
  }, [node.type]);

  // ── Determine color based on view mode ──
  const color = useMemo(() => {
    if (activeView === 'crime') {
      return riskColor(node.risk_index ?? 0);
    }
    return TYPE_COLORS[node.type] || '#ffffff';
  }, [activeView, node.type, node.risk_index]);

  const emissiveColor = TYPE_EMISSIVE[node.type] || '#000000';
  const emissiveIntensity = hovered ? 0.6 : (TYPE_EMISSIVE[node.type] ? 0.2 : 0);

  // ── Animate rescue targets ──
  useFrame((state) => {
    if (isRescueTarget && meshRef.current) {
      meshRef.current.position.y =
        baseHeight / 2 + Math.sin(state.clock.elapsedTime * 4) * 0.1;
    }
    if (glowRef.current) {
      glowRef.current.material.opacity =
        0.15 + Math.sin(state.clock.elapsedTime * 2) * 0.08;
    }
  });

  return (
    <group position={[x, 0, z]}>
      {/* ── Crime risk heatmap tile (ground) ── */}
      {activeView === 'crime' && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
          <planeGeometry args={[1.8, 1.8]} />
          <meshBasicMaterial
            color={riskColor(node.risk_index ?? 0)}
            transparent
            opacity={0.35}
          />
        </mesh>
      )}

      {/* ── Main building mesh ── */}
      <mesh
        ref={meshRef}
        position={[0, baseHeight / 2, 0]}
        castShadow
        receiveShadow
        onPointerOver={(e) => {
          e.stopPropagation();
          setHovered(true);
          onHover?.(node);
          document.body.style.cursor = 'pointer';
        }}
        onPointerOut={(e) => {
          e.stopPropagation();
          setHovered(false);
          onHover?.(null);
          document.body.style.cursor = 'default';
        }}
      >
        <boxGeometry args={[width, baseHeight, width]} />
        <meshStandardMaterial
          color={hovered ? '#a5b4fc' : color}
          emissive={emissiveColor}
          emissiveIntensity={emissiveIntensity}
          metalness={0.2}
          roughness={0.6}
        />
      </mesh>

      {/* ── Roof accent for hospitals ── */}
      {node.type === 'Hospital' && (
        <mesh position={[0, baseHeight + 0.1, 0]}>
          <boxGeometry args={[0.3, 0.2, width * 0.8]} />
          <meshStandardMaterial color="#ff6666" emissive="#ff0000" emissiveIntensity={0.3} />
        </mesh>
      )}

      {/* ── Chimney for industrial ── */}
      {node.type === 'Industrial' && (
        <mesh position={[width * 0.3, baseHeight + 0.3, width * 0.3]}>
          <cylinderGeometry args={[0.08, 0.1, 0.6, 8]} />
          <meshStandardMaterial color="#78716c" />
        </mesh>
      )}

      {/* ── Power plant dome ── */}
      {node.type === 'PowerPlant' && (
        <mesh position={[0, baseHeight, 0]}>
          <sphereGeometry args={[0.35, 12, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
          <meshStandardMaterial
            color="#a78bfa"
            emissive="#7c3aed"
            emissiveIntensity={0.25}
            metalness={0.4}
          />
        </mesh>
      )}

      {/* ── Ambulance coverage sphere ── */}
      {(activeView === 'ambulance' || activeView === 'all') && isAmbulance && (
        <mesh ref={glowRef} position={[0, baseHeight * 0.5, 0]}>
          <sphereGeometry args={[3.5, 24, 24]} />
          <meshBasicMaterial
            color="#ec4899"
            transparent
            opacity={0.15}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
      )}

      {/* ── Police badge indicator ── */}
      {isPolice && (
        <mesh position={[0, baseHeight + 0.4, 0]}>
          <sphereGeometry args={[0.12, 10, 10]} />
          <meshStandardMaterial color="#3b82f6" emissive="#2563eb" emissiveIntensity={0.8} />
        </mesh>
      )}

      {/* ── Rescue target indicator ── */}
      {isRescueTarget && !isRescued && (
        <mesh position={[0, baseHeight + 0.6, 0]}>
          <coneGeometry args={[0.2, 0.4, 4]} />
          <meshStandardMaterial color="#f59e0b" emissive="#f59e0b" emissiveIntensity={0.5} />
        </mesh>
      )}

      {/* ── Rescued civilian check ── */}
      {isRescued && (
        <mesh position={[0, baseHeight + 0.5, 0]}>
          <sphereGeometry args={[0.15, 8, 8]} />
          <meshStandardMaterial color="#10b981" emissive="#10b981" emissiveIntensity={0.6} />
        </mesh>
      )}

      {/* ── Hover glow ring ── */}
      {hovered && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, 0]}>
          <ringGeometry args={[0.8, 1.0, 24]} />
          <meshBasicMaterial color="#a5b4fc" transparent opacity={0.6} />
        </mesh>
      )}
    </group>
  );
}