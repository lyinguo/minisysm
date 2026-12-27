<script setup lang="ts">
defineProps<{ steps: string[]; done: number }>()
</script>

<template>
  <ol class="trade-progress" aria-label="业务进度">
    <li v-for="(step,i) in steps" :key="step" :class="{ complete:i < done }"
        :aria-current="i === done ? 'step' : undefined">
      <span aria-hidden="true">{{ i < done ? '✓' : i+1 }}</span>
      <span class="sr-only">{{ i < done ? '已完成' : i === done ? '待处理' : '后续' }}</span>{{ step }}
    </li>
  </ol>
</template>

<style scoped>
.trade-progress { display:flex; align-items:center; flex-wrap:wrap; list-style:none; gap:7px 14px; padding:0; margin:10px 0 12px; color:var(--el-text-color-secondary); }
.trade-progress li { display:flex; align-items:center; gap:6px; font-size:13px; line-height:1.6; }
.trade-progress li + li::before { content:""; width:clamp(10px,2.6vw,40px); height:1px; background:var(--psi-border); margin-right:6px; }
li span:first-child { display:grid; place-items:center; width:21px; height:21px; border-radius:50%; background:var(--el-fill-color); }
.complete { color:#117765; }
.complete span:first-child { background:#e2f5ef; }
[aria-current] { color:var(--el-color-primary); font-weight:650; }
[aria-current] span:first-child { background:var(--el-color-primary); color:white; }
.sr-only { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
@media(max-width:560px){.trade-progress { gap:7px; } .trade-progress li + li::before { display:none; }}
</style>
