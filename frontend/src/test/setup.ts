// Extends Vitest's `expect` with jest-dom matchers (toBeInTheDocument, etc.)
// The `/vitest` subpath both registers the matchers at runtime and supplies
// the TypeScript augmentation for Vitest's `expect`, so no separate `types`
// entry is needed in tsconfig.
import "@testing-library/jest-dom/vitest";
