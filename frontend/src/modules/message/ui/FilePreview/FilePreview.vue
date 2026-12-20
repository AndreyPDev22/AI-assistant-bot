<template>
  <div class="file">
    <a
      :href="url"
      class="file__link"
      :download="file.name"
    >
      <div class="file__info">
        <img
          :src="previewSrc"
          :class="[
            'file__preview',
            { 'file__preview--placeholder': previewSrc === BASE_FILE_IMAGE },
          ]"
          alt=""
        />
        <p class="file__name">
          <img
            :src="BASE_FILE_IMAGE"
            alt=""
          />
          <span>
            {{ file.name }}
          </span>
        </p>
      </div>
    </a>
    <button
      v-if="deletable"
      type="button"
      class="file__delete"
      aria-label="Удалить файл"
      @click="$emit('delete', file.id)"
    >
      <img
        src="./assets/close.svg"
        alt=""
      />
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount } from 'vue';

import type { MessageFile } from '../../model/message';
import { getPdfPreview } from '../../lib/pdfPreview';

import BASE_FILE_IMAGE from './assets/file.svg';

const PDF_EXTENSION = 'pdf';
const IMAGE_EXTENSIONS = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp', 'avif'];

const { file, deletable = false } = defineProps<{
  file: MessageFile;
  deletable?: boolean;
}>();

defineEmits<{
  delete: [id: string];
}>();

const pdfPreview = ref<string>();

const extension = computed(() => {
  const dotIndex = file.name.lastIndexOf('.');
  return dotIndex === -1 ? '' : file.name.slice(dotIndex + 1).toLowerCase();
});
const isPdf = computed(() => extension.value === PDF_EXTENSION);
const isImage = computed(() => IMAGE_EXTENSIONS.includes(extension.value));
const localUrl = computed(() => file.localFile && URL.createObjectURL(file.localFile));
const url = computed(() => localUrl.value || file.url);
const previewSrc = computed(
  () => (isImage.value ? url.value : pdfPreview.value) || BASE_FILE_IMAGE,
);

onMounted(async () => {
  if (!isPdf.value) {
    return;
  }

  try {
    pdfPreview.value = await getPdfPreview(url.value);
  } catch {
    // Превью недоступно — остаётся иконка по умолчанию
  }
});

onBeforeUnmount(() => {
  if (localUrl.value) {
    URL.revokeObjectURL(localUrl.value);
  }
});
</script>

<style lang="scss" scoped>
:root[data-theme='dark'] {
  .file {
    --file-background: #543437;
  }
}

.file {
  --file-background: #d3a0a5;
  position: relative;

  place-self: center;

  width: 100px;
  height: 75px;

  &__link {
    display: flex;

    width: 100%;
    height: 100%;

    text-decoration: none;

    border: 1px solid var(--file-background);
    border-radius: 6px;

    overflow: hidden;
  }

  &__delete {
    position: absolute;
    top: 6px;
    right: 6px;

    display: flex;
    padding: 0;

    border: none;
    background: none;

    cursor: pointer;

    img {
      filter: none;
    }
  }

  &__info {
    width: 100%;
    min-width: 0;

    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;

    background-color: white;
  }

  &__name {
    width: 100%;
    height: 20px;
    padding: 4px 6px;

    display: flex;
    align-items: center;
    gap: 10px;

    font-size: 1rem;
    background-color: var(--file-background);

    img {
      width: 7px;
      height: 9px;

      flex-shrink: 0;
    }

    span {
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;

      line-height: 1.3;
    }
  }

  &__preview {
    width: 100%;
    height: 55px;
    object-fit: contain;

    &--placeholder {
      object-fit: none;
    }
  }

  img.file__preview {
    filter: none;
  }
}
</style>
