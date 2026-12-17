<template>
  <div
    :class="[
      'message-input',
      {
        'message-input--expanded': isExpanded,
        'message-input--recording': isRecording,
        'message-input--disabled': isDisabled,
        'message-input--has-text': text.length,
      },
    ]"
  >
    <div
      v-if="filesList.length"
      class="message-input__files"
    >
      <FilePreview
        v-for="file in filesList"
        :key="file.id"
        :file
        deletable
        @delete="removeFile"
      />
    </div>
    <div class="message-input__field">
      <template v-if="!isRecording">
        <input
          ref="fileInput"
          type="file"
          hidden
          multiple
          @change="onFileChange"
        />
        <button
          class="message-input__upload-file"
          aria-label="Добавить файл"
          @click="openFileDialog"
        >
          <img
            src="./assets/plus.svg"
            alt=""
          />
        </button>
        <textarea
          ref="textarea"
          v-model="text"
          class="message-input__input"
          rows="1"
          :placeholder="$t('chats.enterRequest')"
          @keydown.enter.exact.prevent="sendMessage"
        />
      </template>
      <div class="message-input__voice">
        <div
          v-if="isRecording"
          ref="volumesContainer"
          class="message-input__voice-volumes"
        >
          <span
            v-for="(volume, index) in volumeLevelsHistory"
            :key="index"
            :class="`message-input__voice-volume message-input__voice-volume--${volume}`"
          >
          </span>
        </div>
        <button
          class="message-input__microphone"
          aria-label="Ввести голосовое сообщение"
          @click="toggleRecording"
        >
          <img
            :src="isRecording ? MICROPHONE_ICON_PLAY : MICROPHONE_ICON"
            alt=""
          />
        </button>
      </div>
      <button
        class="message-input__send-message"
        aria-label="Отправить сообщение"
        :disabled="!isExpanded"
        @click="sendMessage"
      >
        <img
          src="./assets/send.svg"
          alt=""
        />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, computed, watch, useTemplateRef } from 'vue';
import { toast } from 'vue3-toastify';

import { MAX_FILE_BYTES } from '@/shared/constants';
import { i18n } from '@/shared/i18n';

import type { MessageFile, MessagePayload } from '../../model/message';
import { useVoiceRecorder } from '../../lib/useVoiceRecorder';

import FilePreview from '../FilePreview/FilePreview.vue';

import MICROPHONE_ICON from './assets/microphone.svg';
import MICROPHONE_ICON_PLAY from './assets/microphone-play.svg';

const { isDisabled } = defineProps<{
  isDisabled?: boolean;
}>();

const emit = defineEmits<{
  send: [payload: MessagePayload];
}>();

const fileInput = useTemplateRef('fileInput');
const textarea = useTemplateRef('textarea');
const volumesContainer = useTemplateRef('volumesContainer');

const text = ref('');
const filesList = ref<(MessageFile & { source: File })[]>([]);

const { isRecording, volumeLevelsHistory, toggleRecording } = useVoiceRecorder(
  volumesContainer,
  addFile,
);

const isExpanded = computed(() => text.value.length || filesList.value.length);

