import { useMemo, useRef, useCallback, useEffect } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';

/*
  CityScene — Performance-optimized single component
  ═══════════════════════════════════════════════════
  Instead of 100+ individual <mesh> React components (each causing a draw call
  and React reconciliation), this component uses THREE.InstancedMesh to batch
  all buildings into a SINGLE draw call, and merged BufferGeometry for roads.

  Performance gains:
    - Buildings: 100 individual meshes → 1 instanced mesh (1 draw call)
    - Roads:     ~180 individual meshes → 2 merged meshes (normal + blocked)
    - Raycasting: disabled on buildings; custom raycast on ground plane only
    - useFrame:  1 callback total instead of 100+
*/

// ── Color palette ──
const TYPE_COLORS = {
  Residential:    new THREE.Color('#6366f1'),
  Industrial:     new THREE.Color('#f59e0b'),
  Hospital:       new THREE.Color('#ef4444'),
  School:         new THREE.Color('#3b82f6'),
  PowerPlant:     new THREE.Color('#8b5cf6'),
  AmbulanceDepot: new THREE.Color('#ec4899'),
};

function riskColor(riskIndex) {
  if (riskIndex >= 0.7) return new THREE.Color('#ef4444');
  if (riskIndex >= 0.4) return new THREE.Color('#f59e0b');
  return new THREE.Color('#10b981');
}

function getBuildingHeight(node) {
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
}

function getBuildingWidth(type) {
  switch (type) {
    case 'Hospital':       return 1.3;
    case 'Industrial':     return 1.4;
    case 'PowerPlant':     return 1.2;
    case 'School':         return 1.2;
    case 'AmbulanceDepot': return 1.0;
    default:               return 0.9;
  }
}

// ── Shared geometry / materials (created once) ──
const _boxGeo = new THREE.BoxGeometry(1, 1, 1);
const _mat = new THREE.MeshStandardMaterial({ metalness: 0.15, roughness: 0.65 });

const _dummy = new THREE.Object3D();
const _color = new THREE.Color();

function buildPathSegments(path) {
  if (!path || path.length < 2) return { points: [], segments: [], totalLength: 0 };

  const points = path.map(([r, c]) => new THREE.Vector3(c * 2, 0.62, r * 2));
  const segments = [];
  let totalLength = 0;

  for (let i = 0; i < points.length - 1; i += 1) {
    const a = points[i];
    const b = points[i + 1];
    const len = a.distanceTo(b);
    if (len > 0.0001) {
      segments.push({ a, b, len });
      totalLength += len;
    }
  }

  return { points, segments, totalLength };
}

function samplePathPoint(route, distanceAlong) {
  if (!route || route.totalLength <= 0 || route.segments.length === 0) {
    return null;
  }

  const clampedDistance = Math.max(0, Math.min(distanceAlong, route.totalLength));
  let remaining = clampedDistance;
  for (let i = 0; i < route.segments.length; i += 1) {
    const seg = route.segments[i];
    if (remaining <= seg.len) {
      const t = seg.len > 0 ? remaining / seg.len : 0;
      return new THREE.Vector3().lerpVectors(seg.a, seg.b, t);
    }
    remaining -= seg.len;
  }

  return route.segments[route.segments.length - 1].b.clone();
}

