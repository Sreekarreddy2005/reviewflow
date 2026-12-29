const $ = s => document.getElementById(s), esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';')
const paths = {
  logo: 'M3 6l9-4 9 4-9 4z M3 11l9 4 9-4 M3 16l9 4 9-4',
  inbox: 'M3 13l3-9h12l3 9v7H3z M3 13h5l2 3h4l2-3h5',
  clock: 'M21 12a9 9 0 1 1-9-9q5 0 8 4 M20 3v5h-5 M12 7v5l3 2',
  help: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M9 9a3 3 0 1 1 5 2.3Q12 12 12 14 M12 17h.01',
  plus: 'M12 5v14M5 12h14', up: 'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5', search: 'M17 10A7 7 0 1 1 3 10a7 7 0 1 1 14 0M15 15l6 6',
  receipt: 'M5 3l2 1 3-1 2 1 3-1 2 1 2-1v18l-3-1-2 1-2-1-3 1-2-1-2 1zM9 8h6M9 12h6M9 16h3',
  bot: 'M5 8h14q2 0 2 2v7q0 2-2 2H5q-2 0-2-2v-7q0-2 2-2M12 8V4H9M8 12v3m8-3v3M1 12v3m22-3v3',
  cube: 'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10M8 5l9 5',
  bars: 'M4 20V10h3v10zM11 20V4h3v16zM18 20v-7h3v7z',
  shield: 'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 11l3 3 5-5',
  layers: 'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  star: 'M10 3Q11 12 19 12 11 13 10 21 9 13 1 12 9 11 10 3zM19 2v6M16 5h6M20 17v4M18 19h4',
  arrow: 'M5 12h14m-6-6 6 6-6 6', check: 'M4 12l5 5L20 6', close: 'M6 6l12 12M6 18L18 6', mail: 'M3 5h18v14H3zM3 6l9 7 9-7',
  meet: 'M3 6h12v12H3zM15 10l6-3v10l-6-3z', out: 'M7 17L19 5M8 5h11v11',
  git: 'M9 21v-4c-4 .8-4-2-6-2m12 6v-4q0-1-1-2c4-.4 7-2 7-6q0-2-2-4l-.3-3-4 1.5q-3-1-6 0L5 2v3Q3 7 3 9c0 4 3 5.6 7 6q-1 1-1 2'
}
const icon = k => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + paths[k] + '"/></svg>'
function tile(p, b = false) { let [k, a, c] = [['receipt', '#2565ce', '#e5efff'], ['bot', '#8d48ce', '#f1e7ff'], ['cube', '#d87522', '#fff0dc'], ['bars', '#138578', '#dcf6f0'], ['shield', '#4960d1', '#e9ecff'], ['layers', '#c94680', '#ffe7f2']][p.icon]; return `<span class="tile ${b ? 'large' : ''}" style="background:${c};color:${a}">${icon(k)}</span>` }
const art = '<svg class="art" viewBox="0 0 300 150" preserveAspectRatio="none"><defs><linearGradient id="wave"><stop stop-color="#9871ff" stop-opacity="0"/><stop offset=".65" stop-color="#9868ff"/><stop offset="1" stop-color="#6e6af7"/></linearGradient></defs>' + Array.from({ length: 34 }, (_, i) => `<path d="M0 ${98 + i} C110 ${-20 + i * 3} 146 ${219 - i * 3.8} 310 ${16 + i * 2.9}" stroke="url(#wave)" stroke-width=".85" fill="none" opacity=".55"/>`).join('') + '</svg>'

