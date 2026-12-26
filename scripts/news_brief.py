"""Daily market summary (GitHub Actions, free Gemini/Gemma, one call a day).

Runs in every hourly news run but only writes once per Malaysian day, after 6 pm (Bursa has closed):
reads today's in-depth analyses and headline summaries plus the market prices we already store, and asks the
model for a short bilingual summary: what happened, what it means for KLCI / US stocks / the ringgit / gold / oil,
and this week's trend. Accuracy guard: every number in the summary must appear in the input we gave it
(unit changes allowed); a summary that fails is retried once with the problems listed, otherwise nothing is saved
and the next hourly run tries again. Saved to the Supabase table market_brief (supabase/news_v2.sql).
"""
import json, os, sys, re, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from news_summarize_gemini import sb, gemini, nums, calls_left

def allowed(text):
    a = set(nums(text))
    for i, m in enumerate('january february march april may june july august september october november december'.split()):
        if m in text.lower(): a.add(i + 1)
    return a

def bad_numbers(out, src_text):
    ok = allowed(src_text); probs = []
    def walk(o):
        if isinstance(o, str):
            for n in nums(o):
                if not any(abs(n - a * 10 ** k) <= 1e-6 * max(1, abs(n)) for a in ok for k in range(-4, 5)):
                    probs.append(f'number {n:g} is not in the input: "{o[:60]}"')
        elif isinstance(o, list): [walk(x) for x in o]
        elif isinstance(o, dict): [walk(x) for x in o.values()]
    walk(out); return probs

def market_lines(rows):
    out = []
    for m in rows:
        v = m.get('v') or []
        if len(v) < 2: continue
        d1 = v[-1] / v[-2] - 1; d5 = v[-1] / v[-6] - 1 if len(v) >= 6 else None
        out.append(f"{m['name_en']} ({m['name_zh']}): last close {v[-1]:,.2f}; 1-day {d1*100:+.2f}%" + (f"; 5-day {d5*100:+.2f}%" if d5 is not None else '') + f" (as of {m['x'][-1]})")
    return out

PROMPT = """You write the DAILY MARKET SUMMARY for one private reader: a Malaysian beginner investor learning to read markets.
INPUT = today's news summaries and market closing prices below. They are your ONLY source of facts.
Rules:
- Use only facts and numbers from the input; never add outside facts, names, numbers or dates. Every number you write must appear in the input.
- Keep company, people and organisation names in English (e.g. Bank Negara Malaysia, Nvidia, OPR); Chinese must be natural Simplified Chinese.
- PLAIN LANGUAGE (very important): the reader is a beginner who gets bored by news-speak. Write the way you would explain it to a friend over teh tarik.
- Short sentences: about 25 Chinese characters or fewer each. One idea per sentence.
- Use everyday words instead of market jargon. If a jargon word must stay, explain it once in brackets. Examples: 权重股（市值大、最能带动大盘的股票）, 获利回吐（赚了钱的人先卖出）, 买盘（买的人）, 鹰派（倾向加息）, 收益率（投资每年大约赚多少 %）.
- Say who did what and why it matters in plain words. Avoid stiff phrases such as 由于…的情况下, 方面, 进行, 予以, 呈现…态势.
- Never write a sentence that cannot be understood without the article (e.g. "相关概率达到 86%"): say what the number is about, or leave it out.
- Bad: 由于金融权重股持续获得买盘支撑，马股在午盘时段上升。 Good: 银行股有人买进，带动马股中午走高。
- English: short, plain sentences too; explain jargon the same way.
- 'points': the 4-6 most important things today for a Malaysian investor, each one sentence, citing the news ids it comes from.
- 'markets': one short sentence each for KLCI, US stocks (S&P 500), USD/MYR (ringgit), gold and Brent oil, using the given prices/changes and, where the news explains it, why.
- 'trend': 2-4 sentences of YOUR analysis of the trend this week and what to watch next. Label it clearly as analysis; no buy/sell advice, no price targets.
- 'lesson': one sentence: which basic idea today's news is a good example of (e.g. interest rates and banks, currency and exports).
Return JSON:
{"zh":{"title":"one-line headline for today","points":[{"t":"...","ids":["news id"]}],"markets":[{"name":"KLCI","t":"..."}],"trend":"...","lesson":"..."},
 "en":{"title":"...","points":[{"t":"...","ids":["..."]}],"markets":[{"name":"KLCI","t":"..."}],"trend":"...","lesson":"..."}}
"""

