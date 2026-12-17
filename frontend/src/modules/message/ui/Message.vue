<template>
  <div :class="['message', { 'message--assistant': message.senderRole === SenderRole.ASSISTANT }]">
    <div
      v-if="message.files?.length"
      class="message__files"
    >
      <FilePreview
        v-for="file in message.files"
        :key="file.id"
        :file
      />
    </div>
    <!-- eslint-disable vue/no-v-html -- html очищен через DOMPurify -->
    <div
      v-if="html"
      class="message__content"
      v-html="html"
    />
    <!-- eslint-enable vue/no-v-html -->
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { marked } from 'marked';
import DOMPurify from 'dompurify';

import { SenderRole, type Message } from '../model/message';
import FilePreview from './FilePreview/FilePreview.vue';
import heartUrl from './assets/growing-heart.svg?url';

const { message } = defineProps<{
  message: Message;
}>();

const html = computed(() => {
  const markup = marked.parse(message.text, { async: false, breaks: true });
  const body = document.createElement('div');
  body.append(DOMPurify.sanitize(markup, { RETURN_DOM_FRAGMENT: true }));
  const heartPattern = /💗|\\uD83D\\uDC97/i;
  const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  while (walker.nextNode()) {
    const node = walker.currentNode as Text;
    if (heartPattern.test(node.data)) nodes.push(node);
  }

  for (const node of nodes) {
    const parts = node.data.split(heartPattern);
    const fragment = document.createDocumentFragment();
    parts.forEach((part, index) => {
      if (index) {
        const heart = document.createElement('img');
        heart.src = heartUrl;
        heart.alt = '💗';
        heart.className = 'message__heart';
        fragment.append(heart);
      }
      fragment.append(part);
    });
    node.replaceWith(fragment);
  }
  return body.innerHTML;
});
</script>

<style lang="scss" scoped>
@use '@/styles/breakpoints' as *;

.message {
  --link-color: var(--color-pink-700);
  --quote-border: var(--color-pink-400);
  --quote-text: var(--color-pink-900);
  --info-background: var(--color-pink-50);
  --border: var(--color-pink-200);

  display: flex;
  flex-direction: column;
  gap: 10px;

  margin-left: auto;

  width: max-content;
  max-width: calc(100% - 10px);

  &__content {
    padding: 10px 20px;
    border-radius: 6px;

    line-height: 1.5;
    overflow-wrap: anywhere;

    background-color: var(--color-white-50);

    > :deep(:first-child) {
      margin-top: 0;
    }

    > :deep(:last-child) {
      margin-bottom: 0;
    }

    :deep(p),
    :deep(ul),
    :deep(ol),
    :deep(blockquote),
    :deep(pre),
    :deep(table),
    :deep(hr) {
      margin: 0 0 0.75em;
    }

    :deep(h1),
    :deep(h2),
    :deep(h3),
    :deep(h4),
    :deep(h5),
    :deep(h6) {
      margin: 1em 0 0.5em;
      font-weight: 600;
      line-height: 1.25;
    }

    :deep(h1) {
      font-size: 1.5em;
    }
    :deep(h2) {
      font-size: 1.3em;
    }
    :deep(h3) {
      font-size: 1.15em;
    }
    :deep(h4),
    :deep(h5),
    :deep(h6) {
      font-size: 1em;
    }

    :deep(strong),
    :deep(b) {
      font-weight: 600;
    }

    :deep(em),
    :deep(i) {
      font-style: italic;
    }

    :deep(del),
    :deep(s) {
      text-decoration: line-through;
    }

    :deep(a) {
      color: var(--link-color);
      text-decoration: underline;
      text-underline-offset: 2px;
    }

    :deep(ul),
    :deep(ol) {
      padding-left: 1.5em;
    }

    :deep(ul) {
      list-style: disc;
    }

    :deep(ol) {
      list-style: decimal;
    }

    :deep(li) {
      margin: 0.25em 0;
    }

    :deep(li > ul),
    :deep(li > ol) {
      margin: 0.25em 0 0;
    }

    :deep(ul ul) {
      list-style: circle;
    }

    :deep(blockquote) {
      padding: 0.25em 1em;
      border-left: 4px solid var(--quote-border);
      color: var(--quote-color);
    }

    :deep(code) {
      padding: 0.15em 0.4em;
      border-radius: 4px;
      background-color: var(--info-background);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.9em;
    }

    :deep(pre) {
      padding: 12px 16px;
      border-radius: 6px;
      background-color: var(--info-background);
      overflow-x: auto;
    }

    :deep(pre code) {
      padding: 0;
      background: none;
      font-size: 0.875em;
    }

    :deep(hr) {
      border: 0;
      border-top: 1px solid var(--border-color);
    }

    :deep(table) {
      display: block;
      max-width: 100%;
      overflow-x: auto;
      border-collapse: collapse;
    }

    :deep(th),
    :deep(td) {
      padding: 6px 12px;
      border: 1px solid var(--border);
      text-align: left;
    }

    :deep(th) {
      background-color: var(--info-background);
      font-weight: 600;
    }

    :deep(img) {
      max-width: 100%;
      height: auto;
    }

    :deep(.message__heart) {
      display: inline-block;
      width: 1.2em;
      vertical-align: -0.2em;
    }
  }

  &__files {
    display: flex;
    justify-content: flex-end;
    gap: 10px;

    width: calc(100% - 10px);
  }

  &--assistant {
    margin-left: 0;
    margin-right: auto;

    .message__files {
      justify-content: flex-start;
    }
  }
}
</style>
