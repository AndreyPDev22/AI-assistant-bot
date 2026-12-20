import { ref } from 'vue';
import { defineStore } from 'pinia';
import { toast } from 'vue3-toastify';

import type { Message, MessagePayload } from '@/modules/message';
import { getErrorMessage } from '@/shared/api/client';

import { getChatRepository } from '../api/repository';
import type { Chat } from './chat';

export const useChatStore = defineStore('chat', () => {
  const chats = ref<Chat[]>([]);
  const messages = ref<Message[]>([]);
  const currentChatId = ref<string | null>(null);
  const pendingReplies = ref(new Set<string>());

  let draftChat: Chat | null = null;

  let session = 0;

  function reset() {
    session++;
    chats.value = [];
    messages.value = [];
    currentChatId.value = null;
    draftChat = null;
    pendingReplies.value.clear();
  }

  async function fetchChats() {
    const requestSession = session;
    const result = await getChatRepository().getChats();
    if (session === requestSession) {
      chats.value = result;
    }
  }

  async function fetchMessages(chatId: string) {
    const requestSession = session;
    currentChatId.value = chatId;

    const fetchedMessages = await getChatRepository().getMessages(chatId);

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

  async function trackReply(id: string, reply: Promise<Chat>, requestSession: number) {
    if (session === requestSession) {
      pendingReplies.value.add(id);
    }

    let updated: Chat | undefined;

    try {
      updated = await reply;
    } catch (error) {
      if (session === requestSession && pendingReplies.value.has(id)) {
        toast.error(getErrorMessage(error, 'Не удалось получить ответ. Попробуйте ещё раз.'));
      }
    }

    if (session !== requestSession || !pendingReplies.value.has(id)) {
      return;
    }

    pendingReplies.value.delete(id);

    if (!updated) {
      return;
    }

    moveChatToTop(updated);

    if (currentChatId.value === id) {
      messages.value = [...updated.messages];
    }
  }

  async function submit(target: Chat | string, payload: MessagePayload) {
    const requestSession = session;
    const { message, reply } = await getChatRepository().sendMessage(target, payload);
    if (reply) {
      const id = typeof target === 'string' ? target : target.id;
      void trackReply(id, reply, requestSession);
    }
    return message;
  }

  async function sendMessageToNewChat(payload: MessagePayload) {
    const requestSession = session;
    const newChat = draftChat ?? (await getChatRepository().createChat());
    if (session !== requestSession) {
      return;
    }
    draftChat = newChat;
    const message = await submit(newChat, payload);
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
    const message = await submit(chatId, payload);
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
    if (chatId && pendingReplies.value.has(chatId)) {
      return;
    }
    return chatId ? sendMessageToChat(chatId, payload) : sendMessageToNewChat(payload);
  }

  async function toggleFavorite(chatId: string) {
    let response: Chat;

    try {
      response = await getChatRepository().toggleFavorite(chatId);
    } catch {
      throw new Error('Не удалось изменить статус чата');
    }

    if (response) {
      chats.value = chats.value.map((chat) => (chat.id === chatId ? response : chat));
    }
  }

  async function deleteChat(chatId: string) {
    try {
      await getChatRepository().deleteChat(chatId);
    } catch {
      throw new Error('Не удалось удалить чат');
    }

    pendingReplies.value.delete(chatId);
    chats.value = chats.value.filter((chat) => chat.id !== chatId);
  }

  return {
    reset,
    pendingReplies,
    chats,
    messages,
    fetchChats,
    fetchMessages,
    sendMessage,
    deleteChat,
    toggleFavorite,
  };
});
