import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Unmount whatever a test rendered. Some test files also call cleanup themselves; that is harmless.
afterEach(cleanup);
