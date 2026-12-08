<template>
  <svg class="onx-ico" :width="size" :height="size" viewBox="0 0 24 24" fill="none"
       stroke="currentColor" :stroke-width="stroke" stroke-linecap="round" stroke-linejoin="round"
       aria-hidden="true">
    <template v-for="(s, i) in shape" :key="i">
      <circle v-if="s.c" :cx="s.c[0]" :cy="s.c[1]" :r="s.c[2]" />
      <rect v-else-if="s.r" :x="s.r[0]" :y="s.r[1]" :width="s.r[2]" :height="s.r[3]" :rx="s.r[4] || 0" />
      <ellipse v-else-if="s.e" :cx="s.e[0]" :cy="s.e[1]" :rx="s.e[2]" :ry="s.e[3]" />
      <path v-else :d="s.d" />
    </template>
  </svg>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, default: 'dot' },
  size: { type: [Number, String], default: 14 },
  stroke: { type: Number, default: 1.6 }
})

const ICONS = {
  search: [{ c: [11, 11, 7] }, { d: 'M16.5 16.5L21 21' }],
  graph: [
    { c: [6, 6, 2.4] }, { c: [18, 7, 2.4] }, { c: [12, 18, 2.4] },
    { d: 'M8.3 6.6l7.3.3M7.2 8.2l3.6 7.4M16.8 9.2l-3.4 6.5' }
  ],
  flask: [
    { d: 'M9 3h6M10 3v6.2L5.6 17.3A1.8 1.8 0 0 0 7.2 20h9.6a1.8 1.8 0 0 0 1.6-2.7L14 9.2V3' },
    { d: 'M7.7 14h8.6' }
  ],
  gear: [
    { c: [12, 12, 3.2] },
    { d: 'M12 3.4v2.2M12 18.4v2.2M3.4 12h2.2M18.4 12h2.2M6 6l1.6 1.6M16.4 16.4L18 18M18 6l-1.6 1.6M7.6 16.4L6 18' }
  ],
  lock: [
    { r: [5, 10.5, 14, 9.5, 2] },
    { d: 'M8.5 10.5V7.8a3.5 3.5 0 0 1 7 0v2.7' }
  ],
  box: [
    { d: 'M3.5 7.8L12 3.6l8.5 4.2v8.4L12 20.4 3.5 16.2z' },
    { d: 'M3.5 7.8L12 12l8.5-4.2M12 12v8.4' }
  ],
  refresh: [
    { d: 'M20 12a8 8 0 1 1-2.6-5.9' },
    { d: 'M20 4.6V9h-4.4' }
  ],
  plus: [{ d: 'M12 5v14M5 12h14' }],
  spark: [{ d: 'M12 3.4l1.9 5.2 5.2 1.9-5.2 1.9L12 17.6l-1.9-5.2L4.9 10.5l5.2-1.9z' }],
  back: [{ d: 'M15 5l-7 7 7 7' }],
  key: [{ c: [8, 12, 3.4] }, { d: 'M11.4 12H21M18 12v3M15 12v2.4' }],
  database: [
    { e: [12, 6, 7, 3] },
    { d: 'M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6' },
    { d: 'M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3' }
  ],
  layers: [{ d: 'M12 3.5 3.8 8 12 12.5 20.2 8z' }, { d: 'M3.8 12.4 12 16.9l8.2-4.5M3.8 16.6 12 21l8.2-4.4' }],
  book: [
    { d: 'M4.5 5.2A2.2 2.2 0 0 1 6.7 3H20v15.4H6.7a2.2 2.2 0 0 0-2.2 2.2z' },
    { d: 'M4.5 5.2V20.6' },
    { d: 'M8.6 7.5h7.6M8.6 10.6h5.4' }
  ],
  compass: [{ c: [12, 12, 8.4] }, { d: 'M14.9 9.1l-1.9 4.3-4.3 1.9 1.9-4.3z' }],
  shield: [{ d: 'M12 3.2 19 6v5.4c0 4.2-2.9 7.6-7 9.4-4.1-1.8-7-5.2-7-9.4V6z' }],
  link: [
    { d: 'M10.2 13.8a3.6 3.6 0 0 0 5.1 0l2.6-2.6a3.6 3.6 0 0 0-5.1-5.1l-1.4 1.4' },
    { d: 'M13.8 10.2a3.6 3.6 0 0 0-5.1 0l-2.6 2.6a3.6 3.6 0 0 0 5.1 5.1l1.4-1.4' }
  ],
  activity: [{ d: 'M3.5 12.5h4l2.1-4.3 3.1 8 2-3.7h5.8' }],
  file: [{ d: 'M6 3.4h7.2L18 8.2v12.4H6z' }, { d: 'M13.2 3.4v4.8H18' }],
  dot: [{ c: [12, 12, 4] }]
}

const shape = computed(() => ICONS[props.name] || ICONS.dot)
</script>

<style scoped>
.onx-ico { display: inline-block; vertical-align: -2px; margin-right: 5px; flex: none; }
</style>
