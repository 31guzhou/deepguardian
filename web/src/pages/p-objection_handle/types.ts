

export interface ObjectionData {
  id: string;
  reportId: string;
  submitTime: string;
  status: 'pending' | 'processing' | 'completed';
  statusText: string;
  result: string;
  reason: string;
  contactMethod: string;
  contactInfo: string;
  reply: string | null;
}

export interface FormData {
  reportId: string;
  contactMethod: string;
  contactInfo: string;
  objectionReason: string;
}

