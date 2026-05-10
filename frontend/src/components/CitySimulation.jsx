import { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { OrbitControls, Stars } from '@react-three/drei';
import * as THREE from 'three';
import CityScene from './CityScene';
import Sidebar from './Sidebar';

const API_BASE = '/api';

function CameraRig({ activeView, rows, cols, controlsRef }) {
  const { camera } = useThree();
  const targetCameraPos = useRef(new THREE.Vector3());
  const targetLookAt = useRef(new THREE.Vector3());

  const centerTarget = useMemo(() => [cols - 1, 0, rows - 1], [cols, rows]);

  const viewCameraMap = useMemo(() => ({
    all: [25, 22, 25],
    roads: [22, 18, 22],
    crime: [18, 34, 18],
    ambulance: [16, 20, 28],
    emergency: [30, 20, 12],
  }), []);

  useFrame((_, delta) => {
    const controls = controlsRef.current;
    const targetPos = viewCameraMap[activeView] || viewCameraMap.all;
    const smooth = Math.min(1, delta * 2.2);

    targetCameraPos.current.set(targetPos[0], targetPos[1], targetPos[2]);
    camera.position.lerp(targetCameraPos.current, smooth);

    if (controls) {
      targetLookAt.current.set(centerTarget[0], 0, centerTarget[2]);
      controls.target.lerp(targetLookAt.current, smooth);
      controls.update();
    }
  });

  return null;
}

export default function CitySimulation() {
  const [cityState, setCityState] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [activeView, setActiveView] = useState('all');
  const [hoveredNode, setHoveredNode] = useState(null);
  const [initialized, setInitialized] = useState(false);
  const controlsRef = useRef();

  // ── API Helpers ──
  const apiCall = useCallback(async (endpoint, method = 'POST') => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method,
        headers: { 'Content-Type': 'application/json' },
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } catch (err) {
      setError(err.message);
      console.error(`API error (${endpoint}):`, err);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const handleInit = useCallback(async () => {
    const data = await apiCall('/init');
    if (data?.state) { setCityState(data.state); setInitialized(true); }
  }, [apiCall]);

  const handleStep = useCallback(async () => {
    const data = await apiCall('/step');
    if (data?.state) setCityState(data.state);
  }, [apiCall]);

  const handleSimulate = useCallback(async () => {
    const data = await apiCall('/simulate');
    if (data?.state) setCityState(data.state);
  }, [apiCall]);

  const handleReset = useCallback(async () => {
    await apiCall('/reset');
    setCityState(null);
    setInitialized(false);
  }, [apiCall]);

  // Try to fetch existing state on mount
  useEffect(() => {
    (async () => {
      const data = await apiCall('/state', 'GET');
      if (data) { setCityState(data); setInitialized(true); }
    })();
  }, []);

  const gridRows = cityState?.rows || 10;
  const gridCols = cityState?.cols || 10;

  // ── Loading / empty state ──
  if (!cityState && !error) {
    return (
      <div className="citymind-app">
        <Sidebar
          cityState={null} activeView={activeView} setActiveView={setActiveView}
          onInit={handleInit} onStep={handleStep} onSimulate={handleSimulate}
          onReset={handleReset} loading={loading} initialized={false}
        />
        <div className="canvas-container">
          <div className="loading-screen" style={{ width: '100%', height: '100%' }}>
            <div className="loading-spinner" />
            <div className="loading-text">CityMind System</div>
            <div className="loading-subtext">
              {loading ? 'Initializing city simulation...' : 'Press "Initialize City" to begin'}
            </div>
            {error && <div style={{ color: 'var(--cm-danger)', marginTop: 10 }}>Error: {error}</div>}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="citymind-app">
      <Sidebar
        cityState={cityState} activeView={activeView} setActiveView={setActiveView}
        onInit={handleInit} onStep={handleStep} onSimulate={handleSimulate}
        onReset={handleReset} loading={loading} initialized={initialized}
      />

      <div className="canvas-container">
        <Canvas
          shadows
          camera={{ position: [25, 22, 25], fov: 45, near: 0.1, far: 200 }}
          gl={{ antialias: true, alpha: false, powerPreference: 'high-performance' }}
          dpr={[1, 1.5]}
          performance={{ min: 0.5 }}
          onCreated={({ gl }) => gl.setClearColor('#070b14')}
        >
          {/* Simplified lighting — 2 lights only */}
          <ambientLight intensity={0.5} color="#c0c8ff" />
          <directionalLight
            position={[20, 25, 15]}
            intensity={1.0}
            castShadow
            shadow-mapSize={[1024, 1024]}
            shadow-camera-left={-22}
            shadow-camera-right={22}
            shadow-camera-top={22}
            shadow-camera-bottom={-22}
          />

          <fog attach="fog" args={['#070b14', 40, 90]} />
          <Stars radius={80} depth={40} count={800} factor={3} saturation={0.1} fade speed={0.3} />

          <OrbitControls
            ref={controlsRef}
            makeDefault
            minDistance={8}
            maxDistance={55}
            maxPolarAngle={Math.PI / 2.15}
            target={[gridCols - 1, 0, gridRows - 1]}
            enableDamping
            dampingFactor={0.08}
          />

          <CameraRig
            activeView={activeView}
            rows={gridRows}
            cols={gridCols}
            controlsRef={controlsRef}
          />

          {/* Single scene component handles ALL 3D geometry */}
          <CityScene
            cityState={cityState}
            activeView={activeView}
            onHoverNode={setHoveredNode}
          />
        </Canvas>

        {/* Hovered node tooltip */}
        {hoveredNode && (
          <div className="tooltip-overlay fade-in">
            <h4>{hoveredNode.type} ({hoveredNode.row}, {hoveredNode.col})</h4>
            <div className="detail">
              Population: <span>{hoveredNode.population_density}</span><br />
              Crime Risk: <span style={{
                color: hoveredNode.crime_risk === 'High' ? '#ef4444'
                  : hoveredNode.crime_risk === 'Medium' ? '#f59e0b' : '#10b981'
              }}>{hoveredNode.crime_risk}</span><br />
              Risk Index: <span>{hoveredNode.risk_index}</span>
              {hoveredNode.has_police && <><br />🚔 <span>Police Deployed</span></>}
              {hoveredNode.is_primary_hospital && <><br />🏥 <span>Primary Hospital</span></>}
            </div>
          </div>
        )}

        <div className="status-bar">
          <span className="status-dot" />
          <span>CityMind Active</span>
          <span>Step {cityState.simulation_step || 0}/20</span>
          <span>Nodes: {cityState.nodes.length}</span>
          <span>Roads: {(cityState.roads || []).length}</span>
          <span>Blocked: {(cityState.roads || []).filter(r => r.blocked).length}</span>
        </div>
      </div>
    </div>
  );
}