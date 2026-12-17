export function FilmGrain() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-[60] opacity-[0.04]"
      style={{
        backgroundImage:
          "radial-gradient(rgba(0, 0, 0, 0.7) 0.5px, transparent 0.5px)",
        backgroundSize: "4px 4px",
      }}
    />
  );
}
