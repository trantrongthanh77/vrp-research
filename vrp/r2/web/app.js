import { initMap, renderMap, color, filterMap } from './map.js'
const $ = (s) => document.getElementById(s)
const fmt = (n) => n.toLocaleString('vi-VN')
const money = (n) => fmt(n) + ' ₫'
const km = (n) => fmt(n / 1000) + ' km'
const signed = (x, fn) =>
  x === 0 ? 'Không đổi' : (x < 0 ? '−' : '+') + fn(Math.abs(x))
const time = (s) => new Date(s * 1000).toISOString().slice(11, 16)
const icon = {
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  save: 'M5 3h12l3 3v15H4V3h1m3 0v6h8V3M8 21v-8h8v8',
  reset: 'M3 11a9 9 0 1 1 3 8M3 4v7h7',
  undo: 'M9 5 3 11l6 6M4 11h10q7 0 7 8',
}
document
  .querySelectorAll('[data-icon]')
  .forEach((btn) =>
    btn.insertAdjacentHTML(
      'afterbegin',
      '<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" viewBox="0 0 24 24"><path d="' +
        icon[btn.dataset.icon] +
        '"/></svg>',
    ),
  )
let cases,
  caseId,
  data,
  method,
  initial,
  plan,
  info,
  baseline,
  chosen,
  stack = [],
  tab = 'moves',
  seq = 0,
  timer
