import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

export default function AmbulanceMarker({ row, col }) {
  const pulseRef = useRef();
  const crossRef = useRef();
  const x = col * 2;
  const z = row * 2;

  useFrame((state) => {
    if (pulseRef.current) {
      const s = 1 + Math.sin(state.clock.elapsedTime * 3) * 0.15;
      pulseRef.current.scale.set(s, s, s);
      pulseRef.current.material.opacity = 0.2 + Math.sin(state.clock.elapsedTime * 2) * 0.1;
    }
    if (crossRef.current) {
      crossRef.current.rotation.y += 0.01;
    }
  });

  return (
    <group position={[x, 0, z]}>
      {/* Pulsing base ring */}
      <mesh ref={pulseRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]}>
        <ringGeometry args={[0.6, 0.8, 24]} />
        <meshBasicMaterial color="#ec4899" transparent opacity={0.3} side={THREE.DoubleSide} />
      </mesh>

      {/* Floating cross symbol */}
      <group ref={crossRef} position={[0, 3.5, 0]}>
        <mesh>
          <boxGeometry args={[0.4, 0.1, 0.1]} />
          <meshStandardMaterial color="#ffffff" emissive="#ec4899" emissiveIntensity={0.8} />
        </mesh>
        <mesh>
          <boxGeometry args={[0.1, 0.1, 0.4]} />
          <meshStandardMaterial color="#ffffff" emissive="#ec4899" emissiveIntensity={0.8} />
        </mesh>
      </group>
    </group>
  );
}
