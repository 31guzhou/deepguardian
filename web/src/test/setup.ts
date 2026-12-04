import '@testing-library/jest-dom/vitest';
import { afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';

// vitest 未开 globals，Testing Library 不会自动 cleanup；手动清理避免跨用例 DOM 叠加。
afterEach(() => cleanup());