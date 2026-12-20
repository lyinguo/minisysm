<template>
  <!-- 仓库、装货口与配送车。仅用于品牌展示，所有几何图形随容器等比缩放。 -->
  <svg viewBox="0 0 650 330" fill="none" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="depot-shade" x1="0" y1="0" x2=".85" y2="1">
        <stop stop-color="#7cbcb4" /><stop offset="1" stop-color="#d9f3ec" />
      </linearGradient>
      <linearGradient id="depot-metal">
        <stop stop-color="#087874"/><stop offset="1" stop-color="#3ebfa9"/>
      </linearGradient>
      <g id="depot-crate">
        <path d="m0 0 24 -12 24 12-24 12Z" fill="#ffdf9d"/>
        <path d="m0 0 24 12v23L0 23Z" fill="#efaa56"/>
        <path d="m24 12 24-12v23L24 35Z" fill="#d58541"/>
        <path d="m9-4.5 6-3 24 12-6 3Z" fill="#fff3cb"/>
        <path d="m33 7.5 6-3v8l-6 3Z" fill="#f7ce89"/>
        <path d="m4 13 7 3.5v5L4 18Z" fill="#fff5da"/>
      </g>
      <g id="depot-door" transform="skewY(26.565)">
        <path d="M0 0h32v46H0z" fill="#a4c6c9"/>
        <path d="M3 3h26v43H3z" fill="#1c4852"/>
        <path d="M4 4h24v25H4z" fill="#77969a"/>
        <path v-for="i in 5" :key="i" :d="'M4 '+(i*5)+'h24'" stroke="#c1d7d7" stroke-width="2"/>
        <path d="M-1 39v7m34-7v7" stroke="#efaa56" stroke-width="3"/>
      </g>
      <g id="depot-tree">
        <ellipse cx="2" cy="2" rx="18" ry="7" fill="#32897c" opacity=".14"/>
        <path d="M0 0v-32" stroke="#477e74" stroke-width="4"/>
        <path d="M0-69Q-7-69-14-35Q-18-13 0-12Q18-13 14-35Q7-69 0-69" fill="#33ad87"/>
        <path d="M0-69Q7-69 14-35Q18-13 0-12Z" fill="#158773"/>
      </g>
      <g id="depot-wheel">
        <ellipse cy="1" rx="8" ry="11" fill="#132e3a"/>
        <ellipse cx="-2" rx="7" ry="10" fill="#294655"/>
        <ellipse cx="-2" rx="3.5" ry="5" fill="#c8dadd"/>
      </g>
    </defs>
    <g stroke="#87c9bb" stroke-width="1" opacity=".44">
      <path v-for="i in 14" :key="i" :d="'M'+(i*49-310)+' 104l505 252m-493 0 505-252'"/>
    </g>
    <path d="m32 149 246 123 75-38 97 49 159-80M111 87l47 23 96-48" stroke="#42b6a1" stroke-dasharray="6 6" stroke-width="2"/>
    <g fill="#fff" stroke="#28ac94" stroke-width="3"><circle cx="32" cy="149" r="5"/><circle cx="609" cy="203" r="5"/></g>
    <path d="m86 170 258-129 219 110-258 129Z" fill="#3a907e" opacity=".13"/>
    <path d="m110 164 231-116 212 106v8L322 278 110 172Z" fill="#9acac3"/>
    <path d="m110 164 231-116 212 106-231 116Z" fill="#effbf8"/>
    <path d="m118 164 224-112 201 102-222 111Z" fill="#d5eee9"/>
    <path d="m150 179 163 81 219-110" stroke="white" stroke-dasharray="12 6" stroke-width="3"/>
    <use href="#depot-tree" x="170" y="136"/>
    <use href="#depot-tree" transform="translate(152 152) scale(.68)"/>
    <path d="m152 154 142-71 186 62-161 81Z" fill="url(#depot-shade)"/>
    <!-- 建筑外墙和屋顶 -->
    <path d="m212 78 153 77v73l-153-77Z" fill="#fafefd"/>
    <path d="m365 155 125-63v73l-125 63Z" fill="#9fc9ca"/>
    <path d="m212 78 153 77v21L212 99Z" fill="url(#depot-metal)"/>
    <path d="m365 155 125-63v21l-125 63Z" fill="#096664"/>
    <path d="m207 73 130-65 159 79-131 66Z" fill="#fff"/>
    <path d="m207 73 158 80v6L207 80Z" fill="#b9deda"/>
    <path d="m365 153 131-66v6l-131 66Z" fill="#7dbcb6"/>
    <path d="m220 73 117-58 145 72-117 59Z" fill="#dcf1ef"/>
    <g v-for="i in 3" :key="i" :transform="'translate('+(207+i*43)+' '+(70+i*21.5)+')'">
      <path d="m0 0 88-44 23 11-89 45Z" fill="#a3d1d3"/>
      <path d="m0-4 88-44 23 11-89 45Z" fill="#faffff"/>
      <path d="m5-4 83-41 16 8L21 4Z" fill="#619eaa"/>
      <path v-for="j in 6" :key="j" :d="'M'+(5+12*j)+' '+(-4-6*j)+'l16 8'" stroke="#b0dcd9" stroke-width="1.5"/>
    </g>
    <use v-for="i in 3" :key="i" href="#depot-door" :x="191+42*i" :y="94+21*i"/>
    <path d="m213 100 152 76-10 6-153-77Z" fill="#79cabc"/>
    <path d="m202 105 153 77v5l-153-77Z" fill="#207c78"/>
    <g transform="translate(376 182) skewY(-26.565)">
      <path d="M0 0h103v13H0Z" fill="#387282"/>
      <path v-for="i in 8" :key="i" :d="'M'+(i*12)+' 0v13'" stroke="#bedfdf" stroke-width="2"/>
      <path d="M0 19h26v26H0Z" fill="#658f97"/>
    </g>
    <path d="m224 90 12 6v9l-12-6Z" fill="#96f3ce"/>
    <path d="m241 101 31 15" stroke="white" stroke-width="4"/>
    <use href="#depot-tree" x="518" y="152"/>
    <use href="#depot-tree" transform="translate(541 164) scale(.68)"/>
    <g transform="translate(137 186) scale(.92)">
      <use href="#depot-crate" x="26" y="-13"/><use href="#depot-crate"/><use href="#depot-crate" x="26" y="13"/>
      <use href="#depot-crate" x="26" y="-12"/>
    </g>
    <use href="#depot-crate" transform="translate(269 205) scale(.65)"/>
    <use href="#depot-crate" transform="translate(287 214) scale(.65)"/>
    <!-- 配送车 -->
    <g transform="translate(389 209)">
      <path d="m-23 13 64-32 104 52-64 32Z" fill="#317267" opacity=".18"/>
      <path d="m0-5 44-22 99 50-44 22Z" fill="#203a43"/>
      <path d="m0-46 44-22 68 34-44 22Z" fill="#fff"/>
      <path d="m0-46 68 34v49L0 3Z" fill="#f8fdfd"/>
      <path d="m68-12 44-22v49L68 37Z" fill="#9abfc4"/>
      <path d="m0-3 68 34v5L0 2Z" fill="#22b69e"/>
      <path d="m20-23 27 13-14 3-13-7Zm0 13 13 6 14-3v9L33 5 20-1Z" fill="#129786"/>
      <path d="m71-3 43-22 20 10 12 26v21l-44 23-31-16Z" fill="#11847a"/>
      <path d="m71-3 43-22 20 10L91 7Z" fill="#68d7ba"/>
      <path d="m91 7 43-22 10 23-42 22Z" fill="#255060"/>
      <path d="m75 4 12 6 9 17-21-10Z" fill="#325b68"/>
      <path d="m102 30 44-22v24l-44 23Z" fill="#35bca5"/>
      <path d="m103 49 42-22" stroke="#24606a" stroke-width="5"/>
      <path d="m105 40 8-4m22-11 8-4" stroke="#ffedaf" stroke-width="4"/>
      <use href="#depot-wheel" x="15" y="10"/><use href="#depot-wheel" x="54" y="30"/><use href="#depot-wheel" x="87" y="46"/>
    </g>
    <use href="#depot-tree" transform="translate(91 186) scale(.82)"/>
    <use href="#depot-tree" transform="translate(67 192) scale(.54)"/>
  </svg>
</template>
