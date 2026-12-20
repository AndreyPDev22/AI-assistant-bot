export enum SenderRole {
  USER = 'user',
  ASSISTANT = 'assistant',
}

export type MessageFile = {
  id: string;
  name: string;
  url: string;
  localFile?: File;
};

export interface Message {
  id: string;
  senderRole: SenderRole;
  text: string;
  files?: MessageFile[];
}

export type MessagePayload = { text: string; files?: File[] };
