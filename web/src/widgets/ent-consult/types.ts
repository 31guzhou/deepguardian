export interface FormData {
  companyName: string;
  contactPerson: string;
  contactPhone: string;
  contactEmail: string;
  consultationType: string;
  contentTypes: string[];
  expectedVolume: string;
  specificNeeds: string;
  captchaCode: string;
  userAgreement: boolean;
}

export interface FormErrors {
  companyName: boolean;
  contactPerson: boolean;
  contactPhone: boolean;
  contactEmail: boolean;
  consultationType: boolean;
  specificNeeds: boolean;
  captchaCode: boolean;
  userAgreement: boolean;
}