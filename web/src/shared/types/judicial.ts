export interface Task {
  id: string;
  submitTime: string;
  completeTime: string;
  contentType: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  reportId: string | null;
  errorCode: string | null;
}

export interface FileUpload {
  file: File;
  id: string;
}

export type Tone = 'forged' | 'suspect' | 'clear' | 'muted';