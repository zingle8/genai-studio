<template>
  <div class="subapp-root content">
    <router-view />
  </div>
</template>
<script setup></script>
<style>
/* 体验中心：撑满基座 main 的可用高度，避免用 100vh 计算导致外层滚动。
   .content 的上下 padding 收敛为 16px，页面内部自行分配剩余高度。 */
.subapp-root.content {
  height: 100%;
  min-height: 0;
  padding: 16px 20px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
}
.subapp-root.content > * {
  flex: 1;
  min-height: 0;
}
</style>