const methods = {
  greedy: 'Chèn tham lam',
  routing: 'OR-Tools',
  ward: 'Gom theo phường',
  pyvrp: 'PyVRP',
  alns: 'ALNS · 150 vòng',
  cluster: 'Cụm theo tải',
  detour: 'Ghép thuận đường',
}
const stages = [
  'Giữ ban đầu',
  'Đổi thứ tự',
  'Chuyển đơn',
  'Hoán đổi',
  'Thử mở / gộp xe',
]
function notice(text) {
  $('notice').textContent = text
  $('notice').hidden = false
  clearTimeout(timer)
  timer = setTimeout(() => ($('notice').hidden = true), 3800)
}
async function api(path, body) {
  const r = await fetch(
    '/' + path,
    body
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }
      : {},
  )
  if (!r.ok)
    throw Error('Không xử lý được yêu cầu. Kiểm tra máy chủ và phương án.')
  return r.json()
}
window.addEventListener('unhandledrejection', (e) => notice(e.reason.message))
function setCase(id, origin, record = null) {
  caseId = id
  data = cases[id]
  $('case').value = id
  method = origin || (id === 'city' ? 'greedy' : 'ward')
  $('method').innerHTML = Object.keys(data.plans)
    .map((k) => '<option value="' + k + '">' + methods[k] + '</option>')
    .join('')
  $('method').value = method
  $('desc').textContent =
    id === 'city'
      ? 'Kho Lê Quý Đôn · TP.HCM · 18 đơn · 2.665 kg'
      : id === 'fork'
        ? 'Hai xe 1.000 kg · Bốn đơn 500 kg · Chung 150 km từ kho'
        : 'Xe 1.000 kg · A-L tăng 50 kg, A-R giảm 50 kg · Cùng tổng tải'
  $('source').innerHTML =
    id === 'city'
      ? '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a> · OSRM'
      : 'Mạng đường giả lập · 50 km/h'
  $('step').innerHTML =
    stages
      .map((s, i) => '<option value="' + i + '">' + i + ' · ' + s + '</option>')
      .join('') + '<option value="custom" disabled>Chỉnh thủ công</option>'
  if (id === 'city')
    for (const [m, label] of Object.entries(methods)) {
      if (m !== 'ward' && m !== method)
        $('step').add(new Option('So với ' + label, m))
    }
  initial = data.plans[method][0].plan
  chosen = id === 'city' ? 'D11' : 'AR'
  tab = id === 'city' ? 'moves' : 'swaps'
  $('colors').innerHTML =
    Object.keys(data.vehicles)
      .map(
        (v) =>
          '<button data-truck="' +
          v +
          '"><span class="dot" style="--c:' +
          color(v) +
          '"></span>Xe ' +
          v +
          '</button>',
      )
      .join('') + '<span><i class="dashed"></i> Trục chung</span>'
  $('colors')
    .querySelectorAll('button')
    .forEach(
      (b) =>
        (b.onclick = () => {
          const active = filterMap(b.dataset.truck)
          $('colors')
            .querySelectorAll('button')
            .forEach(
              (c) =>
                (c.style.opacity =
                  active && c.dataset.truck !== active ? 0.45 : 1),
            )
        }),
    )
  $('map0').querySelector('[title="Vừa bản đồ"]').click()
  if (record) {
    initial = record.before
    plan = record.plan
    stack = []
    $('step').value = 'custom'
    refresh()
  } else
    setStep(
      id === 'city' && method !== 'pyvrp' ? 'pyvrp' : id === 'city' ? 4 : 0,
    )
}
function setStep(n) {
  plan = (data.plans[n]?.[0] ?? data.plans[method][n]).plan
  stack = []
  $('step').value = String(n)
  refresh()
}
function metrics(dst, s, delta) {
  const metric = (l, v) =>
    '<div><small>' + l + '</small><strong>' + v + '</strong></div>'
  $(dst).innerHTML =
    metric('Quãng đường', km(s.meters)) +
    metric('Chi phí', money(s.vnd)) +
    metric(
      'Xe chạy',
      Object.keys(s.rows).length + ' / ' + Object.keys(plan).length,
    ) +
    (delta === undefined
      ? ''
      : '<span class="badge ' +
        (delta > 0 ? 'plus' : delta === 0 ? 'neutral' : '') +
        '">' +
        signed(delta, km) +
        '</span>')
}
function note(errors) {
  return errors
    .map(
      (e) =>
        e.vehicle +
        ' ' +
        (e.code === 'over_kg'
          ? 'vượt ' + e.excess + ' kg'
          : e.code === 'over_liters'
            ? 'vượt ' + e.excess + ' l'
            : 'không hợp lệ'),
    )
    .join(', ')
}
function trace() {
  const steps = data.plans[method]
  $('steps').innerHTML =
    '<table><thead><tr><th>Quyền thay đổi</th><th>Đường đi</th><th>Chi phí</th><th>So với bước trước</th><th>Đã thử</th><th>Bị chặn</th></tr></thead><tbody>' +
    steps
      .map((s, i) => {
        const sum = (o) => Object.values(o).reduce((x, y) => x + y, 0)
        return (
          '<tr><td><button data-step="' +
          i +
          '">' +
          stages[i] +
          '</button></td><td>' +
          km(s.meters) +
          '</td><td>' +
          money(s.vnd) +
          '</td><td>' +
          signed(s.meters - steps[Math.max(0, i - 1)].meters, km) +
          '</td><td>' +
          sum(s.tried) +
          '</td><td>' +
          sum(s.blocked) +
          '</td></tr>'
        )
      })
      .join('') +
    '</tbody></table><p>Đếm lượt thử, gồm cả phép trùng. Chặn khi quá tải hoặc không có đường. Mở dần các phép đổi từ ' +
    methods[method] +
    '. ' +
    (steps[4].vnd === steps[0].vnd
      ? 'Chưa tìm thấy cách sửa tốt hơn trong các phép đổi đã thử.'
      : 'Mỗi bước chỉ nhận thay đổi làm giảm chi phí.') +
    '</p>'
  $('steps')
    .querySelectorAll('button')
    .forEach((b) => (b.onclick = () => setStep(+b.dataset.step)))
}
function pick(job) {
  if (!trial) {
    chosen = job
    refresh()
  }
}
function apply(opt, job = chosen) {
  if (!opt) return notice('Đơn đang ở vị trí này.')
  if (opt.errors) return notice(note(opt.errors))
  stack.push({ plan, chosen, step: $('step').value })
  chosen = job
  plan = opt.plan
  $('step').value = 'custom'
  refresh()
}
async function drop(event, vehicle, index, other) {
  event.preventDefault()
  const job = event.dataTransfer.getData('text/plain')
  if (!Object.hasOwn(data.orders, job)) return
  const version = seq
  const opts = await api('inspect', { case: caseId, plan, job })
  if (seq !== version) return
  let opt
  if (other && plan[vehicle].includes(job))
    return notice('Cùng xe, hãy thả vào khoảng giữa hai đơn để đổi thứ tự.')
  if (other) opt = opts.swaps.find((x) => x.other === other)
  else {
    const pos = plan[vehicle].indexOf(job)
    if (pos >= 0 && pos < index) index--
    opt = opts.moves.find((x) => x.vehicle === vehicle && x.index === index)
  }
  apply(opt, job)
}
function lanes() {
  $('lanes').innerHTML = Object.entries(plan)
    .map(([v, ids]) => {
      const r = info.rows[v],
        limit = data.vehicles[v].max_kg
      const gap = (i) =>
        '<button aria-label="Chèn tại ' +
        v +
        ' vị trí ' +
        (i + 1) +
        '" data-index="' +
        i +
        '" class="drop">›</button>'
      return (
        '<div class="route" style="--c:' +
        color(v) +
        '"><div><b><span class="dot"></span> Xe ' +
        v +
        '</b><small>' +
        (r ? fmt(r.kg) + ' / ' + fmt(limit) + ' kg' : 'Dự phòng') +
        '</small></div><div class="chain" data-v="' +
        v +
        '">' +
        (ids.length
          ? ids
              .map(
                (id, i) =>
                  gap(i) +
                  '<button class="chip ' +
                  (id === chosen ? 'active' : '') +
                  '" draggable="true" data-job="' +
                  id +
                  '" title="' +
                  data.names[id] +
                  ' · ' +
                  time(r.arrival[id]) +
                  '">' +
                  id +
                  '</button>',
              )
              .join('') + gap(ids.length)
          : '<div class="empty" data-index="0">Thả đơn để mở chuyến</div>') +
        '</div><small>' +
        (r ? km(r.meters) : '') +
        '</small></div>'
      )
    })
    .join('')
  $('lanes')
    .querySelectorAll('[data-job],[data-index]')
    .forEach((el) => {
      const { job, index } = el.dataset,
        v = el.parentElement.dataset.v
      if (job) el.ondragstart = (e) => e.dataTransfer.setData('text/plain', job)
      el.onclick = () => {
        if (job) pick(job)
        else {
          const pos = plan[v].indexOf(chosen)
          apply(
            info.moves.find(
              (o) =>
                o.vehicle === v &&
                o.index === +index - (pos >= 0 && pos < +index ? 1 : 0),
            ),
          )
        }
      }
      el.ondragover = (e) => {
        e.preventDefault()
        el.classList.add('over')
      }
      el.ondragleave = () => el.classList.remove('over')
      el.ondrop = (e) => {
        el.classList.remove('over')
        drop(e, v, +index, job)
      }
    })
}
function detail() {
  const v = Object.keys(plan).find((k) => plan[k].includes(chosen)),
    r = info.rows[v]
  const options = info[tab],
    valid = options.filter((o) => !o.errors)
  const blocked = [
    ...new Set(
      options
        .filter((o) => o.errors)
        .flatMap((o) => o.errors.map((e) => note([e]))),
    ),
  ]
  const choices = valid.slice(0, 3)
  $('detail').innerHTML =
    '<div class="row"><b>' +
    chosen +
    ' · ' +
    data.names[chosen] +
    '</b><b style="color:' +
    color(v) +
    '">' +
    v +
    '</b></div><div class="sub">' +
    data.orders[chosen].kg +
    ' kg · Đến ' +
    time(r.arrival[chosen]) +
    ' · Xe còn ' +
    (data.vehicles[v].max_kg - r.kg) +
    ' kg</div>' +
    '<div class="tabs"><button id="moves">Chèn đơn</button><button id="swaps">Hoán đổi</button></div>' +
    choices
      .map((o, i) => {
        const tr = o.rows[o.vehicle]
        return (
          '<div class="offer"><div><b>' +
          o.vehicle +
          '</b> · ' +
          (o.other ? 'Đổi với ' + o.other : 'Vị trí ' + (o.index + 1)) +
          '<small>Đến ' +
          time(tr.arrival[chosen]) +
          ' · Còn ' +
          (data.vehicles[o.vehicle].max_kg - tr.kg) +
          ' kg</small></div><div>' +
          signed(o.meters - info.meters, km) +
          '<small>' +
          signed(o.vnd - info.vnd, money) +
          '</small></div><button data-opt="' +
          i +
          '">Áp dụng</button></div>'
        )
      })
      .join('') +
    (choices.length ? '' : '<p>Không có vị trí hợp lệ.</p>') +
    (blocked.length ? '<p>' + blocked.join(' · ') + '</p>' : '')
  $(tab).classList.add('selected')
  for (const name of ['moves', 'swaps'])
    $(name).onclick = () => {
      tab = name
      detail()
    }
  $('detail')
    .querySelectorAll('[data-opt]')
    .forEach((b) => (b.onclick = () => apply(choices[b.dataset.opt])))
}
async function refresh() {
  $('undo').disabled = true
  const version = ++seq
  $('save').disabled = $('export').disabled = true
  const [a, b] = await Promise.all([
    api('evaluate', { case: caseId, plan: initial }),
    api('inspect', { case: caseId, plan, job: chosen }),
  ])
  if (version !== seq) return
  if (b.errors) throw Error(note(b.errors))
  baseline = a
  info = b
  metrics('left', a)
  metrics('right', b, b.meters - a.meters)
  if (caseId === 'city') {
    const gap = b.vnd - data.plans.pyvrp[0].vnd
    $('desc').textContent =
      'Kho Lê Quý Đôn · TP.HCM · 18 đơn · 2.665 kg · ' +
      (gap === 0
        ? 'B đạt chi phí tối ưu của mẫu'
        : 'B cao hơn mức tối ưu ' + money(gap))
  }
  renderMap(caseId, data, [initial, plan], chosen)
  lanes()
  detail()
  trace()
  $('undo').disabled = !stack.length
  $('save').disabled = $('export').disabled = false
}
function dialog(title, html) {
  $('title').textContent = title
  $('content').innerHTML = html
  $('modal').showModal()
}
$('close').onclick = () => $('modal').close()
$('save').onclick = () => {
  dialog(
    'Lưu phương án',
    '<p>Lưu cả hai phương án và chi phí vào thư mục runs/r2/edits trên máy.</p><textarea rows="3" maxlength="300" id="reason" placeholder="Lý do chỉnh sửa (tùy chọn)"></textarea><button class="primary" id="confirm">Lưu lại</button>',
  )
  $('confirm').onclick = async () => {
    await api('save', {
      case: caseId,
      method,
      before: initial,
      plan,
      reason: $('reason').value,
    })
    $('modal').close()
    notice('Đã lưu. Mở mục Đã lưu để xem lại.')
  }
}
$('history').onclick = async () => {
  const records = await api('history')
  dialog(
    'Phương án đã lưu',
    records.length ? '' : 'Bạn chưa lưu phương án nào.',
  )
  records.forEach((rec) => {
    const row = document.createElement('div')
    row.className = 'offer'
    const text = document.createElement('div')
    text.textContent =
      [...$('case').options].find((o) => o.value === rec.case).text +
      ' · ' +
      signed(rec.delta_m, km)
    const small = document.createElement('small')
    small.textContent =
      new Date(rec.date).toLocaleString('vi-VN') + ' ' + rec.reason
    text.append(small)
    const button = document.createElement('button')
    button.textContent = 'Mở'
    button.onclick = () => {
      $('modal').close()
      setCase(rec.case, rec.method, rec)
    }
    row.append(text, button)
    $('content').append(row)
  })
}
$('export').onclick = () => {
  const lines = [
    [
      'Phương án',
      'Xe',
      'Thứ tự giao',
      'Khối lượng kg',
      'Quãng đường m',
      'Chi phí đồng',
    ],
  ]
  for (const [label, manifest, s] of [
    ['A', initial, baseline],
    ['B', plan, info],
  ]) {
    for (const [v, r] of Object.entries(s.rows))
      lines.push([label, v, manifest[v].join(' > '), r.kg, r.meters, r.vnd])
    lines.push([label, 'Tổng', '', '', s.meters, s.vnd])
  }
  lines.push([
    'B trừ A',
    '',
    '',
    '',
    info.meters - baseline.meters,
    info.vnd - baseline.vnd,
  ])
  if (
    info.vnd >= baseline.vnd &&
    data.plans[method][4].vnd >= data.plans[method][0].vnd
  )
    lines.push(['Chưa tìm thấy cách sửa tốt hơn trong các phép đổi đã thử'])
  const url = URL.createObjectURL(
    new Blob(['\ufeff' + lines.map((row) => row.join(',')).join('\r\n')], {
      type: 'text/csv;charset=utf-8',
    }),
  )
  const link = document.createElement('a')
  link.download = 'VRP-' + caseId + '.csv'
  link.href = url
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 3000)
}
$('undo').onclick = () => {
  const prev = stack.pop()
  plan = prev.plan
  chosen = prev.chosen
  $('step').value = prev.step
  refresh()
}
$('work').onclick = () => window.scrollTo({ top: 0, behavior: 'smooth' })
$('case').onchange = () => setCase($('case').value)
$('method').onchange = () => setCase(caseId, $('method').value)
$('step').onchange = () => setStep($('step').value)
$('reset').onclick = () => setCase(caseId, method)
let trial = null
const [db, layers, lines] = await Promise.all(
  ['cases', 'base.json', 'paths.json'].map((path) => api(path)),
)
cases = db
initMap(layers, lines, pick)
setCase('city')

