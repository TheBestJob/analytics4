#!/usr/bin/env python3
"""Analytics4 blog CMS: recover legacy articles into Markdown, then publish CMS posts.

bootstrap: imports available article HTML into content/posts/<language>/*.md.
           Never overwrites existing Markdown. Does not change the public site.
build:     publishes only published CMS Markdown posts. Run after reviewing bootstrap.
"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import markdown
import yaml
from bs4 import BeautifulSoup
from markdownify import markdownify as to_md

import migrate_blog as legacy

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / 'content'
POSTS = CONTENT / 'posts'
LANGS = ('it', 'en', 'pl')
STATE = CONTENT / 'cms_generated_paths.json'


def read_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, UnicodeError) as exc:
        print(f'WARNING: Cannot parse {path.relative_to(ROOT)}: {exc}')
        return default


def clean_date(value):
    value = str(value or '')
    return value[:10] if re.match(r'^\d{4}-\d{2}-\d{2}', value) else '2026-01-01'


def image_path(value):
    value = str(value or '')
    if value.startswith('/analytics4/assets/blog/'):
        return value.removeprefix('/analytics4/')
    if value.startswith('/assets/blog/'):
        return value.lstrip('/')
    return value


def safe_slug(value):
    return bool(re.fullmatch(r'[A-Za-z0-9_-]+', str(value or '')))


def get_source_records():
    """Use JSON metadata only to locate actual HTML; do not trust its language labels."""
    grouped = read_json(CONTENT / 'blog_languages.json', {})
    records = {lang: {} for lang in LANGS}
    for lang in LANGS:
        for item in grouped.get(lang, []) if isinstance(grouped, dict) else []:
            if isinstance(item, dict) and safe_slug(item.get('slug')):
                records[lang][item['slug']] = item
        cards = read_json(CONTENT / f'blog_cards_{lang}.json', [])
        if isinstance(cards, list):
            for item in cards:
                if isinstance(item, dict) and safe_slug(item.get('slug')):
                    # Prefer full original source, but use cards to recover missing entries.
                    records[lang].setdefault(item['slug'], item)
    # Italian compatibility feed (older imports may have no per-language cards).
    cards = read_json(CONTENT / 'blog_cards.json', [])
    if isinstance(cards, list):
        for item in cards:
            if isinstance(item, dict) and safe_slug(item.get('slug')):
                records['it'].setdefault(item['slug'], item)
    # Recover directly from published HTML when JSON feeds are empty or incomplete.
    # Archives are excluded: only Blog/<slug>/index.html (IT) and
    # Blog/<lang>/<slug>/index.html (EN/PL) are article candidates.
    for lang in LANGS:
        paths = ((ROOT / 'Blog').glob('*/index.html') if lang == 'it'
                 else (ROOT / 'Blog' / lang).glob('*/index.html'))
        for page in paths:
            slug = page.parent.name
            if not safe_slug(slug) or slug in LANGS:
                continue
            try:
                soup = BeautifulSoup(page.read_text(encoding='utf-8', errors='replace'), 'html.parser')
                article = find_article_content(soup)
                if article is None:
                    continue
                h1 = article.find('h1') or soup.find('h1')
                og = soup.find('meta', attrs={'property': 'og:title'})
                title = (h1.get_text(' ', strip=True) if h1 else
                         (og.get('content', '') if og else slug.replace('-', ' ')))
                desc = soup.find('meta', attrs={'name': 'description'})
                image = soup.find('meta', attrs={'property': 'og:image'})
                cover = image.get('content', '') if image else ''
                if not cover:
                    first = article.find('img')
                    cover = first.get('src', '') if first else ''
                published = soup.find('meta', attrs={'property': 'article:published_time'})
                records[lang].setdefault(slug, {})
                records[lang][slug].update({
                    'slug': slug,
                    'title': title,
                    'description': desc.get('content', '') if desc else '',
                    'date': published.get('content', '') if published else records[lang][slug].get('date', ''),
                    'image': cover,
                    'html': str(article),
                })
            except OSError as exc:
                print(f'WARNING: Cannot read {page.relative_to(ROOT)}: {exc}')
    return records


def find_article_content(soup):
    return soup.find('article')


def normalise_asset(value):
    """Return a repository-relative assets/blog/... path when possible."""
    value = str(value or '')
    match = re.search(r'(?:^|/)(assets/blog/[^?#]+)', unquote(urlparse(value).path))
    return match.group(1) if match else image_path(value)


def bootstrap():
    sources = get_source_records()
    total = 0
    for lang in LANGS:
        folder = POSTS / lang
        folder.mkdir(parents=True, exist_ok=True)
        for slug, source in sorted(sources[lang].items()):
            target = folder / f'{slug}.md'
            html = source.get('html')
            if target.exists() or not html:
                continue
            soup = BeautifulSoup(html, 'html.parser')
            body = soup.find('article') or soup
            for h1 in body.find_all('h1'):
                h1.decompose()
            cover = normalise_asset(source.get('image'))
            first = body.find('img')
            if first is not None and not cover:
                cover = normalise_asset(first.get('src'))
            if first is not None and normalise_asset(first.get('src')) == cover:
                first.decompose()
            for img in body.select('img[src]'):
                src = normalise_asset(img['src'])
                if src.startswith('assets/blog/'):
                    img['src'] = '/analytics4/' + src
            text = to_md(str(body), heading_style='ATX').strip()
            front = {
                'title': source.get('title') or slug.replace('-', ' '),
                'description': source.get('description', ''),
                'date': clean_date(source.get('date')),
                'image': '/analytics4/' + cover if cover.startswith('assets/blog/') else cover,
                'published': True,
            }
            target.write_text(
                '---\n' + yaml.safe_dump(front, allow_unicode=True, sort_keys=False) + '---\n\n' + text + '\n',
                encoding='utf-8')
            total += 1
    print(f'Imported {total} existing article versions. Existing CMS files preserved.')


# Polish public URLs often use translated slugs. Keep CMS filenames stable.
PL_PUBLIC_SLUGS = {
    'budget-google-ads-ecommerce-quanto-serve': 'budget-google-ads-ecommerce-ile-potrzeba',
    'checkout-e-commerce': 'kasa-e-commerce',
    'gestione-google-maps-case-study-risultati': 'google-maps-case-study-wyniki',
    'lead-gen-vincente': 'lead-gen-zwycieski',
    'lead-generation-b2b-salute-benessere-google-ads': 'lead-generation-b2b-zdrowie-wellness-google-ads',
    'offerta-promo-google-ads': 'oferta-promo-google-ads',
    'ristrutturazione-google-ads-roas-feed-ai': 'restrukturyzacja-google-ads-roas-feed-ai',
}


def article_rel(lang, slug):
    return f'Blog/{slug}/index.html' if lang == 'it' else f'Blog/{lang}/{slug}/index.html'


def fallback_description(text, limit=160):
    clean = re.sub(r'\s+', ' ', str(text or '')).strip()
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(' ', 1)[0].rstrip('.,;:')
    return (cut or clean[:limit]) + '…'


def existing_html_meta(rel):
    path = ROOT / rel
    if not path.exists():
        return {}
    soup = BeautifulSoup(path.read_text(encoding='utf-8', errors='replace'), 'html.parser')
    desc = soup.find('meta', attrs={'name': 'description'})
    title = soup.title.get_text(' ', strip=True) if soup.title else ''
    if title.endswith(' | Analytics4'):
        title = title[: -len(' | Analytics4')]
    elif title.endswith(' | Analytics 4'):
        title = title[: -len(' | Analytics 4')]
    published = soup.find('meta', attrs={'property': 'article:published_time'})
    return {
        'description': desc.get('content', '').strip() if desc else '',
        'seo_title': title,
        'date': published.get('content', '') if published else '',
        'html': path.read_text(encoding='utf-8', errors='replace'),
    }


def is_redirect_html(text):
    low = (text or '').lower()
    if 'http-equiv="refresh"' in low or "http-equiv='refresh'" in low:
        return True
    return '<title>redirect' in low or '<title>przekierowanie' in low


def looks_hand_tuned(text):
    low = text or ''
    return (
        'class="faq"' in low
        or "class='faq'" in low
        or 'class="summary"' in low
        or "class='summary'" in low
        or 'FAQPage' in low
        or 'site-header.css' in low
    )


def sitemap_protected_paths():
    sitemap = ROOT / 'sitemap.xml'
    protected = set()
    if not sitemap.exists():
        return protected
    for loc in re.findall(r'<loc>(https://analytics4\.online/[^<]+)</loc>', sitemap.read_text(encoding='utf-8')):
        path = loc.replace('https://analytics4.online', '').strip('/')
        if not path:
            continue
        protected.add(path + '/index.html')
    return protected


def parse_post(path, lang):
    raw = path.read_text(encoding='utf-8')
    parts = raw.split('---', 2) if raw.startswith('---') else []
    if len(parts) < 3:
        raise ValueError(f'Missing frontmatter: {path}')
    meta = yaml.safe_load(parts[1]) or {}
    if not isinstance(meta, dict):
        raise ValueError(f'Invalid frontmatter: {path}')
    file_slug = path.stem
    if not safe_slug(file_slug):
        raise ValueError(f'Invalid article filename: {path.name}')
    slug = str(meta.get('slug') or '').strip() or file_slug
    if lang == 'pl' and slug == file_slug:
        slug = PL_PUBLIC_SLUGS.get(file_slug, file_slug)
    if not safe_slug(slug):
        raise ValueError(f'Invalid public slug for {path.name}: {slug}')
    translation_key = str(meta.get('translation_key') or file_slug).strip() or file_slug
    body = markdown.markdown(parts[2].strip(), extensions=['extra', 'sane_lists'])
    soup = BeautifulSoup(body, 'html.parser')
    for img in soup.select('img[src]'):
        img['src'] = normalise_asset(img['src'])
    html_body = str(soup)
    description = str(meta.get('description') or '').strip()
    if not description:
        description = fallback_description(soup.get_text(' ', strip=True))
    rel = article_rel(lang, slug)
    existing = existing_html_meta(rel)
    if not str(meta.get('description') or '').strip() and existing.get('description'):
        description = existing['description']
    preserve = meta.get('preserve_html', meta.get('hand_tuned', False)) is True
    if existing.get('html') and looks_hand_tuned(existing['html']):
        preserve = True
    return {
        'slug': slug,
        'file_slug': file_slug,
        'translation_key': translation_key,
        'title': str(meta.get('title') or slug.replace('-', ' ')),
        'seo_title': str(meta.get('seo_title') or existing.get('seo_title') or meta.get('title') or slug.replace('-', ' ')),
        'description': description,
        'date': clean_date(meta.get('date') or existing.get('date')),
        'image': normalise_asset(meta.get('image')),
        'html': html_body,
        'language': lang,
        'published': meta.get('published', True) is not False,
        'preserve_html': preserve,
        'source': str(path.relative_to(ROOT)),
    }


def write_json(path, data):
    legacy.write(path, json.dumps(data, ensure_ascii=False, indent=2))


def ensure_page_seo(rel, post, lang, translated):
    path = ROOT / rel
    html = path.read_text(encoding='utf-8', errors='replace')
    soup = BeautifulSoup(html, 'html.parser')
    canonical = legacy.absolute_url(legacy.public_article_path(lang, post['slug']))
    urls = legacy.translation_urls(translated)
    urls.setdefault(lang, canonical)
    if soup.html and not soup.html.get('lang'):
        soup.html['lang'] = lang
    head = soup.head
    if head is None:
        return html

    def upsert_meta(attrs, content):
        tag = soup.find('meta', attrs=attrs)
        if tag is None:
            tag = soup.new_tag('meta')
            for key, value in attrs.items():
                tag[key] = value
            head.append(tag)
        tag['content'] = content

    def upsert_link(rel_value, href, hreflang=None):
        found = None
        for tag in soup.find_all('link'):
            rels = tag.get('rel') or []
            if isinstance(rels, str):
                rels = [rels]
            if rel_value in rels and (hreflang is None or tag.get('hreflang') == hreflang):
                found = tag
                break
        if found is None:
            found = soup.new_tag('link')
            found['rel'] = rel_value
            if hreflang:
                found['hreflang'] = hreflang
            head.append(found)
        found['href'] = href

    existing_desc = soup.find('meta', attrs={'name': 'description'})
    if post.get('description') and not (existing_desc and (existing_desc.get('content') or '').strip()):
        upsert_meta({'name': 'description'}, post['description'])
    upsert_link('canonical', canonical)
    for code in ('pl', 'it', 'en'):
        href = urls.get(code)
        existing = soup.find('link', attrs={'rel': 'alternate', 'hreflang': code})
        if href:
            upsert_link('alternate', href, code)
        elif existing:
            existing.decompose()
    default = urls.get('pl') or canonical
    upsert_link('alternate', default, 'x-default')
    # Never leave a /pl/ hreflang or canonical target.
    for tag in soup.find_all('link'):
        href = tag.get('href') or ''
        if 'analytics4.online/pl/' in href or href.rstrip('/').endswith('/pl'):
            tag['href'] = href.replace('https://analytics4.online/pl/', 'https://analytics4.online/')
    if not soup.find('script', attrs={'type': 'application/ld+json'}):
        script = soup.new_tag('script')
        script['type'] = 'application/ld+json'
        script.string = legacy.article_json_ld(post, lang, canonical)
        head.append(script)
    else:
        for script in soup.find_all('script', attrs={'type': 'application/ld+json'}):
            raw = script.string or script.get_text() or ''
            if 'http://analytics4.online' in raw:
                script.string = raw.replace('http://analytics4.online', 'https://analytics4.online')
    return str(soup)


def seo_complete(html, lang, slug):
    soup = BeautifulSoup(html or '', 'html.parser')
    canonical = legacy.absolute_url(legacy.public_article_path(lang, slug))
    canon = soup.find('link', rel='canonical')
    desc = soup.find('meta', attrs={'name': 'description'})
    langs = {tag.get('hreflang') for tag in soup.find_all('link', rel='alternate') if tag.get('hreflang')}
    return (
        bool(canon and canon.get('href') == canonical)
        and bool(desc and (desc.get('content') or '').strip())
        and bool(soup.find('script', attrs={'type': 'application/ld+json'}))
        and 'x-default' in langs
        and lang in langs
    )


def write_article(post, lang, translated, outputs):
    rel = article_rel(lang, post['slug'])
    target = ROOT / rel
    existing = target.read_text(encoding='utf-8', errors='replace') if target.exists() else ''
    if existing and is_redirect_html(existing) and not post.get('preserve_html'):
        # Keep legacy redirect stubs instead of replacing them with a thin CMS article.
        outputs.add(rel)
        return
    if post.get('preserve_html') and existing and not is_redirect_html(existing):
        if not seo_complete(existing, lang, post['slug']):
            legacy.write(rel, ensure_page_seo(rel, post, lang, translated))
    else:
        legacy.write(rel, legacy.article_html(post, lang, translated))
    outputs.add(rel)


def write_archive(lang, posts, outputs):
    rel = f'Blog/{lang}/index.html'
    target = ROOT / rel
    existing = target.read_text(encoding='utf-8', errors='replace') if target.exists() else ''
    if existing and 'rel="canonical"' in existing and 'hreflang=' in existing:
        outputs.add(rel)
        return
    legacy.write(rel, legacy.archive(posts, lang, 2))
    outputs.add(rel)


def build():
    feeds = {lang: [] for lang in LANGS}
    for lang in LANGS:
        for path in sorted((POSTS / lang).glob('*.md')):
            post = parse_post(path, lang)
            if post['published']:
                feeds[lang].append(post)
        feeds[lang].sort(key=lambda p: p['date'], reverse=True)
    versions = {}
    for lang, posts in feeds.items():
        for post in posts:
            versions.setdefault(post['translation_key'], {})[lang] = post

    outputs = set()
    for _key, langs in versions.items():
        for lang, post in langs.items():
            write_article(post, lang, langs, outputs)
    for lang, posts in feeds.items():
        write_archive(lang, posts, outputs)

    old = read_json(STATE, [])
    old = old if isinstance(old, list) else []
    root_archive = ROOT / 'Blog' / 'index.html'
    if not root_archive.exists() or 'Blog/index.html' in old:
        legacy.write('Blog/index.html', legacy.archive(feeds['pl'] or feeds['it'], 'pl', 1))
        outputs.add('Blog/index.html')

    cards = {
        lang: [{
            'slug': p['slug'], 'title': p['title'], 'description': p['description'],
            'date': p['date'], 'image': p['image'], 'language': lang,
            'url': (f'Blog/{p["slug"]}/' if lang == 'it' else f'Blog/{lang}/{p["slug"]}/'),
        } for p in posts]
        for lang, posts in feeds.items()
    }
    for lang in LANGS:
        write_json(f'content/blog_cards_{lang}.json', cards[lang])
    write_json('content/blog_cards.json', cards['it'])
    write_json('content/blog_cards_multilingual.json', cards)
    write_json('content/blog_languages.json', {
        lang: [{k: v for k, v in p.items() if k not in ('published', 'preserve_html')} for p in posts]
        for lang, posts in feeds.items()})
    write_json('content/blog_manifest.json', {
        'posts': [{k: v for k, v in p.items() if k not in ('published', 'preserve_html')} for p in feeds['it']],
        'exported': len(feeds['it']),
        'discovered': sum(len(p) for p in feeds.values()),
        'failed_articles': 0,
    })

    protected = sitemap_protected_paths()
    for rel in old:
        target = (ROOT / str(rel)).resolve()
        if rel in outputs or rel in protected:
            continue
        if not (target.is_relative_to((ROOT / 'Blog').resolve()) and target.is_file()):
            continue
        existing = target.read_text(encoding='utf-8', errors='replace')
        if is_redirect_html(existing) or looks_hand_tuned(existing):
            continue
        target.unlink()
        if target.parent != (ROOT / 'Blog').resolve() and not any(target.parent.iterdir()):
            target.parent.rmdir()
    write_json('content/cms_generated_paths.json', sorted(outputs))

    print('Published article counts:')
    for lang in LANGS:
        print(f'  {lang}: {len(feeds[lang])}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('bootstrap', 'build'))
    args = parser.parse_args()
    {'bootstrap': bootstrap, 'build': build}[args.command]()


if __name__ == '__main__':
    main()
