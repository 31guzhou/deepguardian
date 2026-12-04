export interface ApiDetail {
  id: string;
  title: string;
  description: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  url: string;
  /** 未实现能力标注（后端 501 not_implemented） */
  statusBadge?: string;
  requestParams: Array<{
    name: string;
    type: string;
    required: boolean;
    description: string;
  }>;
  responseFields?: Array<{
    name: string;
    type: string;
    description: string;
  }>;
  codeExamples?: Array<{
    language: string;
    code: string;
  }>;
}