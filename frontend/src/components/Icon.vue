<script setup>
defineProps({ name: String, size: { type: Number, default: 18 } })
const shapes = {
  arrow: 'M5 12h14m-6-6 6 6-6 6', plus: 'M12 5v14M5 12h14', close: 'm6 6 12 12M18 6 6 18',
  image: 'M4 4h16v16H4zM4 16l5-5 4 4 3-3 4 4M8 8h.01', video: 'M4 5h16v14H4zM10 9l5 3-5 3z',
  copy: 'M8 7h12v14H8zM4 17V3h12', layers: 'm12 3 10 5-10 5L2 8zm-10 9 10 5 10-5M2 16l10 5 10-5',
  audio: 'M12 3v18M7 7v10M17 7v10M3 10v4M21 10v4', grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  folder: 'M3 6h6l2 2h10v12H3z', settings: 'M4 7h16M4 17h16M8 4v6M16 14v6', upload: 'M12 16V3m-5 5 5-5 5 5M4 16v5h16v-5',
  download: 'M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4', search: 'M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14zm5-2 6 6',
  check: 'm5 12 4 4L19 6', chevron: 'm9 5 7 7-7 7', play: 'm8 4 12 8-12 8z', history: 'M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v6l4 2',
  spark: 'm12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z', menu: 'M4 6h16M4 12h16M4 18h16',
}
</script>
<template><svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="shapes[name] || shapes.grid"/></svg></template>