export default function CityScene({ cityState, activeView, onHoverNode }) {
  const buildingsRef = useRef();
  const groundRef = useRef();
  const blockedRoadMatRef = useRef();
  const emergencyPathMatRef = useRef();
  const heatHighMatRef = useRef();
  const heatMedMatRef = useRef();
  const heatLowMatRef = useRef();
  const markerGroupRef = useRef();
  const policeGroupRef = useRef();
  const civilianGroupRef = useRef();
  const ambulanceAvatarRef = useRef();
  const ambulanceEmojiRef = useRef();
  const ambulanceLightRef = useRef();
  const ambulancePanelRef = useRef();
  const { raycaster, pointer, camera } = useThree();

  const nodes = cityState?.nodes || [];
  const roads = cityState?.roads || [];
  const rows = cityState?.rows || 10;
  const cols = cityState?.cols || 10;

  // ── Lookup sets ──
  const ambulanceSet = useMemo(() => {
    const s = new Set();
    (cityState?.ambulance_positions || []).forEach(([r, c]) => s.add(`${r},${c}`));
    return s;
  }, [cityState?.ambulance_positions]);

  const policeSet = useMemo(() => {
    const s = new Set();
    (cityState?.police_positions || []).forEach(([r, c]) => s.add(`${r},${c}`));
    return s;
  }, [cityState?.police_positions]);

  // ── Build instanced mesh data ──
  // In 'roads' view, flatten buildings so the road network is clearly visible
  const isRoadView = activeView === 'roads';

  const buildingData = useMemo(() => {
    return nodes.map((node) => {
      const fullHeight = getBuildingHeight(node);
      const fullWidth = getBuildingWidth(node.type);
      // In road view: tiny flat markers; otherwise full buildings
      const height = isRoadView ? 0.15 : fullHeight;
      const width = isRoadView ? 0.5 : fullWidth;
      const x = node.col * 2;
      const z = node.row * 2;
      const color = activeView === 'crime'
        ? riskColor(node.risk_index ?? 0)
        : (TYPE_COLORS[node.type] || new THREE.Color('#ffffff'));
      return { node, height, width, x, z, color };
    });
  }, [nodes, activeView, isRoadView]);

  // Update instanced mesh transforms + colors
  useMemo(() => {
    const mesh = buildingsRef.current;
    if (!mesh || buildingData.length === 0) return;

    buildingData.forEach((b, i) => {
      _dummy.position.set(b.x, b.height / 2, b.z);
      _dummy.scale.set(b.width, b.height, b.width);
      _dummy.updateMatrix();
      mesh.setMatrixAt(i, _dummy.matrix);
      mesh.setColorAt(i, b.color);
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [buildingData]);

  // ── Road merged geometry ──
  // Roads are wider in 'roads' view for emphasis
  const { normalRoadGeo, blockedRoadGeo } = useMemo(() => {
    const normalPositions = [];
    const blockedPositions = [];

    // Wider roads in dedicated road view
    const roadW = isRoadView ? 0.35 : 0.28;
    const blockedW = isRoadView ? 0.45 : 0.38;
    const roadY = 0.08; // raised above ground to prevent z-fighting

    roads.forEach((road) => {
      const [r1, c1] = road.from;
      const [r2, c2] = road.to;
      const x1 = c1 * 2, z1 = r1 * 2;
      const x2 = c2 * 2, z2 = r2 * 2;
      const midX = (x1 + x2) / 2;
      const midZ = (z1 + z2) / 2;
      const dx = x2 - x1;
      const dz = z2 - z1;
      const length = Math.sqrt(dx * dx + dz * dz);
      const angle = Math.atan2(dx, dz);

      const w = road.blocked ? blockedW : roadW;
      const cos = Math.cos(angle);
      const sin = Math.sin(angle);
      const halfW = w / 2;
      const halfL = length / 2;

      // 4 rotated corners of the road quad
      const corners = [
        [-halfW * cos - (-halfL) * sin + midX, roadY, -halfW * (-sin) - (-halfL) * cos + midZ],
        [ halfW * cos - (-halfL) * sin + midX, roadY,  halfW * (-sin) - (-halfL) * cos + midZ],
        [ halfW * cos - ( halfL) * sin + midX, roadY,  halfW * (-sin) - ( halfL) * cos + midZ],
        [-halfW * cos - ( halfL) * sin + midX, roadY, -halfW * (-sin) - ( halfL) * cos + midZ],
      ];

      const target = road.blocked ? blockedPositions : normalPositions;
      target.push(...corners[0], ...corners[1], ...corners[2]);
      target.push(...corners[0], ...corners[2], ...corners[3]);
    });

    const makeGeo = (positions) => {
      if (positions.length === 0) return null;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
      geo.computeVertexNormals();
      return geo;
    };

    return {
      normalRoadGeo: makeGeo(normalPositions),
      blockedRoadGeo: makeGeo(blockedPositions),
    };
  }, [roads, isRoadView]);

  // ── Ground plane grid ──
  const gridGeo = useMemo(() => {
    const positions = [];
    const w = 0.02, h = 0.003;

    // Horizontal lines
    for (let i = 0; i <= rows; i++) {
      const z = i * 2 - 1;
      const x1 = -1, x2 = (cols - 1) * 2 + 1;
      const midX = (x1 + x2) / 2;
      const len = x2 - x1;
      // Simple flat quad
      positions.push(
        midX - len/2, 0.01, z - w/2,
        midX + len/2, 0.01, z - w/2,
        midX + len/2, 0.01, z + w/2,
        midX - len/2, 0.01, z - w/2,
        midX + len/2, 0.01, z + w/2,
        midX - len/2, 0.01, z + w/2,
      );
    }
    // Vertical lines
    for (let j = 0; j <= cols; j++) {
      const x = j * 2 - 1;
      const z1 = -1, z2 = (rows - 1) * 2 + 1;
      const midZ = (z1 + z2) / 2;
      const len = z2 - z1;
      positions.push(
        x - w/2, 0.01, midZ - len/2,
        x + w/2, 0.01, midZ - len/2,
        x + w/2, 0.01, midZ + len/2,
        x - w/2, 0.01, midZ - len/2,
        x + w/2, 0.01, midZ + len/2,
        x - w/2, 0.01, midZ + len/2,
      );
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.computeVertexNormals();
    return geo;
  }, [rows, cols]);

  // ── Crime heatmap tiles ──
  const heatmapGeo = useMemo(() => {
    if (activeView !== 'crime') return null;
    // Group tiles by risk level for batching
    const highPos = [], medPos = [], lowPos = [];

    nodes.forEach((node) => {
      const x = node.col * 2;
      const z = node.row * 2;
      const s = 0.9; // half-size of tile
      const y = 0.02;
      const quad = [
        x - s, y, z - s, x + s, y, z - s, x + s, y, z + s,
        x - s, y, z - s, x + s, y, z + s, x - s, y, z + s,
      ];
      const ri = node.risk_index ?? 0;
      if (ri >= 0.7) highPos.push(...quad);
      else if (ri >= 0.4) medPos.push(...quad);
      else lowPos.push(...quad);
    });

    const makeGeo = (p) => {
      if (p.length === 0) return null;
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
      g.computeVertexNormals();
      return g;
    };

    return { high: makeGeo(highPos), med: makeGeo(medPos), low: makeGeo(lowPos) };
  }, [nodes, activeView]);

  // ── Emergency path ──
  const emergencyGeo = useMemo(() => {
    const path = cityState?.emergency_path;
    if (!path || path.length < 2) return null;

    const positions = [];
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
      const w = 0.12;
      const halfW = w / 2;
      const halfL = length / 2;
      const cos = Math.cos(angle);
      const sin = Math.sin(angle);

      const corners = [
        [-halfW * cos - (-halfL) * sin + midX, 0.14, -halfW * (-sin) - (-halfL) * cos + midZ],
        [ halfW * cos - (-halfL) * sin + midX, 0.14,  halfW * (-sin) - (-halfL) * cos + midZ],
        [ halfW * cos - ( halfL) * sin + midX, 0.14,  halfW * (-sin) - ( halfL) * cos + midZ],
        [-halfW * cos - ( halfL) * sin + midX, 0.14, -halfW * (-sin) - ( halfL) * cos + midZ],
      ];
      positions.push(
        ...corners[0], ...corners[1], ...corners[2],
        ...corners[0], ...corners[2], ...corners[3],
      );
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.computeVertexNormals();
    return geo;
  }, [cityState?.emergency_path]);

  // ── Ambulance + police markers (few objects, OK as individual) ──
  const ambulanceMarkers = useMemo(() => {
    if (activeView !== 'all' && activeView !== 'ambulance') return [];
    return (cityState?.ambulance_positions || []).map(([r, c], i) => ({
      key: `amb-${i}`, x: c * 2, z: r * 2,
    }));
  }, [cityState?.ambulance_positions, activeView]);

  const policeMarkers = useMemo(() => {
    return (cityState?.police_positions || []).map(([r, c], i) => ({
      key: `pol-${i}`, x: c * 2, z: r * 2,
    }));
  }, [cityState?.police_positions]);

  // Emergency team
  const teamRef = useRef();
  const teamPos = cityState?.emergency_team_pos;

  const emergencyRoute = useMemo(() => {
    return buildPathSegments(cityState?.emergency_path || []);
  }, [cityState?.emergency_path]);

  const ambulancePrevPosRef = useRef(new THREE.Vector3());
  const routeTargetIndexRef = useRef(1);
  const routeSignatureRef = useRef('');

  const firstAmbulanceWorld = useMemo(() => {
    const p = cityState?.ambulance_positions?.[0];
    if (!p) return null;
    return new THREE.Vector3(p[1] * 2, 0.62, p[0] * 2);
  }, [cityState?.ambulance_positions]);

  const ambulanceEmojiTexture = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 128;
    canvas.height = 128;
    const ctx = canvas.getContext('2d');

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = 'rgba(8, 15, 30, 0.78)';
    if (typeof ctx.roundRect === 'function') {
      ctx.beginPath();
      ctx.roundRect(8, 8, 112, 112, 20);
      ctx.fill();
    } else {
      ctx.fillRect(8, 8, 112, 112);
    }
    ctx.font = '72px Segoe UI Emoji';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('🚑', 64, 68);

    const texture = new THREE.CanvasTexture(canvas);
    texture.needsUpdate = true;
    return texture;
  }, []);

  const ambulancePanelTexture = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 256;
    canvas.height = 128;
    const ctx = canvas.getContext('2d');

    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, 256, 128);
    ctx.fillStyle = '#ef4444';
    ctx.fillRect(18, 18, 220, 92);
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(108, 40, 40, 48);
    ctx.fillRect(94, 54, 68, 20);
    ctx.fillStyle = '#0f172a';
    ctx.font = 'bold 22px Segoe UI';
    ctx.textAlign = 'right';
    ctx.fillText('CITYMIND EMS', 232, 78);

    const texture = new THREE.CanvasTexture(canvas);
    texture.needsUpdate = true;
    return texture;
  }, []);

  const emergencyRouteSignature = useMemo(() => {
    return (cityState?.emergency_path || []).map(([r, c]) => `${r},${c}`).join('|');
  }, [cityState?.emergency_path]);

  useEffect(() => {
    if (!ambulanceAvatarRef.current || emergencyRoute.points.length === 0) {
      routeTargetIndexRef.current = 1;
      routeSignatureRef.current = emergencyRouteSignature;
      return;
    }

    if (routeSignatureRef.current === emergencyRouteSignature) return;

    const current = ambulanceAvatarRef.current.position;
    let nearestIdx = 0;
    let nearestDist = Infinity;

    emergencyRoute.points.forEach((p, idx) => {
      const d = p.distanceToSquared(current);
      if (d < nearestDist) {
        nearestDist = d;
        nearestIdx = idx;
      }
    });

    routeTargetIndexRef.current = Math.min(nearestIdx + 1, emergencyRoute.points.length - 1);
    routeSignatureRef.current = emergencyRouteSignature;
  }, [emergencyRoute, emergencyRouteSignature]);

  const nowSeconds = useRef(0);

  // ── Single useFrame for all animation ──
  useFrame((state, delta) => {
    nowSeconds.current = state.clock.elapsedTime;

    if (teamRef.current && teamPos) {
      teamRef.current.position.y = 1.2 + Math.sin(nowSeconds.current * 4) * 0.2;
      teamRef.current.rotation.y = nowSeconds.current * 2;
    }

    if (blockedRoadMatRef.current) {
      blockedRoadMatRef.current.emissiveIntensity = 0.35 + Math.sin(nowSeconds.current * 5) * 0.2;
    }

    if (emergencyPathMatRef.current) {
      emergencyPathMatRef.current.opacity = 0.55 + Math.sin(nowSeconds.current * 8) * 0.25;
      emergencyPathMatRef.current.emissiveIntensity = 0.35 + Math.sin(nowSeconds.current * 3.5) * 0.2;
    }

    if (heatHighMatRef.current) {
      heatHighMatRef.current.opacity = 0.28 + Math.sin(nowSeconds.current * 3.2) * 0.1;
    }
    if (heatMedMatRef.current) {
      heatMedMatRef.current.opacity = 0.24 + Math.sin(nowSeconds.current * 2.6 + 0.8) * 0.08;
    }
    if (heatLowMatRef.current) {
      heatLowMatRef.current.opacity = 0.2 + Math.sin(nowSeconds.current * 2.1 + 1.4) * 0.06;
    }

    if (markerGroupRef.current) {
      markerGroupRef.current.children.forEach((child, index) => {
        const t = nowSeconds.current + index * 0.7;
        child.position.y = Math.sin(t * 2.5) * 0.05;
        const cross = child.children[1];
        if (cross) {
          cross.position.y = 3.2 + Math.sin(t * 3.2) * 0.15;
          cross.rotation.y += 0.015;
        }
      });
    }

    if (policeGroupRef.current) {
      policeGroupRef.current.children.forEach((child, index) => {
        const t = nowSeconds.current * 2.8 + index;
        child.position.y = 0.25 + Math.sin(t) * 0.08;
      });
    }

    if (civilianGroupRef.current) {
      civilianGroupRef.current.children.forEach((child, index) => {
        const t = nowSeconds.current * 3 + index * 0.6;
        const s = 1 + Math.sin(t) * 0.2;
        child.scale.set(s, s, s);
      });
    }

    if (ambulanceAvatarRef.current) {
      const prevPos = ambulancePrevPosRef.current.clone();

      if (emergencyRoute.points.length > 1) {
        const speed = 3.4;
        const maxStep = speed * delta;
        const points = emergencyRoute.points;
        const targetIdx = routeTargetIndexRef.current;
        const target = points[Math.min(targetIdx, points.length - 1)];

        ambulanceAvatarRef.current.position.y = 0.62;
        ambulanceAvatarRef.current.position.lerp(target, Math.min(1, maxStep / ambulanceAvatarRef.current.position.distanceTo(target)));

        if (ambulanceAvatarRef.current.position.distanceToSquared(target) < 0.003) {
          routeTargetIndexRef.current = Math.min(targetIdx + 1, points.length - 1);
        }
      } else {
        let fallbackPos = firstAmbulanceWorld?.clone();
        if (!fallbackPos && teamPos) {
          fallbackPos = new THREE.Vector3(teamPos[1] * 2, 0.62, teamPos[0] * 2);
        }
        if (!fallbackPos) {
          fallbackPos = new THREE.Vector3((cols - 1), 0.62, (rows - 1));
        }
        ambulanceAvatarRef.current.position.lerp(fallbackPos, 0.18);
      }

      ambulancePrevPosRef.current.copy(ambulanceAvatarRef.current.position);

      const movementDir = new THREE.Vector3().subVectors(ambulanceAvatarRef.current.position, prevPos);
      if (movementDir.lengthSq() > 0.00005) {
        const lookTarget = ambulanceAvatarRef.current.position.clone().add(movementDir.setY(0));
        ambulanceAvatarRef.current.lookAt(
          lookTarget.x,
          ambulanceAvatarRef.current.position.y,
          lookTarget.z,
        );
      } else if (emergencyRoute.points.length > 1) {
        const nextPos = emergencyRoute.points[1];
        ambulanceAvatarRef.current.lookAt(
          nextPos.x,
          ambulanceAvatarRef.current.position.y,
          nextPos.z,
        );
      }

      ambulanceAvatarRef.current.position.y += Math.sin(nowSeconds.current * 5.5) * 0.02;
      ambulanceAvatarRef.current.rotation.z = Math.sin(nowSeconds.current * 7) * 0.03;
    }

    if (ambulanceEmojiRef.current) {
      ambulanceEmojiRef.current.quaternion.copy(camera.quaternion);
      ambulanceEmojiRef.current.position.y = 2.2 + Math.sin(nowSeconds.current * 4) * 0.12;
    }

    if (ambulanceLightRef.current) {
      ambulanceLightRef.current.emissiveIntensity = 0.8 + Math.sin(nowSeconds.current * 10) * 0.55;
    }

    if (ambulancePanelRef.current) {
      ambulancePanelRef.current.quaternion.copy(camera.quaternion);
      ambulancePanelRef.current.position.y = 1.35 + Math.sin(nowSeconds.current * 3.4) * 0.08;
    }
  });

  // ── Hover via ground plane raycast (cheap — 1 plane, not 100 meshes) ──
  const handleGroundClick = useCallback((e) => {
    e.stopPropagation();
    const point = e.point;
    // Find nearest node
    const col = Math.round(point.x / 2);
    const row = Math.round(point.z / 2);
    const node = nodes.find((n) => n.row === row && n.col === col);
    onHoverNode?.(node || null);
  }, [nodes, onHoverNode]);

  const handleGroundOut = useCallback(() => {
    onHoverNode?.(null);
  }, [onHoverNode]);

  const centerX = (cols - 1);
  const centerZ = (rows - 1);
  const gridW = (cols - 1) * 2 + 4;
  const gridD = (rows - 1) * 2 + 4;

  return (
    <group>
      {/* ── Ground plane (interactive — handles hover) ── */}
      <mesh
        ref={groundRef}
        rotation={[-Math.PI / 2, 0, 0]}
        position={[centerX, -0.05, centerZ]}
        receiveShadow
        onClick={handleGroundClick}
        onPointerMissed={() => onHoverNode?.(null)}
      >
        <planeGeometry args={[gridW, gridD]} />
        <meshStandardMaterial color="#0f172a" metalness={0.1} roughness={0.9} />
      </mesh>

      {/* ── Grid lines (single merged mesh) ── */}
      {gridGeo && (
        <mesh geometry={gridGeo}>
          <meshBasicMaterial color="#1e293b" transparent opacity={0.4} />
        </mesh>
      )}

      {/* ── Buildings — Instanced Mesh (1 draw call for all 100 buildings!) ── */}
      {buildingData.length > 0 && (
        <instancedMesh
          ref={buildingsRef}
          args={[_boxGeo, _mat, buildingData.length]}
          castShadow
          receiveShadow
        />
      )}

      {/* ── Roads — normal (single merged mesh) ── */}
      {activeView !== 'crime' && normalRoadGeo && (
        <mesh geometry={normalRoadGeo}>
          <meshStandardMaterial
            color={isRoadView ? '#64748b' : '#475569'}
            emissive={isRoadView ? '#475569' : '#1e293b'}
            emissiveIntensity={isRoadView ? 0.3 : 0.05}
            metalness={0.1}
            roughness={0.7}
          />
        </mesh>
      )}

      {/* ── Roads — blocked (single merged mesh) ── */}
      {activeView !== 'crime' && blockedRoadGeo && (
        <mesh geometry={blockedRoadGeo}>
          <meshStandardMaterial
            ref={blockedRoadMatRef}
            color="#ef4444"
            emissive="#ff0000"
            emissiveIntensity={isRoadView ? 0.6 : 0.4}
          />
        </mesh>
      )}

      {/* ── Crime heatmap tiles ── */}
      {heatmapGeo?.high && (
        <mesh geometry={heatmapGeo.high}>
          <meshBasicMaterial ref={heatHighMatRef} color="#ef4444" transparent opacity={0.35} />
        </mesh>
      )}
      {heatmapGeo?.med && (
        <mesh geometry={heatmapGeo.med}>
          <meshBasicMaterial ref={heatMedMatRef} color="#f59e0b" transparent opacity={0.3} />
        </mesh>
      )}
      {heatmapGeo?.low && (
        <mesh geometry={heatmapGeo.low}>
          <meshBasicMaterial ref={heatLowMatRef} color="#10b981" transparent opacity={0.25} />
        </mesh>
      )}

      {/* ── Emergency path (single merged mesh) ── */}
      {emergencyGeo && (
        <mesh geometry={emergencyGeo}>
          <meshStandardMaterial
            ref={emergencyPathMatRef}
            color="#06b6d4"
            emissive="#06b6d4"
            emissiveIntensity={0.5}
            transparent
            opacity={0.8}
          />
        </mesh>
      )}

      {/* ── Animated 3D ambulance avatar with emoji + picture panel ── */}
      {(teamPos || emergencyRoute.totalLength > 0 || firstAmbulanceWorld) && (
        <group ref={ambulanceAvatarRef} position={[centerX, 0.62, centerZ]}>
          <mesh castShadow receiveShadow position={[0, 0.12, 0]}>
            <boxGeometry args={[1.0, 0.24, 0.56]} />
            <meshStandardMaterial color="#ffffff" metalness={0.2} roughness={0.45} />
          </mesh>

          <mesh castShadow receiveShadow position={[0.2, 0.32, 0]}>
            <boxGeometry args={[0.42, 0.2, 0.5]} />
            <meshStandardMaterial color="#f1f5f9" metalness={0.15} roughness={0.4} />
          </mesh>

          <mesh position={[-0.08, 0.18, 0.285]} rotation={[0, 0, Math.PI / 2]}>
            <planeGeometry args={[0.2, 0.2]} />
            <meshBasicMaterial color="#ef4444" transparent opacity={0.95} />
          </mesh>
          <mesh position={[-0.08, 0.18, 0.286]} rotation={[Math.PI / 2, 0, 0]}>
            <planeGeometry args={[0.08, 0.08]} />
            <meshBasicMaterial color="#ffffff" transparent opacity={0.95} />
          </mesh>

          <mesh position={[0.1, 0.45, 0]}>
            <boxGeometry args={[0.36, 0.08, 0.08]} />
            <meshStandardMaterial
              ref={ambulanceLightRef}
              color="#fca5a5"
              emissive="#ef4444"
              emissiveIntensity={1.0}
            />
          </mesh>

          {[[-0.32, 0.04, -0.23], [0.32, 0.04, -0.23], [-0.32, 0.04, 0.23], [0.32, 0.04, 0.23]].map((wheel, idx) => (
            <mesh key={`wheel-${idx}`} position={wheel} rotation={[0, 0, Math.PI / 2]}>
              <cylinderGeometry args={[0.08, 0.08, 0.08, 10]} />
              <meshStandardMaterial color="#111827" roughness={0.9} />
            </mesh>
          ))}

          <sprite ref={ambulanceEmojiRef} position={[0, 2.2, 0]} scale={[1, 1, 1]}>
            <spriteMaterial map={ambulanceEmojiTexture} transparent depthWrite={false} />
          </sprite>

          <mesh ref={ambulancePanelRef} position={[0, 1.35, -0.95]}>
            <planeGeometry args={[1.4, 0.7]} />
            <meshBasicMaterial map={ambulancePanelTexture} transparent opacity={0.95} depthWrite={false} />
          </mesh>
        </group>
      )}

      {/* ── Emergency team marker (1 object) ── */}
      {(activeView === 'all' || activeView === 'emergency') && teamPos && (
        <mesh ref={teamRef} position={[teamPos[1] * 2, 1.2, teamPos[0] * 2]}>
          <octahedronGeometry args={[0.3, 0]} />
          <meshStandardMaterial
            color="#06b6d4"
            emissive="#06b6d4"
            emissiveIntensity={0.8}
            metalness={0.5}
            roughness={0.2}
          />
        </mesh>
      )}

      {/* ── Ambulance markers (max 3 objects) ── */}
      <group ref={markerGroupRef}>
        {ambulanceMarkers.map((m) => (
          <group key={m.key} position={[m.x, 0, m.z]}>
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]}>
              <ringGeometry args={[0.6, 0.8, 16]} />
              <meshBasicMaterial color="#ec4899" transparent opacity={0.3} side={THREE.DoubleSide} />
            </mesh>
            <group position={[0, 3.2, 0]}>
              <mesh>
                <boxGeometry args={[0.35, 0.08, 0.08]} />
                <meshStandardMaterial color="#ffffff" emissive="#ec4899" emissiveIntensity={0.6} />
              </mesh>
              <mesh>
                <boxGeometry args={[0.08, 0.08, 0.35]} />
                <meshStandardMaterial color="#ffffff" emissive="#ec4899" emissiveIntensity={0.6} />
              </mesh>
            </group>
          </group>
        ))}
      </group>

      {/* ── Police markers (max 10 small spheres) ── */}
      <group ref={policeGroupRef}>
        {policeMarkers.map((m) => (
          <mesh key={m.key} position={[m.x, 0.25, m.z]}>
            <sphereGeometry args={[0.1, 6, 6]} />
            <meshStandardMaterial color="#3b82f6" emissive="#2563eb" emissiveIntensity={0.6} />
          </mesh>
        ))}
      </group>

      {/* ── Civilian rescue markers ── */}
      <group ref={civilianGroupRef}>
        {(cityState?.civilians_to_rescue || []).map(([r, c], i) => {
          const isRescued = (cityState?.rescued_civilians || [])
            .some(([rr, rc]) => rr === r && rc === c);
          return (
            <mesh key={`civ-${i}`} position={[c * 2, 0.3, r * 2]}>
              <sphereGeometry args={[0.15, 6, 6]} />
              <meshStandardMaterial
                color={isRescued ? '#10b981' : '#f59e0b'}
                emissive={isRescued ? '#10b981' : '#f59e0b'}
                emissiveIntensity={0.5}
              />
            </mesh>
          );
        })}
      </group>
    </group>
  );
}