def main():
    if not os.environ.get('GEMINI_API_KEY') or not os.environ.get('INGEST_KEY'):
        print('GEMINI_API_KEY / INGEST_KEY missing: daily summary skipped'); return
    myt = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)
    force = '--force' in sys.argv
    if myt.hour < 18 and not force:
        print('daily summary is written after 6 pm Malaysia time'); return
    day = myt.date().isoformat()
    if sb('GET', f'market_brief?day=eq.{day}&select=day') and not force:
        print('today\'s summary already exists'); return
    if calls_left() <= 0:
        print('no Gemini budget left today; summary skipped'); return
    deep = sb('GET', f'news_items?select=id,country,title_en,summary_en,summary_zh,meaning_en&day=eq.{day}&depth=eq.deep&order=published_at.desc&limit=25')
    brief = sb('GET', f'news_items?select=id,country,title_en,summary_en&day=eq.{day}&depth=in.(brief,nodeep)&summary_en=not.is.null&order=published_at.desc&limit=40')
    if len(deep) + len(brief) < 5:
        print('too little news today for a summary'); return
    mk = sb('GET', 'market_snap?select=sym,name_zh,name_en,x,v')
    lines = market_lines(mk)
    src = '\n'.join(['MARKETS:'] + lines + ['', 'IN-DEPTH NEWS:'] +
                    [json.dumps({'id': d['id'], 'country': d['country'], 'title': d['title_en'], 'summary': d['summary_en'], 'meaning': d.get('meaning_en') or ''}, ensure_ascii=False) for d in deep] +
                    ['', 'OTHER HEADLINES:'] + [json.dumps({'id': d['id'], 'country': d['country'], 'title': d['title_en'], 'summary': d['summary_en']}, ensure_ascii=False) for d in brief])
    ids = {d['id'] for d in deep + brief}
    fb = ''
    for attempt in range(2):
        try:
            res = gemini(PROMPT + fb + '\nINPUT:\n' + src, 0.2)
        except RuntimeError as e:
            print('::warning::Gemini unavailable, summary will be retried next run:', str(e)[:200]); return
        out = {}
        for lang in ('zh', 'en'):
            r = res.get(lang) or {}
            out[lang] = {'title': str(r.get('title', ''))[:120],
                         'points': [{'t': str(p.get('t', ''))[:400], 'ids': [i for i in (p.get('ids') or []) if i in ids][:4]} for p in (r.get('points') or []) if isinstance(p, dict) and p.get('t')][:6],
                         'markets': [{'name': str(m.get('name', ''))[:30], 't': str(m.get('t', ''))[:300]} for m in (r.get('markets') or []) if isinstance(m, dict) and m.get('t')][:6],
                         'trend': str(r.get('trend', ''))[:900], 'lesson': str(r.get('lesson', ''))[:300]}
        probs = bad_numbers(out, src)
        if not out['zh']['points'] or not out['en']['points']: probs.append('no points returned')
        if not probs: break
        print(f'attempt {attempt + 1}: {len(probs)} problems', probs[:3])
        fb = '\nYOUR PREVIOUS VERSION FAILED THE CHECK. Fix these (drop the claim rather than guess):\n' + '\n'.join('- ' + p for p in probs[:20]) + '\n'
    else:
        print('::warning::summary failed the number check twice; not saved'); return
    row = {'day': day, 'zh': json.dumps(out['zh'], ensure_ascii=False), 'en': json.dumps(out['en'], ensure_ascii=False),
           'data': {'markets': lines, 'deep': len(deep), 'brief': len(brief)}, 'updated_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    sb('POST', 'market_brief?on_conflict=day', [row], 'resolution=merge-duplicates,return=minimal')
    print(f'daily summary saved for {day}: {len(out["zh"]["points"])} points')

if __name__ == '__main__':
    main()
