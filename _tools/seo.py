#!/usr/bin/env python3
"""Add SEO head tags to the CDL static site without touching visible content.

Run from the repository root:  python3 _tools/seo.py
(needs Pillow). Re-run after adding or editing a page. Idempotent: everything it adds sits between
<!-- SEO:BEGIN --> and <!-- SEO:END --> and is regenerated on each run.
"""
import glob, html, json, re, subprocess, sys
from PIL import Image

BASE = 'https://cdl.dri.chiba-u.jp/'
SITE_JA = '千葉大学 コミュニケーションデザイン研究室'
SITE_EN = 'Communication Design Lab., Chiba University'
LOGO = 'assets/img/70459cf7a60d1abf31d23d4a0e61a218.png'
FOOTER = 'assets/img/01bdea307a3013f8e2e226361460278c.png'
DEFAULT_IMG = 'assets/img/a0732c74339eadefcf56358c8a5f87c0.jpg'
ORG_ID = BASE + '#organization'
SITE_ID = BASE + '#website'

# Hand-written titles/descriptions for the top-level pages.
MAIN = {
    'index.html': (
        f'{SITE_JA} | {SITE_EN}',
        '千葉大学 デザイン・リサーチ・インスティテュート（dri）のコミュニケーションデザイン研究室。サインシステムやブランディング、パッケージなど、地域・行政・企業と協働する公共デザインの研究と実践。'
        ' Communication Design Lab. at Chiba University: research and practice in public design, wayfinding, branding and packaging.'),
    'projects.html': (
        f'プロジェクト Projects | {SITE_JA}',
        'コミュニケーションデザイン研究室のプロジェクト一覧。公共サイン、ウェイファインディング、ブランディング、パッケージなど、墨田区や企業と協働したデザイン。'
        ' Projects of the Communication Design Lab., Chiba University: public signage, wayfinding, branding and packaging.'),
    'activities.html': (
        f'活動・ニュース Activities | {SITE_JA}',
        'コミュニケーションデザイン研究室の受賞、学会発表、国際ワークショップ、展示、イベントなどのニュース。'
        ' News from the Communication Design Lab., Chiba University: awards, conferences, international workshops and exhibitions.'),
    'publications.html': (
        f'研究業績 Publications | {SITE_JA}',
        'コミュニケーションデザイン研究室の研究業績。学会論文・学会発表、修士論文、卒業論文の一覧。'
        ' Publications of the Communication Design Lab., Chiba University: journal papers, conference presentations and theses.'),
    'members.html': (
        f'メンバー Members | {SITE_JA}',
        'コミュニケーションデザイン研究室のメンバー。教員、博士・修士・学部の学生と卒業生。'
        ' Members of the Communication Design Lab., Chiba University: faculty, students and alumni.'),
    'about.html': (
        f'研究室について About | {SITE_JA}',
        '千葉大学 コミュニケーションデザイン研究室について。研究の基本的な方向性、取り組む領域、研究室の名称の変遷。'
        ' About the Communication Design Lab., Chiba University: research direction, fields of design and history.'),
    'contact.html': (
        f'お問い合わせ・アクセス Contact | {SITE_JA}',
        '千葉大学 コミュニケーションデザイン研究室へのお問い合わせとアクセス。西千葉キャンパスと墨田サテライトキャンパス。'
        ' Contact and access for the Communication Design Lab., Chiba University (Nishi-Chiba and Sumida campuses).'),
}

