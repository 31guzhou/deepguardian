import type { CSSProperties } from 'react';

export const MAX_FILES = 10;

export const IMAGE_EXT = /\.(jpe?g|png|bmp|webp|tiff?)$/i;
export const VIDEO_EXT = /\.(mp4|avi|mov|mkv|webm|m4v)$/i;
export const AUDIO_EXT = /\.wav$/i;
export const TEXT_EXT = /\.(txt|md)$/i;

export const FIELD: CSSProperties = {
  border: '1px solid var(--dg-desk-line)',
  borderRadius: 'var(--dg-r)',
  background: 'transparent',
  color: 'var(--dg-desk-text)',
};

export const OPTION: CSSProperties = { color: 'var(--dg-ink)', background: 'var(--dg-surface)' };

// dg-table 的纸面令牌在取证台内重映射，避免白色表头
export const DESK_TABLE = {
  '--dg-line': 'var(--dg-desk-line)',
  '--dg-line-2': 'var(--dg-desk-line)',
  '--dg-surface': 'var(--dg-desk-2)',
  '--dg-ink-2': 'var(--dg-desk-text-2)',
  '--dg-ink-3': 'var(--dg-desk-text-2)',
} as CSSProperties;