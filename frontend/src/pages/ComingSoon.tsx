export default function ComingSoon({ title, phase }: { title: string; phase: string }) {
  return (
    <>
      <h1 className="page-title">{title}</h1>
      <p className="page-sub">Planned for {phase || "a later phase"} of the build.</p>
      <div className="card empty">
        <h3>Not available yet</h3>
        <p>
          This section is not built yet, so it has no working actions. It will be enabled when its
          phase is delivered.
        </p>
      </div>
    </>
  );
}
