export type TabType = 'image' | 'deepfake' | 'audio' | 'video' | 'text' | 'custom-algorithm';

export interface RecentTask {
  id: string;
  contentType: string;
  submitTime: string;
  status: string;
  reportId: string | null;
  errorCode: string | null;
}