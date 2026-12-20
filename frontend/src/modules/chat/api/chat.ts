import type { Message } from '@/modules/message';

import { apiRequest } from '@/shared/api/client';

import type { Chat } from '../model/chat';
import type { ChatRepository } from './repository';

export const chatApi: ChatRepository = {
  getChats: () => {
    return apiRequest<Chat[]>('/api/chats');
  },

  createChat: () => {
    return apiRequest<Chat>('/api/chats', { method: 'POST' });
  },

  getMessages: (chatId: string) => {
    return apiRequest<Message[]>(`/api/chats/${chatId}/messages`);
  },

  async sendMessage(target, payload) {
    const chatId = typeof target === 'string' ? target : target.id;
    const path = `/api/chats/${chatId}/messages`;
    if (payload.files?.length) {
      const body = new FormData();
      body.append('text', payload.text);
      for (const file of payload.files) {
        body.append('files', file);
      }
      const message = await apiRequest<Message>(`${path}/upload`, { method: 'POST', body });
      return { message };
    }
    const message = await apiRequest<Message>(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return { message };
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