function unblind() {
  trial = null
  document.body.classList.remove('blind')
  $('survey').hidden = true
  $('blind').textContent = 'Đánh giá ẩn'
  setCase('city')
}
$('blind').onclick = async () => {
  if (trial) {
    unblind()
    return
  }
  $('blind').disabled = true
  try {
    setCase('city')
    ++seq
    trial = await api('blind', {})
    const [a, b] = await Promise.all(
      trial.plans.map((plan) => api('evaluate', { case: 'city', plan })),
    )
    document.body.classList.add('blind')
    $('blind').textContent = 'Thoát đánh giá'
    $('survey').hidden = false
    $('why').value = 'unknown'
    metrics('left', a)
    metrics('right', b)
    renderMap('city', data, trial.plans, null)
    $('survey').scrollIntoView({ block: 'nearest' })
  } finally {
    $('blind').disabled = false
  }
}
document.querySelectorAll('[data-vote]').forEach(
  (button) =>
    (button.onclick = async () => {
      if (!trial || trial.pending) return
      trial.pending = true
      try {
        const answer = await api('vote', {
          id: trial.id,
          role: $('role').value,
          reason: $('why').value,
          choice: button.dataset.vote,
        })
        unblind()
        dialog(
          'Đã ghi nhận lựa chọn',
          '<p>A · ' +
            methods[answer.methods[0]] +
            '</p><p>B · ' +
            methods[answer.methods[1]] +
            '</p><br><button class="primary" id="again">Đánh giá tiếp</button>',
        )
        $('again').onclick = () => {
          $('modal').close()
          $('blind').click()
        }
      } finally {
        if (trial) trial.pending = false
      }
    }),
)
$('fleet').onclick = () => {
  const rows = cases.city.frontier
  const y = (r) => 35 + r.splits * 68,
    x = (r) => 70 + (r.price - 558) * 13
  const dots = rows.map((r) => x(r) + ',' + y(r)).join(' ')
  const svg =
    '<svg viewBox="0 0 400 219" role="img" aria-label="Chi phí và số vùng bị chia"><path d="M35 12V190H390" stroke="#879a94" fill="none"/>' +
    rows
      .map(
        (r) =>
          '<path d="M36 ' +
          y(r) +
          'H390" stroke="#d0dfdb" stroke-dasharray="4"/><text x="14" y="' +
          (y(r) + 4) +
          '">' +
          r.splits +
          '</text>',
      )
      .join('') +
    '<polyline points="' +
    dots +
    '" stroke="#087f71" stroke-width="3" fill="none"/>' +
    rows
      .map(
        (r) =>
          '<circle cx="' +
          x(r) +
          '" cy="' +
          y(r) +
          '" r="6" fill="#087f71"/><text text-anchor="middle" x="' +
          x(r) +
          '" y="209">' +
          fmt(r.price * 1000) +
          '</text>',
      )
      .join('') +
    '</svg>'
  dialog(
    'Chi phí và địa bàn · R3',
    '<p class="sub">Bài toán riêng gồm 6 đơn, 2 vùng và 3 cỡ xe. Trục đứng đếm số vùng bị chia. Trục ngang tính bằng đồng.</p>' +
      svg +
      rows
        .map(
          (r) =>
            '<div class="offer"><div><b>' +
            money(r.price * 1000) +
            '</b><small>' +
            Object.entries(r.routes)
              .map(([v, t]) => v + ' · ' + t.stops.join(' → '))
              .join('<br>') +
            '</small></div><div>' +
            r.splits +
            ' vùng bị chia<small>Dài nhất ' +
            r.longest +
            ' phút</small></div></div>',
        )
        .join('') +
      '<p class="sub">Thêm 21.000 ₫ để mỗi vùng chỉ có một xe và giảm 25 phút ở chuyến dài nhất.</p>',
  )
}
