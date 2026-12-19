const palette = ['#087f71', '#d4571c', '#6453c9', '#af387e']
export const color = (v) =>
  palette[{ X: 0, Y: 1, X1: 0, X2: 1, X3: 2, X4: 3 }[v]]
const depotIcon =
  '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 21V8l9-5 9 5v13z M7 21v-9h10v9M7 16h10"/></svg>'
const style = {
  water: ['#aad7ec', 0],
  green: ['#cee2c8', 0],
  canal: ['#aad7ec', 3.5],
  street: ['#ffffff', 1.05],
  local: ['#fff', 2.3],
  major: ['#fff9db', 3.3],
}
const labels = [
  [106.675, 10.783, 'QUẬN 10'],
  [106.685, 10.789, 'QUẬN 3'],
  [106.7, 10.775, 'QUẬN 1'],
  [106.706, 10.759, 'QUẬN 4'],
  [106.685, 10.806, 'PHÚ NHUẬN'],
  [106.713, 10.801, 'BÌNH THẠNH'],
  [106.716, 10.775, 'THỦ THIÊM'],
  [106.67, 10.761, 'QUẬN 5'],
]
let base,
  paths,
  panels = [],
  focus,
  zoom = 1,
  offset = [0, 0],
  activeCase,
  frame
const keyOf = (a, b) => [a.join(','), b.join(',')].sort().join('/')
function schematic(a, b) {
  const pts = panels[0].data.points
  const path = (id) =>
    id === 'K' ? [pts.K] : [pts[id], [pts[id][0], 1], [0, 1], pts.K]
  const pa = path(a),
    pb = path(b)
  if (a !== 'K' && b !== 'K' && pts[a][0] === pts[b][0]) return [pts[a], pts[b]]
  return a === 'K'
    ? pb.reverse()
    : b === 'K'
      ? pa
      : [...pa.slice(0, -1), ...pb.slice(0, -2).reverse()]
}
function draw(panel) {
  if (!panel.data) return
  const { el, ctx, canvas, data, plan, chosen } = panel
  const city = activeCase === 'city',
    W = el.clientWidth,
    H = el.clientHeight
  const ratio = Math.min(2, window.devicePixelRatio || 1)
  canvas.width = Math.round(W * ratio)
  canvas.height = Math.round(H * ratio)
  ctx.scale(ratio, ratio)
  const scale =
    zoom *
    (city
      ? Math.min((W - 54) / 0.05, (H - 49) / 0.052)
      : Math.min((W - 96) / 4, (H - 80) / 3))
  const cx = city ? 106.688 : 0,
    cy = city ? 10.784 : 1.5
  const xy = ([x, y]) => [
    W / 2 + (x - cx) * scale + offset[0],
    H / 2 - (y - cy) * scale + offset[1],
  ]
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  function line(points) {
    points.forEach((p, i) => {
      const [x, y] = xy(p)
      if (i) ctx.lineTo(x, y)
      else ctx.moveTo(x, y)
    })
  }
  function stroke(c, w) {
    ctx.strokeStyle = c
    ctx.lineWidth = w
    ctx.stroke()
  }
  if (city) {
    for (const [layer, [c, w]] of Object.entries(style)) {
      ctx.beginPath()
      for (const points of base[layer]) {
        line(points)
        if (!w) ctx.closePath()
      }
      if (w) {
        if (layer === 'major') stroke('#e8debf', w + 1.2)
        stroke(c, w)
      } else {
        ctx.fillStyle = c
        ctx.fill()
      }
    }
    for (const [x, y, label] of labels) {
      ctx.font = '600 10px Segoe UI, sans-serif'
      ctx.textAlign = 'center'
      ctx.strokeStyle = '#fff'
      ctx.lineWidth = 3
      ctx.strokeText(label, ...xy([x, y]))
      ctx.fillStyle = '#788387'
      ctx.fillText(label, ...xy([x, y]))
    }
  } else {
    ctx.fillStyle = '#eef4ee'
    ctx.fillRect(0, 0, W, H)
    ctx.font = '12px Segoe UI, sans-serif'
    ctx.fillStyle = '#617275'
    ctx.fillText('150 km', ...xy([0.14, 0.47]))
    for (const i of [-1, 1]) {
      ctx.fillText('4 km', ...xy([i, 1.18]))
      ctx.fillText('1 km', ...xy([2 * i + 0.21, 2.5]))
    }
  }
  const edges = [],
    users = new Map()
  for (const [v, ids] of Object.entries(plan)) {
    if (!ids.length) continue
    const route = ['K', ...ids, 'K']
    for (let i = 1; i < route.length; i++) {
      const a = route[i - 1],
        b = route[i]
      const pts = city ? paths[a + '/' + b] : schematic(a, b)
      const trunk = a === 'K' || b === 'K'
      edges.push({ pts, v, trunk })
      if (trunk)
        for (let j = 1; j < pts.length; j++) {
          const key = keyOf(pts[j - 1], pts[j])
          if (!users.has(key)) users.set(key, new Set())
          users.get(key).add(v)
        }
    }
  }
  edges.sort((a, b) => Number(a.v === focus) - Number(b.v === focus))
  for (const { pts, v, trunk } of edges) {
    ctx.globalAlpha = focus && focus !== v ? 0.15 : 1
    ctx.beginPath()
    line(pts)
    stroke('#ffffffeb', 6.3)
    stroke(color(v), trunk ? 3 : 3.6)
  }
  ctx.globalAlpha = 1
  ctx.beginPath()
  for (const { pts, trunk } of edges)
    if (trunk)
      for (let j = 1; j < pts.length; j++)
        if (users.get(keyOf(pts[j - 1], pts[j])).size > 1)
          line([pts[j - 1], pts[j]])
  ctx.setLineDash([5, 4])
  stroke('#243b4c', 3)
  ctx.setLineDash([])
  el.querySelectorAll('.pin').forEach((p) => p.remove())
  const occupied = [xy(data.points.K)]
  function add(id, v) {
    const btn = document.createElement('button'),
      [px, py] = xy(data.points[id])
    let x = px,
      y = py
    if (id !== 'K') {
      const blocked = () =>
        occupied.some(([a, b], i) => Math.hypot(a - x, b - y) < (i ? 24 : 30))
      const angle = Math.atan2(py - occupied[0][1], px - occupied[0][0])
      for (let i = 0; i < 50 && blocked(); i++) {
        const theta = angle + ((i % 8) * Math.PI) / 4
        x = px + (8 + Math.floor(i / 8) * 7) * Math.cos(theta)
        y = py + (8 + Math.floor(i / 8) * 7) * Math.sin(theta)
      }
      occupied.push([x, y])
      if (Math.hypot(x - px, y - py) > 6) {
        ctx.beginPath()
        ctx.moveTo(px, py)
        ctx.lineTo(x, y)
        stroke('#334747', 1.4)
      }
    }
    btn.className =
      'pin' + (chosen === id ? ' selected' : '') + (id === 'K' ? ' depot' : '')
    btn.style.cssText = 'left:' + x + 'px;top:' + y + 'px;--c:' + color(v)
    if (id === 'K') btn.innerHTML = depotIcon
    else {
      btn.textContent = city ? Number(id.slice(1)) : id
      if (focus && focus !== v && id !== chosen) btn.style.opacity = 0.38
      btn.onclick = () => panel.choose(id)
      if (panel.index === 1) {
        btn.draggable = true
        btn.ondragstart = (e) => e.dataTransfer.setData('text/plain', id)
      }
    }
    btn.title = (id === 'K' ? 'Kho' : v + ' · ' + id) + ' · ' + data.names[id]
    btn.setAttribute('aria-label', btn.title)
    el.append(btn)
  }
  for (const id of Object.keys(data.orders))
    add(
      id,
      Object.keys(plan).find((v) => plan[v].includes(id)),
    )
  add('K', 'X')
  el.querySelector('.tip').textContent = city
    ? 'Kho · Lê Quý Đôn'
    : 'Sơ đồ minh họa · Không theo tỉ lệ'
}
function redraw() {
  cancelAnimationFrame(frame)
  frame = requestAnimationFrame(() => panels.forEach(draw))
}
function scaleView(f) {
  const next = Math.min(6, Math.max(0.7, zoom * f))
  offset = offset.map((v) => (v * next) / zoom)
  zoom = next
  redraw()
}
function home() {
  offset = [0, 0]
  zoom = 1
  focus = null
  redraw()
}
export function initMap(layers, lines, choose) {
  base = layers
  paths = lines
  panels = [0, 1].map((index) => {
    const el = document.querySelector('#map' + index)
    el.innerHTML =
      '<canvas></canvas><div class="tip"></div><div class="zoom"><button title="Phóng to">+</button><button title="Thu nhỏ">−</button><button title="Vừa bản đồ">⌖</button></div>'
    const canvas = el.querySelector('canvas'),
      ctx = canvas.getContext('2d')
    el.querySelectorAll('.zoom button').forEach(
      (b, i) =>
        (b.onclick = [() => scaleView(1.35), () => scaleView(1 / 1.35), home][
          i
        ]),
    )
    let start
    canvas.onpointerdown = (e) => {
      canvas.setPointerCapture(e.pointerId)
      start = [e.clientX - offset[0], e.clientY - offset[1]]
    }
    canvas.onpointermove = (e) => {
      if (start) {
        offset = [e.clientX - start[0], e.clientY - start[1]]
        redraw()
      }
    }
    canvas.onpointerup = canvas.onpointercancel = () => (start = null)
    el.onwheel = (e) => {
      if (e.ctrlKey || e.shiftKey) {
        e.preventDefault()
        scaleView(e.deltaY > 0 ? 0.83 : 1.2)
      }
    }
    new ResizeObserver(redraw).observe(el)
    return { el, canvas, ctx, choose, index }
  })
}
export function renderMap(id, data, plans, chosen) {
  if (activeCase !== id) home()
  activeCase = id
  panels.forEach((p, i) => Object.assign(p, { data, plan: plans[i], chosen }))
  redraw()
}
export function filterMap(v) {
  focus = focus === v ? null : v
  redraw()
  return focus
}