const states = ['Awaiting submission', 'Queued', 'Reviewing', 'Manual review', 'Revision required', 'Discussion requested', 'Approved', 'Rejected']
const colors = [['#666f82', '#99a2b6', '#f1f3f6'], ['#785bb9', '#9878ed', '#ede7ff'], ['#785bb9', '#9878ed', '#ede7ff'], ['#986115', '#eca51e', '#fff5df'], ['#b34f2c', '#f17a51', '#fff0ea'], ['#3265bd', '#5896e7', '#ebf3ff'], ['#147855', '#20aa79', '#e4f8ef'], ['#b33548', '#db4c60', '#ffedf1']]
const date = t => new Date(t * 1000).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
const btn = (label, act, cls = '', i = '') => `<button type="button" data-act="${esc(act)}" class="${cls}">${i ? icon(i) : ''}${label}</button>`
const badge = s => { let [a, d, c] = colors[states.indexOf(s)] || colors[0]; return `<span class="status pill" style="--ink:${a};--dot:${d};--bg:${c}">${esc(s)}</span>` }
const section = (title, text) => `<div class="section"><h3>${esc(title)}</h3><p class="break">${esc(text)}</p></div>`
const brand = `<div class="brand row"><span class="logo" style="color:white">${icon('logo')}</span><span>Reviewflow</span></div>`
const field = (k, title, value = '', rows = 0, type = 'text', optional = false) => {
  const attrs = ` name="${k}" ${optional ? '' : 'required'} maxlength="${rows ? 4000 : type === 'password' ? 200 : 160}"`
  return `<label>${title}${rows ? `<textarea ${attrs} rows="${rows}">${esc(value)}</textarea>` : `<input ${attrs} type="${type}" value="${esc(value)}">`}</label>`
}
const select = (k, label, values, v) => `<label>${label}<select required name="${k}">${values.map(x => `<option ${x === v ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label>`
const checkbox = (name, label) => `<label class="check"><input type="checkbox" name="${name}">${label}</label>`
const footer = label => `<p id="error" class="bad" role="alert"></p><footer>${btn('Cancel', 'close')}<button class="purple">${label}</button></footer>`
let ws = null, p = null, d = null, version = 0, tab = 0, mode = 'reviews', search = '', status = '', opened = false, seq = 0, timer
const admin = () => ws?.user.role === 'reviewer'
const busy = s => ['Queued', 'Reviewing'].includes(s)
function toast(s) {
  $('toast').textContent = s
  $('toast').hidden = false
  clearTimeout(timer)
  timer = setTimeout(() => $('toast').hidden = true, 4500)
}
function modal(title, body) {
  $('pop').innerHTML = `<div class="modal"><div class="row spread"><h2>${esc(title)}</h2>${btn(icon('close'), 'close', 'bare')}</div>${body}</div>`
  if (!$('pop').open) $('pop').showModal()
  $('pop').scrollTop = 0
}
async function api(url, body) {
  const res = await fetch('/api/' + url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Reviewflow': '1' }, body: JSON.stringify(body) } : {})
  let obj = await res.json().catch(() => ({ detail: 'Server unavailable.' }))
  if (res.status === 401 && url !== 'login') loginScreen()
  if (!res.ok) throw Error(obj.detail || 'Request failed.')
  return obj
}
function form(handler) {
  $('entry').onsubmit = async e => {
    e.preventDefault()
    const el = e.currentTarget, b = e.submitter
    if (b) b.disabled = true
    try {
      const vals = Object.fromEntries(new FormData(el))
      await handler(vals, el)
    } catch (err) {
      if ($('error')) $('error').textContent = err.message
      else toast(err.message)
    } finally { if (b) b.disabled = false }
  }
}
function loginScreen() {
  seq++; ws = p = d = null; tab = version = 0; search = status = ''; mode = 'reviews'; opened = false
  $('pop').close(); $('pop').innerHTML = ''
  $('top').innerHTML = brand
  $('main').innerHTML = `<form id="entry" class="card modal signin"><div class="meta">TEAM WORKSPACE</div><h1>Sign in to Reviewflow</h1><p>Submit projects, inspect evidence and track decisions.</p>${field('email', 'Email address', '', 0, 'email')}${field('password', 'Password', '', 0, 'password')}<p id="error" class="bad"></p><button class="dark">Sign in ${icon('arrow')}</button><div class="note">First setup? Create your reviewer account using the setup instructions. Team accounts are assigned by the reviewer.</div></form>`
  form(async vals => { await api('login', vals); await load() })
}
function matches() {
  return ws.projects.filter(x => (!status || x.status === status) && (x.name + ' ' + x.ownerName).toLowerCase().includes(search.trim().toLowerCase()))
}
async function load(id = p?.id) {
  const token = ++seq
  const result = await api('workspace')
  if (token !== seq) return
  ws = result
  const arr = matches()
  p = arr.find(x => x.id === id) || arr[0]
  if (p?.id !== id) { version = 0; tab = 0 }
  const selected = p
  const detail = selected ? await api('projects/' + selected.id + '?version=' + version) : null
  if (token !== seq) return
  if (selected && detail?.versions?.length && detail.versions[0].version !== selected.version) { version = 0; return load(selected.id) }
  d = detail
  render()
}
function render() {
  const user = ws.user
  $('top').innerHTML = brand + `<nav>${btn('Reviews', 'reviews', mode === 'reviews' ? 'on' : '', 'inbox')}${btn('Insights', 'insights', mode === 'insights' ? 'on' : '', 'bars')}</nav><div class="grow"></div>${btn('Refresh', 'refresh', 'bare', 'clock')}${btn(esc(user.name.split(' ').map(x => x[0]).join('').slice(0, 2).toUpperCase()), 'account', 'avatar')}<div class="name hide"><b>${esc(user.name)}</b><div class="meta">${admin() ? 'Reviewer' : 'Submitter'}</div></div>`
  const projects = ws.projects
  const actions = admin() ? btn('Team', 'team') + btn('New project', 'create', 'dark', 'plus') : btn('New project', 'create', 'dark', 'plus') + btn('My account', 'account')
  $('main').innerHTML = `<div class="title row spread"><div><h1>${mode === 'reviews' ? 'Project reviews' : 'Review insights'}</h1><p class="muted">${projects.length} projects · ${projects.filter(x => x.status === 'Manual review').length} awaiting manual review</p></div><div class="row">${actions}</div></div>`
  if (ws.demo) $('main').innerHTML += '<div class="note">Temporary demo · External services disabled. Attach example.zip when submitting a revision.</div>'
  if (mode === 'insights') {
    const complete = projects.filter(x => x.score != null)
    $('main').innerHTML += `<div class="metricGrid">${[['Projects', projects.length], ['Approved', projects.filter(x => x.status === 'Approved').length], ['Revisions', projects.filter(x => x.status === 'Revision required').length], ['Mean complete score', complete.length ? Math.round(complete.reduce((a, x) => a + x.score, 0) / complete.length) + '/100' : '—']].map(([label, v]) => `<div class="card metric"><p>${label}</p><strong>${v}</strong></div>`).join('')}</div><div class="card body"><h2>Current status</h2>${states.map(s => { let n = projects.filter(x => x.status === s).length; return `<div class="line"><div class="row spread">${badge(s)} ${btn(n + ' projects →', 'filter:' + states.indexOf(s), 'link')}</div><div class="progress"><div style="width:${100 * n / (projects.length || 1)}%"></div></div></div>` }).join('')}</div>`
    return
  }
  if (!projects.length) {
    $('main').innerHTML += `<div class="card empty"><h2>${admin() ? 'Set up your first review' : 'Create your first project'}</h2><p style="margin:12px 0 20px">${admin() ? 'Add a team member, or wait for submitters to create and submit their projects.' : 'Create a project with your GitHub repository and acceptance criteria, then submit it for review.'}</p>${admin() ? btn(ws.members.length ? 'Create project' : 'Add team member', ws.members.length ? 'create' : 'team', 'purple', 'plus') : btn('Create project', 'create', 'purple', 'plus')}</div>`
    return
  }
  $('main').innerHTML += `<div class="grid ${opened ? 'opened' : ''}"><aside class="card"><div class="queue"><div class="row spread"><h3>Review queue <span class="count" id="count"></span></h3><select id="filter" class="filter" aria-label="Status"><option value="">All statuses</option>${states.map(s => `<option ${s === status ? 'selected' : ''}>${s}</option>`).join('')}</select></div><div class="row search"><label class="row grow">${icon('search')}<input id="search" type="search" value="${esc(search)}" placeholder="Search projects or people"></label></div></div><div id="items"></div></aside><article class="project"><div class="back">${btn('← Review queue', 'back', 'bare')}</div><div class="card" id="detail"></div></article></div>`
  $('search').oninput = e => {
    search = e.target.value; list()
    if (!matches().some(x => x.id === p?.id)) $('detail').innerHTML = '<div class="empty">Select a matching project to review.</div>'
    else detail()
  }
  $('filter').onchange = e => { status = e.target.value; opened = false; load().catch(fail) }
  list(); detail()
}
function list() {
  const arr = matches()
  $('count').textContent = arr.length
  $('items').innerHTML = arr.map(x => `<button class="item ${x.id === p?.id ? 'active' : ''}" data-act="open:${x.id}">${tile({ icon: (x.id - 1) % 6 })}<div class="grow"><div class="row spread"><b class="truncate">${esc(x.name)}</b><small class="score">${x.score == null ? '' : x.score + '/100'}</small></div><small class="truncate">${esc(x.ownerName)} · ${x.version ? 'v' + x.version : 'New'}</small>${badge(x.status)}</div></button>`).join('') || '<div class="empty">No matching projects</div>'
}
function detail() {
  if (!$('detail')) return
  if (!p || !d) { $('detail').innerHTML = '<div class="empty">Select a project.</div>'; return }
  const sub = d.submission, r = d.report, s = d.status || p.status, latest = !sub || d.version === p.version
  const url = p.repo + (r?.revision && /^[a-f0-9]{40}$/.test(r.revision) ? '/tree/' + r.revision : '')
  const title = `<div class="head row spread"><div class="row grow">${tile({ icon: (p.id - 1) % 6 }, true)}<div class="grow"><div class="row wrap"><h2>${esc(p.name)}</h2>${badge(s)}</div><div class="muted">${esc(p.ownerName)} · ${sub ? date(d.created) : 'Ready to submit'} · ${esc(p.runtime)}</div></div></div>${sub ? `<select class="filter" aria-label="Version" id="version">${d.versions.map(x => `<option value="${x.version}" ${x.version === d.version ? 'selected' : ''}>v${x.version}</option>`).join('')}</select>` : ''}<a class="btn" target="_blank" rel="noopener noreferrer" href="${esc(url)}">${icon('git')} GitHub</a></div>`
  const policy = `<div class="section"><h3>Acceptance criteria</h3>${p.checks.map((c, i) => `<p class="break">${i + 1}. ${esc(c.requirement)}</p>`).join('')}<div class="note">Threshold ${p.threshold}/100 · ${p.auto ? 'Automatic approval enabled' : 'Reviewer sign-off'} · ${p.ai ? 'AI enabled' : 'AI disabled'}<br>Entry point · ${esc(p.entry)}</div></div>`
  let content = policy, actions = ''
  if (sub) {
    const tabs = ['Overview', 'Analysis', 'Tests', 'Evidence', 'History', ...(admin() ? ['Email'] : [])]
    let panel = ''
    if (tab === 0) {
      panel = `<div class="agent">${art}<h3 class="row">${icon('star')} Review agent</h3><p><b>${r ? (r.score != null ? r.score + '/100' : 'Score incomplete') : 'Assessment in progress'}</b><br>${esc(r?.summary || 'Checking the submission against your acceptance criteria.')}</p>${r ? btn('View analysis ' + icon('arrow'), 'tab:1', 'link') : ''}</div>`
      const decision = d.events.find(x => x.version === d.version && x.actor !== 'Review agent' && !x.action.startsWith('Submitted') && x.action !== 'Requeued')
      if (decision) panel += section('Reviewer feedback', decision.note)
      if (sub.track) panel += section('Track', sub.track)
      panel += section('Project overview', sub.overview) + section('Problem statement', sub.problem) + '<div class="pair">' + section('Expected outcome', sub.expected) + section('Current outcome', sub.current) + '</div>' + section('Pending work & blockers', sub.block || 'None reported.') + policy
    } else if (tab === 1) panel = analysis(r)
    else if (tab === 2) panel = `<h3>Independent acceptance tests</h3>${r?.runs?.length ? r.runs.map(t => testRow(t.requirement, t.expected, t.actual, t.passed ? 'Pass' : 'Fail')).join('') : '<p>No completed independent tests.</p>'}<h3 class="section">Team-reported results</h3>${sub.tests.map(t => testRow(t.title, t.want, t.got, t.result)).join('')}`
    else if (tab === 3) panel = `<h3>Source snapshot</h3><p>${esc(r?.revision || sub.ref)}</p>${sub.hasPdf ? `<div class="line"><a href="/api/submissions/${d.id}/pdf" target="_blank" rel="noopener noreferrer">Open problem statement PDF (${esc(sub.problem_pdf_name || 'problem-statement.pdf')}) ↗</a></div>` : ''}${section('Supporting evidence', sub.evidence || 'No notes attached.')}${sub.link ? `<a href="${esc(sub.link)}" target="_blank" rel="noopener noreferrer">Open submitted demo ↗</a>` : ''} ${r?.ai ? section('Visual assessment', r.ai.visual_notes) : ''} ${sub.shots.map((s, i) => `<div class="line"><img class="shot" src="${esc(s)}" alt="Screenshot ${i + 1}"></div>`).join('')}`
    else if (tab === 4) panel = d.events.map(x => `<div class="line"><div class="meta">v${x.version} · ${date(x.created)} · ${esc(x.actor)}</div><b>${esc(x.action)}</b><p>${esc(x.note)}</p></div>`).join('')
    else panel = `<h3>Notification outbox</h3><p class="meta">Drafts stay local. Refresh to update delivery states.</p>${d.mail.map(m => `<details class="line"><summary>${esc(m.state)} · ${esc(m.subject)}</summary><small>To ${esc(m.recipient)}</small><p>${esc(m.body)}</p>${btn('Copy email', 'copy:' + m.id, 'link')}</details>`).join('')}`
    content = `<div class="tabs">${tabs.map((t, i) => btn(t, 'tab:' + i, tab === i ? 'on' : '')).join('')}</div><div class="body">${panel}</div>`
  } else content = `<div class="body">${!admin() ? `<div class="note row spread"><span>Project created. Complete the submission form to send it for review.</span>${btn('Submit for review', 'submit', 'purple', 'plus')}</div>` : '<p>Waiting for the team member to submit.</p>'}${policy}</div>`
  if (!latest) actions = btn('Back to latest', 'latest')
  else if (!admin() && !busy(s)) actions = btn(sub ? 'Submit revision' : 'New submission', 'submit', 'dark', 'plus')
  else if (admin() && sub && !busy(s) && !['Approved', 'Rejected'].includes(s)) {
    actions = (s === 'Manual review' ? btn('Retry', 'retry', 'bare', 'clock') : '') + btn('Discuss', 'decide:5', 'bare', 'meet') + btn('Reject', 'decide:7', 'bare bad') + btn('Request changes', 'decide:4') + btn('Approve', 'decide:6', 'purple', 'check')
  }
  $('detail').innerHTML = title + content + `<div class="bar">${r ? btn('Report', 'report', 'bare', 'receipt') : ''}<div class="row wrap">${actions || badge(s)}</div></div>`
  if ($('version')) $('version').onchange = e => { version = +e.target.value; load().catch(fail) }
}
function testRow(title, want, got, state) {
  return `<div class="line"><div class="row spread"><b>${esc(title)}</b><b class="${state === 'Pass' ? 'good' : 'bad'}">${esc(state)}</b></div><p>Expected · ${esc(want)}\nActual · ${esc(got)}</p></div>`
}
function analysis(r) {
  if (!r) return '<p>Assessment in progress. This page updates automatically.</p>'
  const m = r.metrics
  return `<div class="row spread"><h2>${r.score != null ? r.score + '/100' : 'Incomplete score'}</h2>${badge(r.status)}</div><p style="margin-top:7px">${esc(r.summary)}</p>
 ${r.holds.length ? `<div class="warning"><b>Reviewer attention</b>${r.holds.map(x => `<p>• ${esc(x)}</p>`).join('')}</div>` : ''}
 ${r.issues.length ? '<h3 class="section">Required corrections</h3>' : ''}
 ${r.issues.map(x => `<div class="line"><b>${esc(x.area)}</b><p>${esc(x.problem)}</p><p class="good">${esc(x.fix)}</p></div>`).join('')}
 ${r.ai ? section('AI review · ' + r.ai.model, r.ai.summary) + r.ai.criteria.map(c => `<div class="line"><b>Requirement ${c.criterion} · ${esc(c.verdict)}</b><p>${esc(c.reason)}</p><small>${esc(c.source)}</small></div>`).join('') : ''}
 ${m ? `<h3 class="section">Codebase</h3><p>${m.code_files} supported code files · ${m.lines} lines · ${m.test_files} test files</p><details><summary>Source inventory</summary><p class="break">${esc(m.analyzed_files.join('\n'))}</p>${m.omitted.length ? section('Omitted files', m.omitted.join('\n')) : ''}</details>` : ''}
 ${r.weights ? `<h3 class="section">Scoring breakdown</h3><p class="meta">${r.assessed}/100 points assessed. Missing checks never earn credit.</p><br>${Object.entries(r.weights).map(([name, max]) => `<div class="row spread"><span>${esc(name)}</span><b>${r.scores[name] ?? '—'} / ${max}</b></div><div class="progress"><div style="width:${(r.scores[name] || 0) / max * 100}%"></div></div>`).join('')}` : ''}`
}


function account() {
  modal('My account', `<p class="note">${esc(ws.user.name)} · ${esc(ws.user.role)}<br>${esc(ws.user.email)}</p>${admin() ? '<h3>Server settings</h3>' + Object.entries(ws.settings).map(([k, v]) => `<div class="row spread line"><b>${esc(k)}</b><span class="${v ? 'good' : 'muted'}">${v ? 'Configured' : 'Off'}</span></div>`).join('') + '<p class="note">These indicators reflect configuration only. Check each review for service errors.</p>' : ''}<footer>${btn('Change password', 'password')}${btn('Sign out', 'logout', 'dark')}</footer>`)
}
function passwordForm() {
  modal('Change password', `<form id="entry">${field('current', 'Current password', '', 0, 'password')}${field('new', 'New password · 12+ characters', '', 0, 'password')}<div class="note">You will be signed out on every device.</div>${footer('Change password')}</form>`)
  form(async obj => { await api('password', obj); loginScreen(); toast('Password changed. Sign in again.') })
}
function team() {
  const heads = ws.reviewers || []
  modal('Team members', `${heads.length ? '<h3>Reviewers / Heads</h3>' + heads.map(x => `<div class="line"><b>${esc(x.name)}</b><p>${esc(x.email)}</p></div>`).join('') : ''}<h3>Submitters</h3>${ws.members.map(x => `<div class="line"><b>${esc(x.name)}</b><p>${esc(x.email)}</p></div>`).join('') || '<p class="meta">No submitters yet.</p>'}<form id="entry"><h3>Add an account</h3>${field('name', 'Full name')}${field('email', 'Work email', '', 0, 'email')}${select('role', 'Role', ['submitter', 'reviewer'], 'submitter')}${field('password', 'Initial password · 12+ characters', '', 0, 'password')}<p class="note">Share the login privately. Submitters only see projects assigned to them; reviewers see all projects.</p>${footer('Create account')}</form>`)
  form(async obj => { await api('users', obj); $('pop').close(); await load(); toast('Account created') })
}
function addCheck() {
  $('checks').insertAdjacentHTML('beforeend', `<div class="test"><div class="row spread"><b>Acceptance check</b>${btn('Remove', 'remove', 'bare')}</div>${field('requirement', 'Requirement', '', 2)}${field('stdin', 'Program input · optional', '', 2, 'text', true)}${field('expected', 'Expected standard output or acceptance criterion', '', 2)}</div>`)
}
function rows(id) {
  return [...$(id).querySelectorAll('.test')].map(el => Object.fromEntries([...el.querySelectorAll('[name]')].map(x => [x.name, x.value])))
}
function createProject() {
  if (admin() && !ws.members.length) { team(); return }
  const ownerField = admin() ? select('owner', 'Assigned submitter', ws.members.map(x => x.email)) : ''
  const reviewerOpts = admin() ? `${field('threshold', 'Approval threshold · 90–100', '90', 0, 'number')}
 ${checkbox('ai', 'Enable OpenAI review. Authorized source, screenshots, tests and project descriptions will be sent to the configured model.')}
 ${checkbox('auto', 'Enable automatic approval only when all required checks and evidence pass.')}` : ''
  modal(admin() ? 'Assign a project' : 'Create a project', `<form id="entry">${field('name', 'Project name')}${ownerField} ${field('repo', 'GitHub repository · https://github.com/owner/repo', '', 0, 'url')}
 <div class="row fields">${select('runtime', 'Execution profile', ['static', 'python', 'node'], admin() ? 'python' : 'static')}${field('entry', 'Entry point', admin() ? 'main.py' : 'README.md')}</div>
 <div class="note">Python and Node profiles run the entry point once per input and compare its output with the expected text. Choose static for general/web/AI projects.</div>
 <div id="checks"></div>${btn('Add acceptance check', 'addcheck', 'link', 'plus')}
 ${reviewerOpts}
 ${footer(admin() ? 'Assign project' : 'Create project')}</form>`)
  addCheck()
  const f = $('entry').elements
  f.runtime.onchange = () => { f.entry.value = f.runtime.value === 'node' ? 'main.js' : f.runtime.value === 'static' ? 'README.md' : 'main.py' }
  form(async obj => {
    let checks = rows('checks')
    if (!checks.length) throw Error('Add at least one acceptance check.')
    let { name, owner, repo, runtime, entry, threshold, ai, auto } = obj
    let body = admin()
      ? { name, owner, repo, runtime, entry, threshold: Number(threshold), ai: !!ai, auto: !!auto, checks }
      : { name, owner: '', repo, runtime, entry, threshold: 90, ai: true, auto: false, checks }
    let r = await api('projects', body)
    $('pop').close(); search = status = ''; mode = 'reviews'; opened = true; await load(r.id)
    if (!admin()) submitProject()
  })
}
function addTest(t = {}) {
  $('tests').insertAdjacentHTML('beforeend', `<div class="test"><div class="row spread"><b>Test result</b>${btn('Remove', 'remove', 'bare')}</div>${field('title', 'Test case', t.title)}<div class="row fields">${field('want', 'Expected', t.want, 2)}${field('got', 'Actual', t.got, 2)}</div>${select('result', 'Result', ['Pass', 'Fail', 'Blocked'], t.result)}</div>`)
}
function readFile(file) {
  return new Promise((resolve, reject) => {
    let fr = new FileReader()
    fr.onerror = () => reject(Error('Unable to read file.'))
    fr.onload = () => resolve(fr.result)
    fr.readAsDataURL(file)
  })
}
const tracks = ['L1 · GenAI & LLM Application Engineering', 'L2 · MLOps & AI Infrastructure Engineering', 'L3 · Data Engineering for AI Systems', 'L4 · AI/ML Research & Data Science', 'L5 · AI Security & Red Teaming', 'L6 · Computer Vision Engineering']
function submitProject() {
  const old = d.submission || {}
  const previous = p.version, id = p.id
  modal(previous ? 'Submit revision' : 'Submit for review', `<form id="entry">
 <div class="note"><b>${esc(p.name)}</b> · v${previous + 1}<br>${esc(p.repo)}<br>${p.ai ? 'AI review is enabled. Submit only data authorized for external analysis.' : 'AI review is disabled.'}</div>
 ${select('track', 'Project track', tracks, old.track || tracks[0])}
 ${field('overview', '1. Project overview and objectives', old.overview, 2)}
 ${field('problem', '2. Problem statement', old.problem, 2)}
 ${field('expected', '3. Expected outcome and success criteria', old.expected || p.checks.map(c => c.requirement).join('\n'), 3)}
 ${field('current', '4. Current outcome and limitations', old.current, 3)}
 ${field('evidence', 'Evidence or execution log · optional', old.evidence, 2, 'text', true)}
 ${field('link', 'Demo link · optional HTTPS', old.link, 0, 'url', true)}
 <label>Current screenshots (outcome proof) · up to 4, under 2 MB each<input type="file" id="images" accept="image/png,image/jpeg,image/webp" multiple></label>
 ${field('ref', '5. GitHub branch or commit', 'HEAD')}
 <label>Alternative ZIP snapshot · optional, up to 8 MB<input id="archive" type="file" accept=".zip"></label>
 <p class="meta">ZIP files require reviewer sign-off. Reattach current screenshots and any ZIP for each version. Remove secrets before submitting.</p>
 <h3>6. Testing and validation</h3><div id="tests"></div>${btn('Add test case', 'addtest', 'link', 'plus')}
 ${field('block', '7. Pending tasks and blockers · leave blank if none', old.block, 2, 'text', true)}
 ${footer('Submit for review')}</form>`)
  if (old.tests) old.tests.forEach(addTest); else addTest()
  form(async obj => {
    const tests = rows('tests')
    if (!tests.length) throw Error('Add at least one test.')
    let files = [...$('images').files], zip = $('archive').files[0]
    if (files.length > 4 || files.some(x => x.size > 2000000) || zip?.size > 8000000) throw Error('Check image and ZIP size limits.')
    const { track, overview, problem, expected, current, evidence, link, ref, block } = obj
    const shots = await Promise.all(files.map(readFile))
    const archive = zip ? (await readFile(zip)).split(',')[1] : ''
    await api('projects/' + id + '/submit', { track, overview, problem, expected, current, evidence, link, ref, block, shots, archive, tests, previous })
    $('pop').close(); status = search = ''; version = tab = 0; await load(id); toast('Review queued')
  })
}
function decision(n) {
  const r = d.report, sid = d.id, action = states[n]
  let template = n === 6 ? 'I have verified the submitted implementation and evidence.' : n === 5 ? 'Please share your availability for a technical walkthrough.' : 'Please address the following findings.'
  if (n !== 6) template += '\n\n' + [...r.issues.map(x => x.problem + ' — ' + x.fix), ...r.holds].join('\n')
  modal(action, `<form id="entry"><div class="note">${esc(p.name)} · v${d.version}<br>${esc(r.summary)}</div>
 ${n === 6 ? '<div class="warning">Manual approval overrides the automated recommendation. Explain any accepted exceptions in your feedback.</div>' : ''}
 ${field('note', 'Reviewer feedback', template.slice(0, 3900), 7)}
 ${n === 6 ? checkbox('ack', 'I verified the code, test results and outstanding exceptions.') : ''}
 <p class="meta">${ws.settings['Email enabled'] ? 'An email will be queued for the submitter.' : 'A draft will be added to the email outbox.'}</p>${footer('Confirm decision')}</form>`)
  form(async obj => {
    await api('reviews/' + sid + '/decision', { status: action, note: obj.note, acknowledged: !!obj.ack })
    $('pop').close(); status = ''; tab = 0; await load(); toast('Decision recorded')
  })
}
function download() {
  const { submission, report, version, status, events } = d
  const result = { project: p.name, repo: p.repo, version, status, submittedBy: p.owner, submission: { ...submission, shots: submission.shots.length }, report, history: events.filter(x => x.version <= version) }
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }))
  a.download = 'review-' + p.id + '-v' + version + '.json'; a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1500)
}
function fail(e) { toast(e.message) }
async function action(el) {
  const [k, x] = el.dataset.act.split(':')
  switch (k) {
    case 'close': $('pop').close(); break
    case 'refresh': await load(); break
    case 'account': account(); break
    case 'team': team(); break
    case 'password': passwordForm(); break
    case 'create': createProject(); break
    case 'addcheck': addCheck(); break
    case 'addtest': addTest(); break
    case 'remove': el.closest('.test').remove(); break
    case 'open': opened = true; version = tab = 0; await load(+x); window.scrollTo(0, 0); break
    case 'back': opened = false; render(); break
    case 'reviews': case 'insights': mode = k; opened = false; await load(); break
    case 'filter': search = ''; status = states[+x]; mode = 'reviews'; opened = false; await load(); break
    case 'tab': tab = +x; detail(); break
    case 'latest': version = tab = 0; await load(); break
    case 'submit': submitProject(); break
    case 'decide': decision(+x); break
    case 'retry': await api('reviews/' + d.id + '/retry', {}); status = ''; await load(); break
    case 'report': download(); break
    case 'copy': {
      const m = d.mail.find(y => y.id === +x)
      const text = m.subject + '\n\n' + m.body
      try { await navigator.clipboard.writeText(text); toast('Copied') }
      catch { modal('Email draft', `<textarea rows="12" readonly>${esc(text)}</textarea>`) }
      break
    }
    case 'logout': await api('logout', {}); loginScreen(); break
  }
}
document.addEventListener('click', e => {
  const el = e.target.closest('[data-act]')
  if (el) action(el).catch(fail)
})
setInterval(() => {
  if (ws && ws.projects.some(x => busy(x.status)) && !$('pop').open && !document.hidden && document.activeElement !== $('search')) {
    load().catch(fail)
  }
}, 4000)
load().catch(e => { if (!ws) loginScreen(); else fail(e) })