watch(
  [text, isExpanded],
  () => {
    const el = textarea.value;

    if (!el) {
      return;
    }

    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight}px`;
  },
  { flush: 'post' },
);

function openFileDialog() {
  fileInput.value?.click();
}

function onFileChange(event: Event) {
  const files = (event.target as HTMLInputElement).files;

  if (!files) {
    return;
  }

  for (const file of files) {
    addFile(file);
  }
  (event.target as HTMLInputElement).value = '';
}

function addFile(file: File) {
  if (filesList.value.length >= 5) {
    toast.error('Можно прикрепить до 5 файлов');
    return;
  }
  if (file.size > MAX_FILE_BYTES) {
    toast.error(i18n.global.t('fileTooLarge'));
    return;
  }
  filesList.value.push({
    id: crypto.randomUUID(),
    name: file.name,
    source: file,
    url: URL.createObjectURL(file),
  });
}

function sendMessage() {
  if (isDisabled || !isExpanded.value) {
    return;
  }

  emit('send', { text: text.value, files: filesList.value.map((file) => file.source) });
}

function clear() {
  text.value = '';
  filesList.value.forEach((file) => URL.revokeObjectURL(file.url));
  filesList.value = [];
}

function removeFile(id: string) {
  const removed = filesList.value.find((file) => file.id === id);
  if (removed) {
    URL.revokeObjectURL(removed.url);
  }
  filesList.value = filesList.value.filter((file) => file.id !== id);
}

onBeforeUnmount(clear);
defineExpose({ clear });
</script>

<style lang="scss" scoped>
@use '@/styles/breakpoints' as *;

:root[data-theme='dark'] {
  .message-input {
    --message-input-disabled-background: #6a5154;
    --voice-background: #af8181;
    --microphone-background: #9d6f73;
  }
}

.message-input {
  --message-input-disabled-background: #f6e7e8;
  --voice-background: #f4e2e4;
  --microphone-background: #ebcfd2;

  width: 100%;
  padding: 10px 11px 9px 19px;

  flex-direction: column;

  border-radius: 24px;
  background-color: var(--color-pink-100);
  box-shadow: inset 0 1px 4px 0 rgba(0, 0, 0, 0.25);

  &,
  &__files,
  &__field,
  &__voice,
  &__voice-volumes {
    display: flex;
  }

  &,
  &__files {
    gap: 10px;
  }

  &__files,
  &__field {
    flex-wrap: wrap;
  }

  &__field,
  &__voice,
  &__voice-volumes {
    align-items: center;
  }

  &__field {
    row-gap: 3px;
  }

  &__upload-file,
  &__input,
  &__microphone,
  &__send-message {
    background: none;
    border: none;
    outline: none;

    &:focus-visible {
      outline: 2px solid var(--color-pink-600);
      outline-offset: 2px;
    }
  }

  &__upload-file,
  &__microphone,
  &__send-message {
    cursor: pointer;
  }

  &__send-message:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  &__microphone,
  &__send-message {
    width: 31px;
    height: 31px;

    border-radius: 50%;
  }

  &__input,
  &__voice-volumes,
  &--recording .message-input__voice {
    flex: 1;
    min-width: 0;
  }

  &__input {
    --input-line-height: 1.7rem;

    max-height: calc(var(--input-line-height) * 5);
    margin-left: 13px;
    padding: 0;

    font: inherit;
    line-height: var(--input-line-height);

    resize: none;
    scrollbar-width: none;

    &::-webkit-scrollbar {
      width: 0;
    }

    &:focus-visible {
      outline: none;
      border: none;
    }

    &::placeholder {
      color: var(--color-pink-600);
    }
  }

  &__voice {
    margin-left: 12px;

    gap: 5px;
  }

  &__microphone {
    display: flex;
    justify-content: center;
    align-items: center;
    img {
      width: 12px;
      height: 18px;
    }
  }

  &__voice-volumes {
    justify-content: flex-end;
    gap: 2px;

    overflow: hidden;
  }

  &__voice-volume {
    width: 3px;
    flex-shrink: 0;

    border-radius: 25px;
    background-color: var(--color-pink-700);

    &--1 {
      height: 3px;
    }

    &--2 {
      height: 5px;
    }

    &--3 {
      height: 9px;
    }

    &--4 {
      height: 13px;
    }

    &--5 {
      height: 19px;
    }
  }

  &__send-message {
    display: flex;
    justify-content: center;
    align-items: center;

    margin-left: 5px;

    padding: 0;

    background-color: var(--color-pink-300);
  }

  &--recording {
    padding-left: 10px;

    .message-input__voice {
      height: 33px;

      margin-left: 0;
      padding: 6px 1px 6px 13px;

      border-radius: 80px;
      background-color: var(--voice-background);
    }

    .message-input__microphone {
      background-color: var(--microphone-background);

      img {
        width: 13px;
        height: 13px;
      }
    }

    .message-input__send-message {
      margin-left: 10px;
    }
  }

  &--has-text {
    .message-input__field {
      row-gap: 8px;
    }
  }

  &--disabled {
    pointer-events: none;
    background-color: vaf(--message-input-disabled-background);

    .message-input__send-message {
      background-color: var(--microphone-background);
    }

    .message-input__upload-file img,
    .message-input__send-message img,
    .message-input__microphone {
      filter: brightness(0) invert(30%);
    }
  }

  &--expanded {
    padding-top: 20px;

    .message-input__files,
    .message-input__input {
      margin-right: 9px;
    }

    .message-input__field {
      .message-input__input {
        order: -1;
        flex-basis: 100%;
        margin-left: 0;
      }

      .message-input__voice {
        margin-left: auto;
      }
    }
  }

  @include tablet {
    &:not(.message-input--recording) {
      gap: 15px;
      min-height: 110px;
      padding: 15px 10px 10px 15px;

      border-radius: 12px;
      box-shadow: 2px 3px 7px var(--color-shadow);

      &.message-input--disabled {
        background-color: var(--message-input-disabled-background);
      }

      .message-input__field {
        flex: 1;
        align-content: space-between;
        row-gap: 15px;
      }

      .message-input__input {
        order: -1;
        flex-basis: 100%;
        margin: 0;
      }

      .message-input__files {
        margin-right: 0;
      }

      .message-input__voice {
        margin-left: auto;
      }

      .message-input__upload-file img {
        width: 30px;
        height: 30px;
      }

      .message-input__microphone,
      .message-input__send-message {
        width: 40px;
        height: 40px;
      }

      .message-input__microphone {
        img {
          width: 18px;
          height: 27px;
        }
      }

      .message-input__send-message {
        margin-left: 9px;

        img {
          width: 13px;
          height: 21px;
        }
      }
    }
  }

  @include desktop {
    &:not(.message-input--recording) {
      padding-right: 20px;

      .message-input__upload-file img {
        width: 18px;
        height: 18px;
      }

      .message-input__microphone,
      .message-input__send-message {
        width: 31px;
        height: 31px;
      }

      .message-input__microphone {
        img {
          width: 16px;
          height: 23px;
        }
      }

      .message-input__send-message {
        margin-left: 8px;

        img {
          width: 10px;
          height: 17px;
        }
      }
    }

    &--recording {
      padding: 15px 20px 15px 15px;

      border-radius: 12px;
      background-color: var(--color-pink-100);
      box-shadow: 2px 3px 7px var(--color-shadow);

      .message-input__send-message {
        margin-left: 15px;
      }
    }
  }
}
</style>
