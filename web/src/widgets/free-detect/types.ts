export type { TabType } from '../../shared/types/detect';

export interface RecentTask {
  id: string;
  contentType: string;
  submitTime: string;
  status: string;
  reportId: string | null;
  errorCode: string | null;
}