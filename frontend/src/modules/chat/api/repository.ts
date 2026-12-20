import type { Message, MessagePayload } from '@/modules/message';
import { useUserStore } from '@/modules/user';

import type { Chat } from '../model/chat';
import { chatApi } from './chat';
import { guestChatApi } from './guestChat';

export interface ChatRepository {
  getChats(): Promise<Chat[]>;
  createChat(): Promise<Chat>;
  getMessages(chatId: string): Promise<Message[]>;
  sendMessage(
    target: Chat | string,
    payload: MessagePayload,
  ): Promise<{
    message: Message;
    reply?: Promise<Chat>;
  }>;
  toggleFavorite(chatId: string): Promise<Chat>;
  deleteChat(chatId: string): Promise<void>;
}

export function getChatRepository(): ChatRepository {
  return useUserStore().user ? chatApi : guestChatApi;
}