ORG = {
    '@type': 'Organization',
    '@id': ORG_ID,
    'name': SITE_JA,
    'alternateName': [SITE_EN, 'Communication Design Lab.', 'CDL'],
    'url': BASE,
    'logo': {'@type': 'ImageObject', 'url': BASE + LOGO},
    'description': 'Communication Design Lab. at the Design Research Institute (dri), Chiba University: research and practice in public design, wayfinding, branding and packaging.',
    'parentOrganization': {'@type': 'CollegeOrUniversity', 'name': '千葉大学', 'alternateName': 'Chiba University', 'url': 'https://www.chiba-u.jp/'},
    'address': {'@type': 'PostalAddress', 'postalCode': '263-8522', 'addressRegion': '千葉県', 'addressLocality': '千葉市稲毛区', 'streetAddress': '弥生町1-33 千葉大学 西千葉キャンパス 工学部1号棟', 'addressCountry': 'JP'},
    'location': [
        {'@type': 'Place', 'name': '千葉大学 西千葉キャンパス (Chiba University, Nishi-Chiba Campus)',
         'address': {'@type': 'PostalAddress', 'postalCode': '263-8522', 'addressRegion': '千葉県', 'addressLocality': '千葉市稲毛区', 'streetAddress': '弥生町1-33', 'addressCountry': 'JP'}},
        {'@type': 'Place', 'name': '千葉大学 墨田サテライトキャンパス (Chiba University, Sumida Satellite Campus)',
         'address': {'@type': 'PostalAddress', 'postalCode': '131-0044', 'addressRegion': '東京都', 'addressLocality': '墨田区', 'streetAddress': '文花1-19-1', 'addressCountry': 'JP'}},
    ],
    'knowsLanguage': ['ja', 'en'],
}
WEBSITE = {'@type': 'WebSite', '@id': SITE_ID, 'url': BASE, 'name': SITE_JA,
           'alternateName': SITE_EN, 'inLanguage': ['ja', 'en'], 'publisher': {'@id': ORG_ID}}


def text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', fragment))).strip()


def clip_ja(s, limit=120):
    out = ''
    for sent in re.findall(r'[^。]+。?', s):
        if len(out) + len(sent) > limit:
            break
        out += sent
    if not out:
        out = s[:limit - 1].rstrip('、') + '…'
    return out


def clip_en(s, limit=150):
    m = re.match(r'(.+?\.)(\s|$)', s)
    first = m.group(1) if m else s
    if len(first) <= limit:
        return first
    cut = first[:limit].rsplit(' ', 1)[0].rstrip(',;:')
    return cut + '…'


def img_size(path):
    try:
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def content_images(s):
    return [i for i in re.findall(r'<img[^>]*?src="(assets/img/[^"]+)"', s) if i not in (LOGO, FOOTER)]


def body_paras(s):
    ja = re.search(r"<p style=\"margin:0;font-size:16px;line-height:2;font-family:'Noto Serif','Noto Serif JP',serif\">(.*?)</p>", s, re.S)
    en = re.search(r'<p style="margin:2[48]px 0 0;font-size:14px;line-height:1\.9;color:#5E5E5E">(.*?)</p>', s, re.S)
    return (text(ja.group(1)) if ja else ''), (text(en.group(1)) if en else '')


def detail_meta(f, s):
    h1 = text(re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S).group(1))
    ja, en = body_paras(s)
    if f.startswith('project'):
        en_title = re.search(r'</h1>.*?<p style="margin:6px 0 0;font-size:14px;line-height:1\.6;color:#5E5E5E">(.*?)</p>', s, re.S)
        en_title = text(en_title.group(1)) if en_title else ''
        title = f'{h1} {en_title} | {SITE_JA}' if en_title and en_title.lower() != h1.lower() else f'{h1} | {SITE_JA}'
    else:
        title = f'{h1} | {SITE_JA}'
    desc = clip_ja(ja)
    if en:
        desc += ' ' + clip_en(en)
    date = re.search(r'letter-spacing:0\.06em;color:#5E5E5E">(\d{4}\.\d{2}\.\d{2})</span>', s)
    return title, desc, h1, (date.group(1).replace('.', '-') if date else None)


