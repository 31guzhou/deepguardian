/** 检测标签页（共享类型：features 与 widgets 都从这里取，避免跨层反向依赖）。 */
export type TabType = 'image' | 'deepfake' | 'audio' | 'video' | 'text' | 'custom-algorithm';