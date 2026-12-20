import Dexie, { type Table } from 'dexie';

import { SenderRole, type Message } from '@/modules/message';

import { apiRequest } from '@/shared/api/client';
import { MAX_GUEST_MESSAGE_LENGTH } from '@/shared/constants';
import { i18n } from '@/shared/i18n';

import type { Chat } from '../model/chat';
import type { ChatRepository } from './repository';

const db = new Dexie('polaid-guest');
db.version(1).stores({ chats: 'id, updatedAt' });

const chats: Table<Chat, string> = db.table('chats');

async function findChat(id: string) {
  const chat = await chats.get(id);
  if (!chat) {
    throw new Error('Чат не найден');
  }
  return chat;
}

function update(id: string, change: (chat: Chat) => void) {
  return db.transaction('rw', chats, async () => {
    const chat = await findChat(id);
    change(chat);
    await chats.put(chat);
    return chat;
  });
}

export const guestChatApi: ChatRepository = {
  getChats: () => chats.orderBy('updatedAt').reverse().toArray(),
  getMessages: async (id) => (await findChat(id)).messages,
  deleteChat: (id) => chats.delete(id),
  toggleFavorite: (id) =>
    update(id, (chat) => {
      chat.isFavorite = !chat.isFavorite;
    }),
  async createChat() {
    const now = new Date().toISOString();
    return {
      id: crypto.randomUUID(),
      createdAt: now,
      updatedAt: now,
      isFavorite: false,
      messages: [],
    };
  },
  async sendMessage(target, payload) {
    const message: Message = {
      id: crypto.randomUUID(),
      senderRole: SenderRole.USER,
      text: payload.text,
      files: payload.files?.map((file) => ({
        id: crypto.randomUUID(),
        name: file.name,
        url: '',
        localFile: file,
      })),
    };

    let chat: Chat;
    if (typeof target === 'string') {
      chat = await append(target, message);
    } else {
      chat = { ...target, messages: [message] };
      await chats.add(chat);
    }
    return { message, reply: requestGuestReply(chat) };
  },
};

function append(id: string, message: Message) {
  return update(id, (chat) => {
    chat.messages.push(message);
    chat.updatedAt = new Date().toISOString();
  });
}

async function requestGuestReply(chat: Chat) {
  const current = chat.messages[chat.messages.length - 1]!;
  const body = new FormData();
  body.set('text', current.text);
  body.set('language', i18n.global.locale.value);
  body.set(
    'history',
    JSON.stringify(
      chat.messages.slice(-11, -1).map((message) => ({
        role: message.senderRole,
        text: message.text.slice(0, MAX_GUEST_MESSAGE_LENGTH),
      })),
    ),
  );
  for (const file of current.files ?? []) {
    if (file.localFile) {
      body.append('files', file.localFile, file.name);
    }
  }
  const reply = await apiRequest<Message>('/api/chats/guest', {
    method: 'POST',
    credentials: 'omit',
    body,
  });
  return append(chat.id, { ...reply, id: crypto.randomUUID() });
}
