export interface ObjectionData {
  id: string;
  reportId: string;
  submitTime: string;
  status: 'pending' | 'processing' | 'completed';
  statusText: string;
  reason: string;
  contactMethod: string;
  contactInfo: string;
  reply: string | null;
  handledAt: string;
}

export interface FormData {
  reportId: string;
  contactMethod: string;
  contactInfo: string;
  objectionReason: string;
}