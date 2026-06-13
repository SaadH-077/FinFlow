import { Grid, Stars } from "@react-three/drei";

export default function Environment() {
  return (
    <>
      <color attach="background" args={["#05070d"]} />
      <fog attach="fog" args={["#05070d", 40, 170]} />

      <ambientLight intensity={0.35} />
      <hemisphereLight args={["#9fc4ff", "#0a0e18", 0.5]} />
      <directionalLight position={[20, 40, 20]} intensity={0.8} color="#cfe0ff" />
      <pointLight position={[-40, 10, 10]} intensity={120} color="#3fe0d0" distance={90} />
      <pointLight position={[35, 18, -10]} intensity={120} color="#a78bfa" distance={90} />

      <Stars radius={140} depth={60} count={4500} factor={4} saturation={0} fade speed={0.5} />

      {/* a luminous reference grid far below the spine */}
      <Grid
        position={[0, -13, 0]}
        args={[400, 400]}
        cellSize={3}
        cellThickness={0.6}
        cellColor="#16314a"
        sectionSize={18}
        sectionThickness={1.1}
        sectionColor="#22506f"
        fadeDistance={190}
        fadeStrength={1.4}
        infiniteGrid
      />
    </>
  );
}