def build(f, s):
    url = BASE if f == 'index.html' else BASE + f
    imgs = content_images(s)
    img = imgs[0] if imgs else DEFAULT_IMG
    if f in MAIN:
        title, desc = MAIN[f]
        h1, date = None, None
    else:
        title, desc, h1, date = detail_meta(f, s)
    is_article = f.startswith('activity-')
    size = img_size(img)

    page = {'@type': 'WebPage', '@id': url + '#webpage', 'url': url, 'name': title,
            'description': desc, 'inLanguage': ['ja', 'en'], 'isPartOf': {'@id': SITE_ID},
            'about': {'@id': ORG_ID}, 'primaryImageOfPage': {'@type': 'ImageObject', 'url': BASE + img}}
    graph = [ORG, WEBSITE, page] if f == 'index.html' else [ORG, page]
    if is_article:
        art = {'@type': 'Article', '@id': url + '#article', 'headline': h1, 'description': desc,
               'image': [BASE + img], 'inLanguage': ['ja', 'en'], 'mainEntityOfPage': {'@id': url + '#webpage'},
               'author': {'@id': ORG_ID}, 'publisher': {'@id': ORG_ID}}
        if date:
            art['datePublished'] = date
        graph.append(art)
    ld = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False, separators=(',', ':'))
    ld = ld.replace('</', '<\\/')

    e = lambda v: html.escape(v, quote=True)
    lines = [
        '<!-- SEO:BEGIN -->',
        f'<link rel="canonical" href="{url}">',
        f'<link rel="alternate" hreflang="ja" href="{url}">',
        f'<link rel="alternate" hreflang="en" href="{url}">',
        f'<link rel="alternate" hreflang="x-default" href="{url}">',
        '<meta name="robots" content="index, follow, max-image-preview:large">',
        f'<meta property="og:type" content="{"article" if is_article else "website"}">',
        f'<meta property="og:site_name" content="{e(SITE_JA + " | " + SITE_EN)}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{BASE + img}">',
    ]
    if size:
        lines += [f'<meta property="og:image:width" content="{size[0]}">', f'<meta property="og:image:height" content="{size[1]}">']
    lines += [
        '<meta property="og:locale" content="ja_JP">',
        '<meta property="og:locale:alternate" content="en_US">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:description" content="{e(desc)}">',
        f'<meta name="twitter:image" content="{BASE + img}">',
    ]
    if is_article and date:
        lines.append(f'<meta property="article:published_time" content="{date}">')
    if f == 'index.html':
        lines.append('<!-- Google Search Console: paste the <meta name="google-site-verification" ...> tag on the next line -->')
    lines += [f'<script type="application/ld+json">{ld}</script>', '<!-- SEO:END -->']
    return title, desc, '\n'.join(lines)


def main():
    for f in sorted(glob.glob('*.html')):
        if f == '404.html':
            continue
        s = open(f, encoding='utf-8').read()
        s = re.sub(r'\n?<!-- SEO:BEGIN.*?<!-- SEO:END -->', '', s, flags=re.S)
        title, desc, block = build(f, s)
        s, n1 = re.subn(r'<title>.*?</title>', lambda m: f'<title>{html.escape(title, quote=False)}</title>', s, count=1, flags=re.S)
        s, n2 = re.subn(r'<meta name="description" content="[^"]*">',
                        lambda m: f'<meta name="description" content="{html.escape(desc, quote=True)}">\n{block}', s, count=1)
        assert n1 == 1 and n2 == 1, f
        open(f, 'w', encoding='utf-8').write(s)
        print(f'{f}\n  T: {title}\n  D: {desc}')

    # sitemap.xml
    order = ['index.html', 'projects.html', 'activities.html', 'publications.html', 'members.html', 'about.html', 'contact.html']
    pages = order + sorted([f for f in glob.glob('*.html') if f not in order and f != '404.html'],
                           key=lambda x: (not x.startswith('activity-'), int(re.sub(r'\D', '', x) or 0), x))
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for f in pages:
        lm = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', f], capture_output=True, text=True).stdout.strip()
        url = BASE if f == 'index.html' else BASE + f
        out.append(f'  <url><loc>{url}</loc>' + (f'<lastmod>{lm}</lastmod>' if lm else '') + '</url>')
    out.append('</urlset>')
    open('sitemap.xml', 'w', encoding='utf-8').write('\n'.join(out) + '\n')

    open('robots.txt', 'w', encoding='utf-8').write(
        'User-agent: *\nAllow: /\n\nSitemap: ' + BASE + 'sitemap.xml\n')


if __name__ == '__main__':
    main()
