<template>
  <div class="subapp-root content" :class="{ 'content-fill': isFillPage }">
    <router-view />
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
// 知识库新版工作台：去掉外层内边距并铺满内容区（内部自行滚动）
const isFillPage = computed(() => route.path === '/kb-next')
</script>
