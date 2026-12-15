import { ref } from 'vue';
import { defineStore } from 'pinia';

import type { Message, MessagePayload } from '@/modules/message';

import { chatApi } from '../api/chat';
import type { Chat } from './chat';

export const useChatStore = defineStore('chat', () => {
  const chats = ref<Chat[]>([]);
  const messages = ref<Message[]>([]);
  const currentChatId = ref<string | null>(null);

  let draftChat: Chat | null = null;

  let session = 0;

  function reset() {
    session++;
    chats.value = [];
    messages.value = [];
    currentChatId.value = null;
    draftChat = null;
  }

  async function fetchChats() {
    const requestSession = session;
    const result = await chatApi.getChats();
    if (session === requestSession) {
      chats.value = result;
    }
  }

  async function fetchMessages(chatId: string) {
    const requestSession = session;
    currentChatId.value = chatId;

    const fetchedMessages = await chatApi.getMessages(chatId);

    if (session === requestSession && currentChatId.value === chatId) {
      messages.value = fetchedMessages;
    }
  }

  function moveChatToTop(chat: Chat) {
    chats.value = [
      chat,
      ...chats.value.filter((item) => {
        return item.id !== chat.id;
      }),
    ];
  }

  async function sendMessageToNewChat(payload: MessagePayload) {
    const requestSession = session;
    const newChat = draftChat ?? (await chatApi.createChat());
    if (session !== requestSession) {
      return;
    }
    draftChat = newChat;
    const message = await chatApi.sendMessage(newChat.id, payload);
    if (session !== requestSession) {
      return;
    }

    draftChat = null;
    currentChatId.value = newChat.id;
    messages.value = [message];
    moveChatToTop({ ...newChat, messages: [message], updatedAt: new Date().toISOString() });

    return { chatId: newChat.id, message };
  }

  async function sendMessageToChat(chatId: string, payload: MessagePayload) {
    const requestSession = session;
    const message = await chatApi.sendMessage(chatId, payload);
    if (session !== requestSession) {
      return;
    }

    if (currentChatId.value === chatId) {
      messages.value.push(message);
    }

    const chat = chats.value.find((item) => {
      return item.id === chatId;
    });

    if (chat) {
      chat.messages.push(message);
      chat.updatedAt = new Date().toISOString();
      moveChatToTop(chat);
    }

    return { chatId, message };
  }

  function sendMessage(chatId: string | undefined, payload: MessagePayload) {
    return chatId ? sendMessageToChat(chatId, payload) : sendMessageToNewChat(payload);
  }

  async function toggleFavorite(chatId: string) {
    let response: Chat;

    try {
      response = await chatApi.toggleFavorite(chatId);
    } catch {
      throw new Error('Не удалось изменить статус чата');
    }

    if (response) {
      chats.value = chats.value.map((chat) => (chat.id === chatId ? response : chat));
    }
  }

  async function deleteChat(chatId: string) {
    try {
      await chatApi.deleteChat(chatId);
    } catch {
      throw new Error('Не удалось удалить чат');
    }

    chats.value = chats.value.filter((chat) => chat.id !== chatId);
  }

  return {
    reset,
    chats,
    messages,
    fetchChats,
    fetchMessages,
    sendMessage,
    deleteChat,
    toggleFavorite,
  };
});
