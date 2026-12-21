/*
 * Intake questionnaire (שאלון קליטה). Static page, no server: the answers stay in the
 * browser until the client sends them. The questions come from questions.json, the same
 * list the wizard's importer reads (docs/skills/intake-questionnaire/SKILL.md).
 *
 * URL parameters: lang=ar|he (default ar), staff=1 (office staff: all questions, Hebrew
 * by default), drive=<Apps Script web-app URL> + key=<its TOKEN> (saves straight into the
 * office Drive, see drive/Code.gs), to=<office WhatsApp number, digits only> (fallback).
 * The URL and key are never stored in the repo (it is public).
 * The text ends with a line "#שאלון:<base64url JSON>" that the wizard reads.
 */
(function () {
  'use strict';
  var params = new URLSearchParams(location.search);
  // the office's offline copy (build_offline.py) opens in staff mode with the questions inlined
  var staff = params.get('staff') === '1' || window.QUESTIONNAIRE_STAFF === true;
  var lang = params.get('lang') === 'he' || (staff && params.get('lang') !== 'ar') ? 'he' : 'ar';
  var to = (params.get('to') || '').replace(/\D/g, '');
  var drive = /^https:\/\/script\.google\.com\//.test(params.get('drive') || '') ? params.get('drive') : '';
  var key = params.get('key') || '';
  // the client's offline copy (build_offline.py --send): WhatsApp numbers to send to, one after another
  var sendTo = (window.QUESTIONNAIRE_SEND || []).filter(function (r) { return /^\d{8,15}$/.test(r.to); });
  var STORE = 'intake-questionnaire-v1';

  var UI = {
    ar: { title: 'استبيان', intro: 'الأسئلة قصيرة. جاوب على اللي بتعرفه، واللي ما بتعرفه اتركه فاضي.',
      next: 'التالي', back: 'رجوع', yes: 'آه', no: 'لا', required: 'لازم تجاوب على هاد السؤال',
      doneTitle: 'خلصنا. شكراً إلك', doneText: 'اضغط على الزر لإرسال الأجوبة للمكتب بالواتساب.',
      send: 'إرسال للمكتب بالواتساب', copy: 'نسخ الأجوبة', copied: 'تم النسخ', download: 'تنزيل ملف',
      saveDrive: 'إرسال للمكتب', sending: 'عم نبعت...', sent: 'وصلت الأجوبة للمكتب. شكراً',
      sendFailed: 'ما وصلت. جرّب كمان مرة، أو اضغط "نسخ الأجوبة" وابعتها للمكتب.',
      doneTextDrive: 'اضغط على الزر لإرسال الأجوبة للمكتب.',
      doneTextPick: 'اضغط على الزر، رح يفتح الواتساب. اختار محادثة المكتب واضغط إرسال.',
      sendHint: 'بآخر الاستبيان اضغط على الزر الأخضر، والأجوبة بتنبعت للمكتب بالواتساب.',
      sendSeq: 'اضغط على الأزرار الخضرا واحد ورا التاني. كل زر بيفتح الواتساب والأجوبة مكتوبة، وانت بس اضغط إرسال.',
      sendTo: 'إرسال لـ', sentTo: 'تم الإرسال لـ', allSent: 'شكراً إلك. الأجوبة وصلت للمكتب، ورح نتواصل معك.',
      other: 'עברית', days: ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'] },
    he: { title: 'שאלון קליטה', intro: 'השאלות קצרות. ענה על מה שאתה יודע, ומה שלא ידוע אפשר להשאיר ריק.',
      next: 'הבא', back: 'חזרה', yes: 'כן', no: 'לא', required: 'יש לענות על השאלה הזו',
      doneTitle: 'סיימנו. תודה', doneText: 'לחץ על הכפתור כדי לשלוח את התשובות למשרד בוואטסאפ.',
      send: 'שליחה למשרד בוואטסאפ', copy: 'העתקת התשובות', copied: 'הועתק', download: 'הורדת קובץ',
      saveDrive: 'שליחה למשרד', sending: 'שולח...', sent: 'התשובות נשמרו בתיקיית הלקוח בדרייב.',
      sendFailed: 'השליחה נכשלה. נסה שוב, או לחץ "העתקת התשובות" ושלח למשרד.',
      doneTextDrive: 'לחץ על הכפתור כדי לשלוח את התשובות למשרד.',
      doneTextPick: 'לחץ על הכפתור, הוואטסאפ ייפתח. בחר את השיחה עם המשרד ולחץ שליחה.',
      sendHint: 'בסוף השאלון לחץ על הכפתור הירוק, והתשובות יישלחו למשרד בוואטסאפ.',
      sendSeq: 'לחץ על הכפתורים הירוקים בזה אחר זה. כל כפתור פותח וואטסאפ עם התשובות, ונשאר רק ללחוץ שליחה.',
      sendTo: 'שליחה ל', sentTo: 'נשלח ל', allSent: 'תודה. התשובות הגיעו למשרד, ונחזור אליך.',
      load: 'טעינת שאלון שהלקוח מילא', loadHint: 'הדבק כאן את תוכן קובץ השאלון מהדרייב',
      loadOk: 'טעינה', loadBad: 'לא נמצא שאלון בטקסט שהודבק.',
      other: 'العربية', days: ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'] }
  };
  var t = UI[lang];
  document.documentElement.lang = lang;

  var app = document.getElementById('app');
  var sections = [];
  var answers = {};
  var step = 0;
  try { answers = JSON.parse(localStorage.getItem(STORE) || '{}') || {}; } catch (e) { answers = {}; }
  var save = function () { try { localStorage.setItem(STORE, JSON.stringify(answers)); } catch (e) { /* private mode */ } };

  function cond(c) {
    if (!c) return true;
    if (c.all) return c.all.every(cond);
    var v = answers[c.q];
    if ('eq' in c) return v === c.eq;
    if ('ne' in c) return v !== undefined && v !== c.ne;
    if ('in' in c) return c['in'].indexOf(v) >= 0;
    if ('has' in c) return Array.isArray(v) && v.indexOf(c.has) >= 0;
    if ('not' in c) return v !== c.not;
    if (c.empty) return empty(v);
    // a month left empty, or this month or later (still working)
    if (c.recent) return empty(v) || v >= new Date().toISOString().slice(0, 7);
    return true;
  }
  // answers other questions depend on: re-draw the screen when they change
  function dependsOn(id) {
    var found = false;
    var walk = function (c) { if (!c) return; if (c.all) c.all.forEach(walk); else if (c.q === id) found = true; };
    sections.forEach(function (s) { s.questions.forEach(function (q) { walk(q['if']); }); });
    return found;
  }
  var empty = function (v) { return v === undefined || v === null || v === '' || (Array.isArray(v) && !v.length); };
  var visible = function (q) { return (staff || !q.staff) && cond(q['if']); };

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'on') Object.keys(attrs.on).forEach(function (e) { n.addEventListener(e, attrs.on[e]); });
      else if (k === 'text') n.textContent = attrs.text;
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }

  function set(id, v) {
    if (empty(v)) delete answers[id]; else answers[id] = v;
    save();
  }

  function optionButtons(q, opts) {
    var box = el('div', { 'class': 'opts', role: 'group' });
    opts.forEach(function (o) {
      var b = el('button', { type: 'button', text: o.label, 'aria-pressed': String(answers[q.id] === o.v) });
      if (answers[q.id] === o.v) b.className = 'on';
      b.addEventListener('click', function () { set(q.id, answers[q.id] === o.v ? undefined : o.v); render(); });
      box.appendChild(b);
    });
    return box;
  }

  function field(q) {
    var label = q[lang];
    var wrap = el('div', { 'class': 'q', id: 'q-' + q.id });
    if (q.type === 'yesno') {
      wrap.appendChild(el('div', { 'class': 'label', text: label }));
      wrap.appendChild(optionButtons(q, [{ v: true, label: t.yes }, { v: false, label: t.no }]));
    } else if (q.type === 'choice') {
      wrap.appendChild(el('div', { 'class': 'label', text: label }));
      wrap.appendChild(optionButtons(q, q.options.map(function (o) { return { v: o.v, label: o[lang] }; })));
    } else if (q.type === 'days') {
      wrap.appendChild(el('div', { 'class': 'label', text: label }));
      var box = el('div', { 'class': 'opts', role: 'group' });
      t.days.forEach(function (name, i) {
        var on = (answers[q.id] || []).indexOf(i) >= 0;
        var b = el('button', { type: 'button', text: name, 'aria-pressed': String(on), 'class': on ? 'on' : '' });
        b.addEventListener('click', function () {
          var cur = (answers[q.id] || []).filter(function (d) { return d !== i; });
          if (!on) cur.push(i);
          set(q.id, cur.sort());
          render();
        });
        box.appendChild(b);
      });
      wrap.appendChild(box);
    } else {
      var id = 'in-' + q.id;
      wrap.appendChild(el('label', { 'for': id, text: label }));
      var type = q.type === 'number' ? 'number' : q.type === 'month' ? 'month' : q.type === 'time' ? 'time' : 'text';
      var input = q.long ? el('textarea', { id: id }) : el('input', { id: id, type: type });
      if (q.inputmode) input.setAttribute('inputmode', q.inputmode);
      if (q.min !== undefined) input.setAttribute('min', q.min);
      if (q.max !== undefined) input.setAttribute('max', q.max);
      if (type === 'number') input.setAttribute('inputmode', 'decimal');
      input.value = answers[q.id] !== undefined ? answers[q.id] : '';
      input.addEventListener('input', function () {
        var v = input.value.trim();
        set(q.id, type === 'number' && v !== '' ? Number(v) : v);
      });
      if (dependsOn(q.id)) input.addEventListener('change', function () { render(); });
      wrap.appendChild(input);
    }
    return wrap;
  }

  function header() {
    var switchTo = new URLSearchParams(location.search);
    switchTo.set('lang', lang === 'ar' ? 'he' : 'ar');
    return [
      el('a', { 'class': 'lang', href: '?' + switchTo.toString(), text: t.other, lang: lang === 'ar' ? 'he' : 'ar' }),
      el('h1', { text: t.title }),
      el('p', { 'class': 'intro', text: t.intro }),
      sendTo.length && !staff ? el('p', { 'class': 'intro send-hint', text: t.sendHint }) : el('span', {})
    ];
  }

  function progress() {
    var bar = el('div', { 'class': 'progress', 'aria-hidden': 'true' });
    for (var i = 0; i <= sections.length; i++) bar.appendChild(el('span', { 'class': i <= step ? 'on' : '' }));
    return bar;
  }

  // Sections with no visible question are skipped (e.g. "more" for most clients)
  var shown = function (s) { return s.questions.some(visible); };
  function move(dir) {
    var i = step + dir;
    while (i >= 0 && i < sections.length && !shown(sections[i])) i += dir;
    step = Math.max(0, Math.min(sections.length, i));
    render();
    window.scrollTo(0, 0);
  }

  // Staff mode (user, 21.12.2026): a required question only warns; a second "הבא" moves on, and
  // "סיום ושמירה" saves a partial questionnaire at any step. The file lists what is missing.
  var warned = {};
  function missingRequired() {
    var out = [];
    sections.forEach(function (s) { s.questions.forEach(function (q) { if (visible(q) && q.required && empty(answers[q.id])) out.push(q); }); });
    return out;
  }
  function finishNow() { step = sections.length; render(); window.scrollTo(0, 0); }
  function next() {
    var s = sections[step];
    var missing = s.questions.filter(function (q) { return visible(q) && q.required && empty(answers[q.id]); });
    if (missing.length && !(staff && warned[step])) {
      if (staff) warned[step] = true;
      render(missing.map(function (q) { return q.id; }));
      var first = document.getElementById('q-' + missing[0].id);
      if (first) first.scrollIntoView({ block: 'center' });
      return;
    }
    move(1);
  }

  // The answers the client sees, and the message to the office (always Hebrew labels)
  function display(q, v, l) {
    if (q.type === 'yesno') return v ? UI[l].yes : UI[l].no;
    if (q.type === 'choice') { var o = q.options.filter(function (x) { return x.v === v; })[0]; return o ? o[l] : String(v); }
    if (q.type === 'days') return v.map(function (d) { return UI[l].days[d]; }).join(', ');
    return String(v);
  }
  function collected() {
    var out = {};
    sections.forEach(function (s) { s.questions.forEach(function (q) { if (visible(q) && !empty(answers[q.id])) out[q.id] = answers[q.id]; }); });
    return out;
  }
  function summary(l) {
    var a = collected();
    var lines = [];
    sections.forEach(function (s) {
      s.questions.forEach(function (q) { if (q.id in a) lines.push(q[l] + ': ' + display(q, a[q.id], l)); });
    });
    return lines.join('\n');
  }
  function b64url(str) {
    var bytes = new TextEncoder().encode(str);
    var bin = '';
    bytes.forEach(function (b) { bin += String.fromCharCode(b); });
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function unb64url(str) {
    var bin = atob(str.replace(/-/g, '+').replace(/_/g, '/'));
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder().decode(bytes);
  }
  // Staff: continue a questionnaire the client already sent (text of the Drive file).
  function loadFrom(text) {
    var m = /#שאלון:([A-Za-z0-9_-]+)/.exec(text || '');
    if (!m) return false;
    try {
      var data = JSON.parse(unb64url(m[1]));
      if (!data || typeof data.a !== 'object') return false;
      answers = data.a; save(); step = 0; render();
      return true;
    } catch (e) { return false; }
  }
  function loader() {
    var box = el('textarea', { rows: '3', placeholder: t.loadHint });
    var err = el('div', { 'class': 'err' });
    var btn = el('button', { type: 'button', 'class': 'secondary', text: t.loadOk, on: { click: function () {
      if (!loadFrom(box.value)) err.textContent = t.loadBad;
    } } });
    var d = el('details', { 'class': 'loader' }, [el('summary', { text: t.load }), box, btn, err]);
    return d;
  }
  function sendToDrive(msg, btn, status) {
    btn.disabled = true;
    status.textContent = t.sending;
    fetch(drive, {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      body: JSON.stringify({ key: key, name: answers.full_name || '', id: answers.id_number || '', text: msg })
    }).then(function (r) { return r.json(); }).then(function (res) {
      if (!res || !res.ok) throw new Error('not saved');
      status.textContent = t.sent;
    }).catch(function () {
      status.textContent = t.sendFailed;
      btn.disabled = false;
    });
  }
  function message() {
    var payload = { q: 1, lang: lang, staff: staff, at: new Date().toISOString(), a: collected(),
      missing: missingRequired().map(function (q) { return q.id; }) };
    return 'שאלון קליטה\n' + summary('he') + '\n\n#שאלון:' + b64url(JSON.stringify(payload));
  }

  function done() {
    var msg = message();
    var copyBtn = el('button', { type: 'button', 'class': 'secondary', text: t.copy });
    copyBtn.addEventListener('click', function () {
      navigator.clipboard.writeText(msg).then(function () { copyBtn.textContent = t.copied; });
    });
    var dl = el('button', { type: 'button', 'class': 'secondary', text: t.download });
    dl.addEventListener('click', function () {
      var a = el('a', { href: URL.createObjectURL(new Blob([msg], { type: 'text/plain;charset=utf-8' })),
        download: (answers.full_name || 'שאלון') + ' - שאלון קליטה.txt' });  // the name the wizard's inbox reads
      document.body.appendChild(a); a.click(); a.remove();
    });
    var buttons = [];
    var status = el('p', { 'class': 'status' });
    if (sendTo.length && !staff) return sendSequence(msg, copyBtn);
    if (drive && key) {
      var driveBtn = el('button', { type: 'button', 'class': 'primary', text: t.saveDrive });
      driveBtn.addEventListener('click', function () { sendToDrive(msg, driveBtn, status); });
      buttons.push(driveBtn);
    } else if (to || !staff) {
      // without an office number (the offline client file) WhatsApp opens and the client picks the office chat
      buttons.push(el('button', { type: 'button', 'class': 'primary', text: t.send, on: { click: function () {
        location.href = 'https://wa.me/' + to + '?text=' + encodeURIComponent(msg);
      } } }));
    }
    buttons.push(copyBtn);
    if (staff) buttons.push(dl);
    var gaps = staff ? missingRequired() : [];
    return [
      el('h2', { text: t.doneTitle }),
      gaps.length ? el('p', { 'class': 'err', text: 'השאלון נשמר חלקי. חסרות תשובות: ' + gaps.map(function (q) { return q.he; }).join('; ') }) : el('span', {}),
      el('p', { text: drive && key ? t.doneTextDrive : (to ? t.doneText : (staff ? '' : t.doneTextPick)) }),
      el('div', { 'class': 'send' }, buttons),
      status,
      el('div', { 'class': 'summary', text: summary(lang) })
    ];
  }

  // one WhatsApp button per office number, shown one after another; the page stays open
  function sendSequence(msg, copyBtn) {
    var status = el('p', { 'class': 'status' });
    var box = el('div', { 'class': 'send' });
    var i = 0;
    function show() {
      box.innerHTML = '';
      sendTo.forEach(function (r, n) {
        var name = r[lang] || r.ar || '';
        if (n < i) box.appendChild(el('p', { 'class': 'status', text: '✓ ' + t.sentTo + name }));
      });
      if (i < sendTo.length) {
        var r = sendTo[i];
        box.appendChild(el('button', { type: 'button', 'class': 'primary wa', text: t.sendTo + (r[lang] || r.ar || ''), on: { click: function () {
          window.open('https://wa.me/' + r.to + '?text=' + encodeURIComponent(msg), '_blank');
          i += 1; show();
        } } }));
      } else {
        status.textContent = t.allSent;
      }
    }
    show();
    return [
      el('h2', { text: t.doneTitle }),
      el('p', { text: t.sendSeq }),
      box,
      status,
      el('div', { 'class': 'send' }, [copyBtn]),
      el('div', { 'class': 'summary', text: summary(lang) })
    ];
  }

  function render(missing) {
    app.innerHTML = '';
    header().forEach(function (n) { app.appendChild(n); });
    app.appendChild(progress());
    if (staff && step === 0) app.appendChild(loader());
    if (step >= sections.length) {
      done().forEach(function (n) { app.appendChild(n); });
    } else {
      var s = sections[step];
      app.appendChild(el('h2', { text: s[lang] }));
      s.questions.filter(visible).forEach(function (q) {
        var f = field(q);
        if (missing && missing.indexOf(q.id) >= 0) {
          f.classList.add('missing');
          f.appendChild(el('div', { 'class': 'err', text: staff ? 'לא נענתה. אפשר להמשיך וללחוץ שוב "הבא".' : t.required }));
        }
        app.appendChild(f);
      });
    }
    var nav = el('div', {}, []);
    if (step > 0) nav.appendChild(el('button', { type: 'button', 'class': 'secondary', text: t.back, on: { click: function () { move(-1); } } }));
    if (step < sections.length) nav.appendChild(el('button', { type: 'button', 'class': 'primary', text: t.next, on: { click: next } }));
    if (staff && step < sections.length) nav.appendChild(el('button', { type: 'button', 'class': 'secondary', text: 'סיום ושמירה', on: { click: finishNow } }));
    app.appendChild(el('div', { 'class': 'nav' }, [nav]));
  }

  (window.QUESTIONNAIRE_DATA ? Promise.resolve(window.QUESTIONNAIRE_DATA)
    : fetch('questions.json').then(function (r) { return r.json(); })).then(function (d) {
    sections = d.sections;
    document.title = t.title;
    render();
  });
  // exposed for tests only
  window.__questionnaire = { message: message, loadFrom: loadFrom, setAnswers: function (a) { answers = a; save(); render(); } };
})();
