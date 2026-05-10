import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

export default function AmbulanceCar({ isMoving }) {
  const lightRef = useRef();
  const wheelRefs = useRef([]);

  useFrame((state) => {
    // Rotating light bar
    if (lightRef.current) {
      lightRef.current.rotation.z += 0.08;
      lightRef.current.children.forEach((child) => {
        if (child.material) {
          child.material.emissiveIntensity = 0.6 + Math.sin(state.clock.elapsedTime * 6) * 0.4;
        }
      });
    }

    // Animate wheels if moving
    if (isMoving && wheelRefs.current.length > 0) {
      wheelRefs.current.forEach((wheel) => {
        if (wheel) wheel.rotation.x += 0.15;
      });
    }
  });

  return (
    <group>
      {/* ── Main body (white ambulance van) ── */}
      {/* Front bumper */}
      <mesh position={[-0.35, 0.08, 0]} castShadow>
        <boxGeometry args={[0.15, 0.16, 0.48]} />
        <meshStandardMaterial color="#f5f5f5" metalness={0.3} roughness={0.5} />
      </mesh>

      {/* Front cabin */}
      <mesh position={[-0.15, 0.18, 0]} castShadow>
        <boxGeometry args={[0.3, 0.36, 0.5]} />
        <meshStandardMaterial color="#ffffff" metalness={0.2} roughness={0.4} />
      </mesh>

      {/* Front windshield (glass-like) */}
      <mesh position={[-0.12, 0.24, 0.26]} rotation={[0.3, 0, 0]}>
        <planeGeometry args={[0.28, 0.22]} />
        <meshStandardMaterial
          color="#87ceeb"
          metalness={0.9}
          roughness={0.2}
          transparent
          opacity={0.7}
        />
      </mesh>

      {/* Main body (longer rear section) */}
      <mesh position={[0.1, 0.15, 0]} castShadow>
        <boxGeometry args={[0.7, 0.3, 0.52]} />
        <meshStandardMaterial color="#ffffff" metalness={0.2} roughness={0.4} />
      </mesh>

      {/* Rear section (slightly taller) */}
      <mesh position={[0.5, 0.16, 0]} castShadow>
        <boxGeometry args={[0.4, 0.32, 0.52]} />
        <meshStandardMaterial color="#ffffff" metalness={0.2} roughness={0.4} />
      </mesh>

      {/* Top light bar (red emergency lights) */}
      <group ref={lightRef} position={[0.1, 0.35, 0]}>
        {/* Left red light */}
        <mesh position={[-0.15, 0, 0]}>
          <boxGeometry args={[0.08, 0.08, 0.08]} />
          <meshStandardMaterial
            color="#ff3333"
            emissive="#ff0000"
            emissiveIntensity={0.8}
          />
        </mesh>
        {/* Center light */}
        <mesh position={[0, 0, 0]}>
          <boxGeometry args={[0.08, 0.08, 0.08]} />
          <meshStandardMaterial
            color="#ff3333"
            emissive="#ff0000"
            emissiveIntensity={0.8}
          />
        </mesh>
        {/* Right red light */}
        <mesh position={[0.15, 0, 0]}>
          <boxGeometry args={[0.08, 0.08, 0.08]} />
          <meshStandardMaterial
            color="#ff3333"
            emissive="#ff0000"
            emissiveIntensity={0.8}
          />
        </mesh>
      </group>

      {/* Side windows (cabin) */}
      <mesh position={[-0.15, 0.18, -0.27]} rotation={[0, 0, 0]}>
        <planeGeometry args={[0.12, 0.2]} />
        <meshStandardMaterial
          color="#87ceeb"
          metalness={0.9}
          roughness={0.2}
          transparent
          opacity={0.6}
        />
      </mesh>
      <mesh position={[-0.15, 0.18, 0.27]}>
        <planeGeometry args={[0.12, 0.2]} />
        <meshStandardMaterial
          color="#87ceeb"
          metalness={0.9}
          roughness={0.2}
          transparent
          opacity={0.6}
        />
      </mesh>

      {/* Side window (main body - left) */}
      <mesh position={[0.1, 0.15, -0.27]} rotation={[0, 0, 0]}>
        <planeGeometry args={[0.2, 0.24]} />
        <meshStandardMaterial
          color="#87ceeb"
          metalness={0.85}
          roughness={0.25}
          transparent
          opacity={0.5}
        />
      </mesh>
      {/* Side window (main body - right) */}
      <mesh position={[0.1, 0.15, 0.27]}>
        <planeGeometry args={[0.2, 0.24]} />
        <meshStandardMaterial
          color="#87ceeb"
          metalness={0.85}
          roughness={0.25}
          transparent
          opacity={0.5}
        />
      </mesh>

      {/* Rear windows */}
      <mesh position={[0.5, 0.16, -0.27]}>
        <planeGeometry args={[0.15, 0.28]} />
        <meshStandardMaterial
          color="#87ceeb"
          metalness={0.85}
          roughness={0.25}
          transparent
          opacity={0.5}
        />
      </mesh>
      <mesh position={[0.5, 0.16, 0.27]}>
        <planeGeometry args={[0.15, 0.28]} />
        <meshStandardMaterial
          color="#87ceeb"
          metalness={0.85}
          roughness={0.25}
          transparent
          opacity={0.5}
        />
      </mesh>

      {/* Red cross marking on body */}
      <mesh position={[0.15, 0.22, -0.28]}>
        <planeGeometry args={[0.12, 0.12]} />
        <meshBasicMaterial color="#ef4444" transparent opacity={0.95} />
      </mesh>
      {/* Vertical bar of cross */}
      <mesh position={[0.15, 0.22, -0.285]}>
        <planeGeometry args={[0.04, 0.08]} />
        <meshBasicMaterial color="#ffffff" transparent opacity={0.95} />
      </mesh>
      {/* Horizontal bar of cross */}
      <mesh position={[0.15, 0.22, -0.284]}>
        <planeGeometry args={[0.08, 0.04]} />
        <meshBasicMaterial color="#ffffff" transparent opacity={0.95} />
      </mesh>

      {/* Front lights (yellow headlights) */}
      <mesh position={[-0.36, 0.12, -0.18]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.05, 0.05, 0.04, 12]} />
        <meshStandardMaterial
          color="#ffff00"
          emissive="#ffcc00"
          emissiveIntensity={0.5}
        />
      </mesh>
      <mesh position={[-0.36, 0.12, 0.18]}>
        <cylinderGeometry args={[0.05, 0.05, 0.04, 12]} />
        <meshStandardMaterial
          color="#ffff00"
          emissive="#ffcc00"
          emissiveIntensity={0.5}
        />
      </mesh>

      {/* Wheels (4x) */}
      {[
        [-0.18, 0.04, -0.26],
        [-0.18, 0.04, 0.26],
        [0.35, 0.04, -0.26],
        [0.35, 0.04, 0.26],
      ].map((wheelPos, idx) => (
        <mesh
          key={`wheel-${idx}`}
          ref={(el) => { wheelRefs.current[idx] = el; }}
          position={wheelPos}
          rotation={[0, 0, Math.PI / 2]}
          castShadow
        >
          <cylinderGeometry args={[0.085, 0.085, 0.08, 16]} />
          <meshStandardMaterial color="#1a1a1a" roughness={0.85} metalness={0.1} />
        </mesh>
      ))}

      {/* Hubcaps on wheels */}
      {[
        [-0.18, 0.04, -0.26],
        [-0.18, 0.04, 0.26],
        [0.35, 0.04, -0.26],
        [0.35, 0.04, 0.26],
      ].map((wheelPos, idx) => (
        <mesh key={`hubcap-${idx}`} position={wheelPos} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.05, 0.05, 0.01, 12]} />
          <meshStandardMaterial color="#444444" metalness={0.6} roughness={0.4} />
        </mesh>
      ))}

      {/* Text label on side (AMBULANCE) */}
      <mesh position={[0.1, 0.25, -0.295]} rotation={[0, 0, 0]}>
        <planeGeometry args={[0.25, 0.08]} />
        <meshBasicMaterial color="#ef4444" transparent opacity={1} />
      </mesh>

      {/* Side mirror */}
      <mesh position={[-0.05, 0.18, -0.28]}>
        <boxGeometry args={[0.04, 0.08, 0.04]} />
        <meshStandardMaterial color="#333333" metalness={0.7} roughness={0.3} />
      </mesh>
    </group>
  );
}
