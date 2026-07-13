/**
 * Ambient gradient-mesh background. Add to landing/auth pages per
 * skills/FRONTEND.md UI rules.
 */
export function MeshBackground() {
  return (
    <div className="fixed inset-0 -z-10 overflow-hidden bg-surface-950">
      <div className="absolute inset-0 bg-gradient-to-br from-brand-900/40 via-surface-950 to-accent-600/20" />
      <div className="absolute top-0 left-1/4 w-96 h-96 bg-brand-500 rounded-full blur-3xl opacity-30 animate-pulse" />
      <div className="absolute bottom-0 right-1/4 w-96 h-96 bg-accent-500 rounded-full blur-3xl opacity-30 animate-pulse" />
    </div>
  );
}
