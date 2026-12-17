import type { Message, MessagePayload } from '@/modules/message';

import { apiRequest } from '@/shared/api/client';

import type { Chat } from '../model/chat';

export const chatApi = {
  getChats: () => {
    return apiRequest<Chat[]>('/api/chats');
  },

  createChat: () => {
    return apiRequest<Chat>('/api/chats', { method: 'POST' });
  },

  getMessages: (chatId: string) => {
    return apiRequest<Message[]>(`/api/chats/${chatId}/messages`);
  },

  sendMessage: (chatId: string, payload: MessagePayload) => {
    const path = `/api/chats/${chatId}/messages`;
    if (payload.files?.length) {
      const body = new FormData();
      body.append('text', payload.text);
      for (const file of payload.files) {
        body.append('files', file);
      }
      return apiRequest<Message>(`${path}/upload`, { method: 'POST', body });
    }
    return apiRequest<Message>(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  toggleFavorite: (chatId: string) => {
    return apiRequest<Chat>(`/api/chats/${chatId}/favorite`, { method: 'PATCH' });
  },

  deleteChat: async (chatId: string) => {
    await apiRequest(`/api/chats/${chatId}`, {
      method: 'DELETE',
    });
  },
};
