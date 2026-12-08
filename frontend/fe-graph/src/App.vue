<template>
  <div class="subapp-root content" :class="{ 'content-fill': isFillPage }">
    <router-view />
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
// 本体图谱工作台：去掉外层大留白，撑满内容区，由页面内部自行滚动
const isFillPage = computed(() => route.path.replace(/^\/fe-graph/, '') === '/onto-next')
</script>
