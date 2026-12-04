export const formatTime = (value?: string | null): string => {
  if (!value) return '—';
  return value.replace('T', ' ').slice(0, 16);
};