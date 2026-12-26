// Automated smoke test for the investing guide. Used by the nightly maintenance task.
// Run: node tests/smoke.js            (uses the Playwright + Chromium preinstalled in the cloud session)
// Exit code 0 = pass, 1 = failures (printed).
const fs = require('fs'), path = require('path'), os = require('os');
const { chromium } = require('playwright');
const ROOT = path.join(__dirname, '..');
const src = fs.readFileSync(path.join(ROOT, 'investment-guide.html'), 'utf8');
const tmp = path.join(os.tmpdir(), 'ig-smoke.html');
fs.writeFileSync(tmp, '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>[hidden]{display:none!important}</style>' + src + '</html>');
(async () => {
  const fails = [];
  const b = await chromium.launch();
  for (const vp of [{ width: 1280, height: 900 }, { width: 390, height: 800 }]) {
    const p = await b.newPage({ viewport: vp });
    p.on('pageerror', e => fails.push(`[${vp.width}] page error: ${e.message}`));
    await p.goto('file://' + tmp); await p.waitForTimeout(600);
    for (const L of ['zh', 'en']) {
      const r = await p.evaluate(lang => {
        const out = []; setLang(lang);
        for (const c of C) {
          if (!EXTRA[c[0]]) out.push('missing EXTRA ' + c[0]);
          if (!C_EN[c[0]] || !EXTRA_EN[c[0]]) out.push('missing English ' + c[0]);
          else if (EXTRA_EN[c[0]].cases.length !== EXTRA[c[0]].cases.length) out.push('case count mismatch ' + c[0]);
          try { openCard(c[0]); for (const t of ['intro', 'deep', 'cases', 'drills', 'do']) document.querySelector('.ltab[data-t="' + t + '"]').click(); if (!MIS[c[0]]) out.push('no hands-on task for ' + c[0]); if (!document.querySelector('.dopanel .mission')) out.push('practice tab empty ' + c[0]); } catch (e) { out.push('card ' + c[0] + ': ' + e.message); }
        }
        closeCard();
        for (const v of VIEWS) { try { show(v); } catch (e) { out.push('view ' + v + ': ' + e.message); } if (document.documentElement.scrollWidth > innerWidth + 1) out.push('horizontal overflow in ' + v); const w = document.querySelector('.wrap'); if (w && w.scrollWidth > w.clientWidth + 1) out.push('horizontal overflow inside the page in ' + v); }
        for (const sc of [['classic', 60], ['random', 36], ['random', 120]]) {
          S.sim = null; newSim({ scen: sc[0], n: sc[1], start: 20000, contrib: 500, dca: true, tpl: 'balanced', goal: 'beat', coach: true, autoReb: true });
          for (let i = 0; i < 130; i++) advance(); renderSim();
          const s = S.sim; if (!s.done) out.push('sim not finished ' + sc); if (!isFinite(s.hn[s.n]) || s.cash < -1) out.push('sim numbers broken ' + sc);
          const etf = PATH.ETF.p[s.n] / PATH.ETF.p[0]; if (etf > 6 || etf < 0.2) out.push('unrealistic ETF path ' + etf.toFixed(2) + ' ' + sc);
        }
        try { buildPlan({ goal: 'basics', months: 3, dpw: 5 }); if (!S.plan2 || S.plan2.items.length < C.length) out.push('plan too short'); if (!todayItems().length) out.push('plan has nothing for today'); show('today'); if (!document.querySelector('#todayRoot .checklist')) out.push('today checklist missing'); show('me'); if (!document.querySelector('#meStats .kpis')) out.push('me stats missing'); openSettings(); if (!document.querySelector('#setBody [data-track]')) out.push('settings music missing'); closeSettings(); celebrate(); if (!icsText().includes('BEGIN:VEVENT')) out.push('calendar file broken'); } catch (e) { out.push('plan/today/me/settings: ' + e.message); }
        try { const id = C[0][0]; S.known[id] = true; S.marks = {}; toggleMark(id); if (!document.querySelector('.chip.marked[data-id="' + id + '"]')) out.push('bookmark not on map'); show('me'); if (!document.querySelector('#meMarks [data-mk="' + id + '"]')) out.push('bookmark not on me page'); todoMode = 'marked'; buildDeck(false); if (deck.length !== 1) out.push('bookmark deck wrong'); relearn(id); if (S.known[id] || !relearning(id)) out.push('relearn did not reset'); closeCard(); show('today'); if (!document.querySelector('#todayRoot [data-rl="' + id + '"]')) out.push('relearn not on today'); S.known[id] = true; updateProgress(); if (relearning(id)) out.push('relearn not cleared'); toggleMark(id); todoMode = 'all'; } catch (e) { out.push('marks/relearn: ' + e.message); }
        try { for (const k in DRILL) for (let i = 0; i < 30; i++) { const q = DRILL[k](); if (!q[0] || !isFinite(q[1]) || q[0].includes('NaN') || q[3].includes('NaN')) out.push('bad drill ' + k + ': ' + q[0]); }
          closeCard(); openCard('pe'); document.querySelector('.ltab[data-t="do"]').click(); const box = document.querySelector('.rdrill'); box.querySelector('.rin').value = '1'; box.querySelector('.rchk').click(); if (!box.querySelector('.rres').textContent) out.push('drill check gave no result');
          document.querySelector('[data-mdone]').click(); if (!(S.applied.pe || {}).done) out.push('hands-on done not saved'); document.querySelector('[data-mdone]').click(); closeCard();
          openRules(); document.querySelector('#rSave').click(); if (!S.rules || !rulesText(S.rules).length) out.push('rules not saved'); openGuide(); if (document.querySelectorAll('.gsec').length !== GUIDE.length) out.push('guide sections missing'); openReplay(); navBack('art'); navBack('art'); navBack('art');
          show('map'); if (!document.querySelector('#units .phub [data-ph="rules"]')) out.push('practice hub missing'); if (document.querySelectorAll('#units .track').length < 6) out.push('learn-together tracks missing'); for (const t of LTRACKS) if (t[4].length < 3) out.push('track too short ' + t[0]); for (const id of ['rates','fx','commodity','shock','earnings','theme','takeover']) if (!byId[id]) out.push('news lesson missing ' + id); openCard('rates'); document.querySelector('.ltab[data-t="do"]').click(); if (document.querySelectorAll('.dopanel [data-rel-l]').length < 3) out.push('related lessons missing'); document.querySelector('.dopanel [data-rel-l]').click(); if (cur === 'rates') out.push('related lesson did not open'); closeCard(); S.miss = {}; missAdd('pe', 'q'); missAdd('dividend', 'd'); openMiss(); if (document.querySelectorAll('#artView .mq').length !== 1 || !document.querySelector('#artView .rdrill .rq')) out.push('mistake book empty'); { const q = cv(byId.pe).q; document.querySelector('#artView .mq .opt[data-k="' + q[2] + '"]').click(); if (missList().some(e => e.id === 'pe')) out.push('mistake not cleared'); } closeArt(); S.miss = {};
          C.slice(0, 6).forEach(c => S.known[c[0]] = true); openWeekQuiz(); if (document.querySelectorAll('#artView [data-wq]').length !== 5) out.push('weekly quiz not 5 questions'); document.querySelectorAll('#artView [data-wq]').forEach(b => b.querySelector('.opt').click()); if (!S.wq || S.wq.wk !== wkKey()) out.push('weekly quiz not saved'); closeArt();
          openNotes(); if (!document.querySelector('#nPrint')) out.push('notes page missing'); closeArt();
          { S.xp = null; S.badges = null; checkBadges(); const t0 = xpS().t; answerFx(true, 'T:a'); answerFx(true, 'T:a'); if (xpS().t !== t0 + 10) out.push('xp: same question should count once a day'); answerFx(true, 'T:b'); answerFx(true, 'T:c'); if (xpS().c !== 4) out.push('combo count wrong'); answerFx(false); if (xpS().c !== 0) out.push('combo not reset'); if (lvAt(0) !== 1 || lvAt(40) !== 2 || lvAt(160) !== 3) out.push('level curve'); if (lvAt(xpS().t + 200) <= lvAt(xpS().t)) out.push('200 XP should level up'); gainXP(200); levelUp(3); if (!document.querySelector('.lvup')) out.push('level-up overlay missing'); document.querySelectorAll('.lvup').forEach(e => e.remove()); show('me'); if (!document.querySelector('.lvcard') || document.querySelectorAll('.bdg').length !== BADGES.length) out.push('me level/badges missing'); if (!/\d/.test(document.querySelector('#streakChip .lvchip').textContent)) out.push('header level chip'); xpS().best = 5; checkBadges(); if (!S.badges.c5) out.push('combo badge not awarded'); } { const v0 = {}; const lp = FML.find(f => f[0] === 'loanpay'); lp[6].forEach(i => v0[i[0]] = i[2]); if (Math.abs(lp[7](v0)[0][1] - 1328.32) > 0.05) out.push('loan payment formula'); FML.forEach(f => { const v = {}; f[6].forEach(i => v[i[0]] = i[2]); if (!f[7](v).every(x => isFinite(x[1]))) out.push('formula not finite: ' + f[0]); if (f[9] && !byId[f[9]]) out.push('formula lesson missing: ' + f[0]); }); openFormulas(); if (document.querySelectorAll('.fml').length !== FML.length) out.push('formula page cards'); const d = document.querySelector('.fml[data-f="roe"]'); d.open = true; d.dispatchEvent(new Event('toggle')); if (!/15%/.test(d.querySelector('.fout').textContent)) out.push('ROE calc output'); closeArt(); } { const D0 = S.days; const d = today(); S.days = {}; [0, 1, 3, 4].forEach(k => S.days[d - k] = 1); const si = streakInfo(); if (si.n !== 4) out.push('streak freeze: expected 4, got ' + si.n); S.days = {}; [0, 2, 3].forEach(k => S.days[d - k] = 1); S.days[d - 1] = 0; S.days = {[d]: 1, [d - 3]: 1}; if (streakInfo().n !== 1) out.push('two missed days should break the streak'); S.days = D0;
 openQuick(); let guard = 0; while (document.querySelector('#qkBody') && !document.querySelector('.qkdone') && guard++ < 12) { const b = document.querySelector('#qkFlip'); if (b) { b.click(); document.querySelector('[data-g="1"]').click(); continue; } const o = document.querySelector('#qkBody .opt'); if (o) { o.click(); document.querySelector('#qkNext').click(); continue; } const c = document.querySelector('#qkChk'); if (c) { c.click(); document.querySelector('#qkNext').click(); continue; } break; } if (!document.querySelector('.qkdone')) out.push('quick mode did not finish'); closeArt();
 openHealth(); const hv = {inc: 5000, exp: 3000, debt: 1000, cash: 24000, inv: 30000, owe: 10000}; document.querySelectorAll('[data-h]').forEach(i => { i.value = hv[i.dataset.h]; i.oninput(); }); const ht = document.querySelector('#hOut').textContent; if (!/20%/.test(ht) || !/6\.0/.test(ht) || !/44,000/.test(ht)) out.push('health check numbers: ' + ht.slice(0, 120)); document.querySelector('#hSave').click(); if (!S.health.hist.length) out.push('health month not saved'); closeArt();
 openLife(); if (document.querySelectorAll('.life').length !== LIFE.length) out.push('life cards'); document.querySelectorAll('.life [data-lo]').forEach(b => b.click()); if ([...document.querySelectorAll('.lres')].some(r => r.hidden || !/\S/.test(r.textContent) || /NaN|undefined/.test(r.textContent))) out.push('life result text'); closeArt();
 openWeekCard(); const im = document.querySelector('.wcimg'); if (!im || !/^data:image\/png/.test(im.src) || im.src.length < 20000) out.push('week card image'); closeArt();
 show('today'); if (!document.querySelector('#quickGo')) out.push('quick button missing on Today'); } if (!searchLessons('OPR').some(c => c[0] === 'rates')) out.push('search OPR misses rates'); if (!searchLessons('股息').length) out.push('search 股息 empty'); show('map'); if (!document.querySelector('#lSearch')) out.push('lesson search box missing'); if (!document.querySelector('#units [data-ph="miss"]') || !document.querySelector('#units [data-ph="wq"]')) out.push('practice rows missing'); S.miss = {}; S.wq = null; { const pk = pickNewsLesson([{ title_zh: '国行维持隔夜政策利率不变', title_en: 'BNM keeps OPR unchanged' }]); if (!pk || pk.id !== 'rates') out.push('news-to-lesson match wrong: ' + (pk && pk.id)); } S.rules = null;
        } catch (e) { out.push('practice: ' + e.message); }
        S.sim = null; return out;
      }, L);
      fails.push(...r.map(x => `[${vp.width} ${L}] ${x}`));
    }
    await p.close();
  }
  await b.close();
  const live = process.argv.includes('--live');
  if (live) {
    try { const r = await fetch('https://xinnying17-source.github.io/Investment/'); if (!r.ok) fails.push('live site HTTP ' + r.status); } catch (e) { fails.push('live site unreachable: ' + e.message); }
  }
  if (fails.length) { console.log('FAIL\n' + [...new Set(fails)].join('\n')); process.exit(1); }
  console.log('PASS: all lessons, views, languages and simulator modes OK');
})();
