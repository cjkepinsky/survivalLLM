#!/usr/bin/env python3
"""SurvivalLLM PDF downloader v2.1. Python 3.9+, standard library only."""
import argparse
import csv
import hashlib
import re
import sys
import time
import zipfile
import shutil
from collections import deque
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, unquote, quote, urldefrag
from urllib.request import Request, urlopen

ATL = 'https://iffybooks.net/wp-content/uploads/Appropriate_Technology_Library/'
CIRCUITS = 'https://www.ibiblio.org/kuphaldt/electricCircuits/'
UNDP = 'https://www.undp.org/uzbekistan/publications/alternative-made-yourself-or-how-construct-energy-efficient-technologies'
CP = 'https://czystepowietrze.gov.pl/do-pobrania/poradniki-dla-beneficjenta/podrecznik-nowego-programu-czyste-powietrze-obowiazujacego-od-31-marca-2025-r/czesc-2'
RCB = 'https://www.gov.pl/web/rcb/poradnik-na-czas-kryzysu-i-wojny2'
DIRECT = [
 ('00_General', 'Village Technology Handbook', 'https://api.echocommunity.org/pdf/en/80cc041a-13cd-4406-85c6-4c459b5e20ab/village-technology-handbook.pdf'),
 ('00_General', 'A Handbook of Small-scale Energy Technologies', 'https://practicalactionpublishing.com/book/990/download?type=download'),
 ('01_Construction', 'Rural Structures in the Tropics - FAO', 'https://www.fao.org/4/i2433e/i2433e.pdf'),
 ('03_Thermal_Insulation', 'Keeping the Heat In', 'https://natural-resources.canada.ca/sites/www.nrcan.gc.ca/files/canmetenergy/pdf/housing/KeepingtheHeatIn.pdf'),
 ('01_Construction', 'Handbook for Rural Masons', 'https://webapps.ilo.org/dyn/asist/docs/F836447437/RuralMasonsHandbookA5.pdf'),
 ('02_Home_Repair', 'Make Yourself at Home', 'https://www.rchfh.org/wp-content/uploads/2021/01/make-yourself-at-home-diy-guide-070618.pdf'),
 ('02_Home_Repair', 'Repairing Your Flooded Home', 'https://asfpm-library.s3-us-west-2.amazonaws.com/General/FEMA_Repairing_Your_Flooded_Home_P234_2010.pdf'),
 ('08_Energy_Storage', 'Wiring Unlimited - Victron', 'https://www.victronenergy.com/upload/documents/The_Wiring_Unlimited_book/43562-Wiring_Unlimited-pdf-en.pdf'),
 ('06_Power_Generation', 'Off-Grid PV Power System Design Guidelines', 'https://www.gsesinternational.com/wp-content/uploads/2021/04/Off-Grid-Design-Guidelines-V3.1-July-2019.pdf'),
 ('06_Power_Generation', 'Off-Grid PV System Installation Guidelines', 'https://www.gsesinternational.com/wp-content/uploads/2021/04/Off-Grid-Install-Guidelines_V3.1-July-2019_compressed.pdf'),
 ('06_Power_Generation', 'PMG Construction Manual', 'https://scoraigwind.com/pmgbooklet/itpmg.pdf'),
]
PAGES = [
 ('05_Fuel_Production', 'Alternative Made by Yourself - RU', UNDP, r'Russian pdf|русск'),
 ('03_Thermal_Insulation', 'Czyste Powietrze - czesc II - PL', CP, r'drukarka biurowa'),
 ('13_Crisis_Preparedness', 'Badz gotowy - RCB - PL', RCB, r'Poradnik\s*[–-]\s*Bądź gotowy'),
]
VOLUMES = [('DC','DC','I - DC'), ('AC','AC','II - AC'), ('Semi','SEMI','III - Semiconductors'), ('Digital','DIGI','IV - Digital'), ('Ref','REF','V - Reference'), ('Exper','EXP','VI - Experiments')]
SELECTED = {
 'MF04-80':'10_Workshop', 'MF04-85':'10_Workshop', 'MF04-90':'07_Electronics', 'MF04-98':'10_Workshop', 'MF04-128':'10_Workshop',
 'MF19-424':'06_Power_Generation', 'MF21-495':'06_Power_Generation', 'MF22-510':'06_Power_Generation', 'MF22-541':'06_Power_Generation',
 'MF23-559':'04_Heating', 'MF23-564':'12_Passive_Technologies',
 'MF25-597':'01_Construction', 'MF25-613':'01_Construction', 'MF25-615':'01_Construction', 'MF25-624':'01_Construction', 'MF25-628':'01_Construction', 'MF25-651':'01_Construction', 'MF25-663':'01_Construction', 'MF25-672':'01_Construction', 'MF25-673':'01_Construction', 'MF26-672':'10_Workshop',
}

# All 59 distinct URLs from the supplied source list (tracking parameters removed).
ADDITIONAL = [('13_Crisis_Preparedness', 'The Last Light Survival Guide – komplet', 'https://www.bunkerbot.co.uk/download.html', 'zip'),
 ('13_Crisis_Preparedness', 'The Last Light – wszystkie podręczniki', 'https://www.bunkerbot.co.uk/pdfs/index.html', 'library'),
 ('13_Crisis_Preparedness', 'Poradnik bezpieczeństwa – RCB', 'https://www.gov.pl/attachment/7e0e1e44-4599-429d-8282-c6d42fba6e95', 'direct'),
 ('13_Crisis_Preparedness', 'Sphere Handbook – standardy pomocy humanitarnej', 'https://spherestandards.org/handbook/editions/', 'library'),
 ('13_Crisis_Preparedness', 'Nie dla czadu – RCB', 'https://www.gov.pl/web/rcb/nie-dla-czadu2', 'page'),
 ('15_Medical',
  'IFRC International First Aid, Resuscitation and Education Guidelines',
  'https://www.ifrc.org/sites/default/files/2026-03/IFRC%20International%20First%20Aid%2C%20Resuscitation%20and%20Education%20Guidelines%202025.pdf',
  'direct'),
 ('15_Medical',
  'ERC – wytyczne pierwszej pomocy',
  'https://www.prc.krakow.pl/wp-content/uploads/2026/10/wytyczne-ERC-2025_pierwsza-pomoc_i_C.pdf',
  'direct'),
 ('15_Medical',
  'WHO/ICRC – Basic Emergency Care',
  'https://www.who.int/publications/i/item/basic-emergency-care-approach-to-the-acutely-ill-and-injured',
  'page'),
 ('15_Medical', 'MSF – Clinical Guidelines', 'https://medicalguidelines.msf.org/en/viewport/CG/english/clinical-guidelines-16686604.html', 'page'),
 ('15_Medical', 'MSF – Essential Drugs', 'https://medicalguidelines.msf.org/sites/default/files/pdf/guideline-339-en.pdf', 'direct'),
 ('15_Medical', 'Hesperian - Where There Is No Doctor / Dentist', 'https://languages.hesperian.org/pages/en/pdf.html', 'library'),
 ('15_Medical', 'OpenStax – Anatomy and Physiology 2e', 'https://openstax.org/details/books/anatomy-and-physiology-2e', 'page'),
 ('16_Agriculture', 'A Seed Saving Guide for Gardeners and Farmers', 'https://seedalliance.org/publications/seed-saving-guide/', 'page'),
 ('16_Agriculture',
  'Practical Guide for Drying and Storing Vegetable Seeds',
  'https://orgprints.org/id/eprint/52128/2/LiveSeeding_HandBook_SeedDryingAndStorage_050524_final-EN.pdf',
  'direct'),
 ('16_Agriculture', 'FAO – A Vegetable Garden for All', 'https://www.fao.org/family-farming/detail/en/c/273765/', 'page'),
 ('16_Agriculture', 'Uprawa warzyw w rolnictwie ekologicznym – MRiRW', 'https://www.gov.pl/web/rolnictwo/produkcja-warzywnicza', 'page'),
 ('16_Agriculture', 'Metodyki integrowanej produkcji roślin – PIORiN', 'https://www.gov.pl/web/piorin/metodyki-ip', 'library'),
 ('16_Agriculture', 'Metodyki produkcji ekologicznej – MRiRW', 'https://www.gov.pl/web/rolnictwo/metodyki-produkcji-ekologicznej', 'library'),
 ('17_Food_Preservation',
  'USDA – The Commercial Storage of Fruits, Vegetables, and Florist and Nursery Stocks',
  'https://www.ars.usda.gov/arsuserfiles/oc/np/commercialstorage/commercialstorage.pdf',
  'direct'),
 ('17_Food_Preservation',
  'Jak skutecznie zachować jakość owoców i warzyw – WODR',
  'https://wodr.poznan.pl/sir/publikacje-i-filmy/jak-skutecznie-zachowac-jakosc-owocow-i-warzyw-nowoczesne-podejscie-do-postepowania-pozbiorczego-i-przechowywania',
  'page'),
 ('17_Food_Preservation',
  'Innowacyjne metody przechowywania warzyw – CDR',
  'https://www.cdr.gov.pl/images/wydawnictwa/2015/2015-INNOWACYJNE-METODY-PRZECHOWYWANIA-WARZYW.pdf',
  'direct'),
 ('17_Food_Preservation',
  'Small-Scale Postharvest Handling Practices – UC Davis',
  'https://postharvest.ucdavis.edu/publication/small-scale-postharvest-handling-practices-manual-horticultural-crops-5th-edition',
  'page'),
 ('17_Food_Preservation', 'USDA Complete Guide to Home Canning', 'https://www.healthycanning.com/resources-for-home-canning/', 'library'),
 ('17_Food_Preservation',
  'Harvesting and Storing Home Garden Vegetables – University of Minnesota',
  'https://extension.umn.edu/garden-and-home/yard-and-garden/gardening-in-minnesota/harvesting-and-storing-home-garden-vegetables',
  'reference'),
 ('09_Water_Systems',
  'WHO – Water, Sanitation and Hygiene Emergency Preparedness, Ukraine',
  'https://iris.who.int/bitstream/handle/10665/381471/WHO-EURO-2025-11711-51483-78591-eng.pdf',
  'direct'),
 ('09_Water_Systems',
  'WHO – Technical Notes on WASH in Emergencies',
  'https://www.who.int/teams/environment-climate-change-and-health/water-sanitation-and-health/environmental-health-in-emergencies/technical-notes-on-wash-in-emergencies',
  'library'),
 ('09_Water_Systems', 'WHO – Health Aspects of Plumbing', 'https://www.who.int/publications/i/item/9241563184', 'page'),
 ('09_Water_Systems', 'ICIMOD – Technical Handbook on Solar Water Pumps', 'https://lib.icimod.org/records/f8n68-mak68', 'page'),
 ('09_Water_Systems',
  'CDC – Make Water Safe During an Emergency',
  'https://www.cdc.gov/water-emergency/media/pdfs/make-water-safe-during-emergency-p.pdf',
  'direct'),
 ('09_Water_Systems', 'Wody Polskie – Retencja przydomowa', 'https://www.gov.pl/web/wody-polskie/retencja-przydomowa', 'reference'),
 ('07_Electronics', 'I – Direct Current', 'https://ibiblio.org/kuphaldt/electricCircuits/DC/index.html', 'existing'),
 ('07_Electronics', 'II – Alternating Current', 'https://ibiblio.org/kuphaldt/electricCircuits/AC/index.html', 'existing'),
 ('07_Electronics', 'III – Semiconductors', 'https://ibiblio.org/kuphaldt/electricCircuits/Semi/index.html', 'existing'),
 ('07_Electronics', 'IV – Digital', 'https://ibiblio.org/kuphaldt/electricCircuits/Digital/index.html', 'existing'),
 ('07_Electronics', 'V – Reference', 'https://ibiblio.org/kuphaldt/electricCircuits/Ref/index.html', 'existing'),
 ('07_Electronics', 'VI – Experiments', 'https://ibiblio.org/kuphaldt/electricCircuits/Exper/index.html', 'existing'),
 ('07_Electronics', 'Strona główna autora', 'https://www.ibiblio.org/kuphaldt/electricCircuits/index.htm', 'reference'),
 ('07_Electronics', 'All About Circuits - I – Direct Current', 'https://www.allaboutcircuits.com/assets/pdf/direct-current.pdf', 'direct'),
 ('07_Electronics', 'All About Circuits - II – Alternating Current', 'https://www.allaboutcircuits.com/assets/pdf/alternating-current.pdf', 'direct'),
 ('07_Electronics', 'All About Circuits - III – Semiconductors', 'https://www.allaboutcircuits.com/assets/pdf/semiconductors.pdf', 'direct'),
 ('07_Electronics', 'All About Circuits - IV – Digital', 'https://www.allaboutcircuits.com/assets/pdf/digital.pdf', 'direct'),
 ('07_Electronics', 'All About Circuits - V – Reference', 'https://www.allaboutcircuits.com/assets/pdf/reference.pdf', 'direct'),
 ('07_Electronics', 'All About Circuits - VI – Experiments', 'https://www.allaboutcircuits.com/assets/pdf/experiments.pdf', 'direct'),
 ('07_Electronics', 'Wszystkie sześć tomów – GitHub', 'https://github.com/suddenven/all-about-circuits-textbook', 'reference'),
 ('07_Electronics', 'Victron Energy – Wiring Unlimited', 'https://www.victronenergy.pl/blog/2019/9/3/wiring-unlimited', 'page'),
 ('07_Electronics',
  'Victron Energy – dokumentacja techniczna',
  'https://www.victronenergy.com/support-and-downloads/technical-information',
  'library'),
 ('07_Electronics',
  'Practical Action – Technical Briefs',
  'https://www.stem.org.uk/resources/library/collection/372973/practical-action-technical-briefs',
  'library'),
 ('18_Science',
  'OpenStax – Fizyka dla szkół wyższych, tom I',
  'https://openstax.org/details/books/fizyka-dla-szk%C3%B3%C5%82-wy%C5%BCszych-tom-1',
  'page'),
 ('18_Science',
  'OpenStax – Fizyka dla szkół wyższych, tom II',
  'https://openstax.pl/wp-content/uploads/2023/09/Fizyka_dla_szkol_wyzszych_Tom_2_uUY52zU.pdf',
  'direct'),
 ('18_Science',
  'OpenStax – Fizyka dla szkół wyższych, tom III',
  'https://openstax.org/details/books/fizyka-dla-szk%C3%B3%C5%82-wy%C5%BCszych-tom-3',
  'page'),
 ('18_Science', 'OpenStax – Chemistry 2e', 'https://openstax.org/details/books/chemistry-2e', 'page'),
 ('18_Science', 'OpenStax – Biology 2e', 'https://openstax.org/details/books/biology-2e', 'page'),
 ('18_Science', 'OpenStax – Microbiology', 'https://openstax.org/details/books/microbiology', 'page'),
 ('18_Science', 'OpenStax Polska', 'https://openstax.pl/', 'reference'),
 ('18_Science', 'OpenStax Science Books', 'https://openstax.org/new-subjects/science-books', 'reference'),
 ('19_Nature',
  'Lasy Państwowe – Grzyby, które należy zbierać i jak zachować się podczas grzybobrania',
  'https://www.lasy.gov.pl/pl/informacje/infografiki/grzyby-ktore-nalezy-zbierac-i-jak-sie-zachowac-w-czasie-grzybobrania/grzyby.pdf/view',
  'page'),
 ('20_Offline_Libraries', 'Last Light – Expansion Library', 'https://www.bunkerbot.co.uk/expansion.html', 'reference'),
 ('20_Offline_Libraries', 'Kiwix – Wikipedia, WikiMed, iFixit, Wikibooks, Energypedia', 'https://library.kiwix.org/', 'reference'),
 ('20_Offline_Libraries', 'Emergency Knowledge Kit', 'https://github.com/trpsbill/emergency-kit', 'reference')]

# Five additional sources supplied in the follow-up. Page fragments are
# removed by clean_url() when requesting the complete PDF.
LATEST = [
    ('08_Energy_Storage', 'University of Washington - Aluminum-air battery', 'https://cei.washington.edu/wp-content/uploads/2015/02/Aluminum-air-batteryv1.pdf', 'direct'),
    ('08_Energy_Storage', 'Chemistry Shorts - Building Batteries', 'https://chemistryshorts.org/wp-content/uploads/2025/02/EtS-Lesson-Plan.pdf', 'direct'),
    ('08_Energy_Storage', 'Supercharged Science - Electricity Student - Air Battery', 'https://www.superchargedscience.com/documents/Electricity-Student.pdf#page=98', 'direct'),
    ('07_Electronics', 'ION Light - Product Instruction Manual', 'https://cdn.shopify.com/s/files/1/0649/9624/5587/files/new_IM.pdf', 'direct'),
    ('13_Crisis_Preparedness', 'Polski Poradnik bezpieczenstwa - PUP Radom', 'https://psz.praca.gov.pl/documents/d/powiatowy-urzad-pracy-w-radomiu/poradnik-bezpieczenstwa-pl#page=33', 'direct'),
]
ADDITIONAL += LATEST

class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.href = None
        self.label = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a':
            self.href = attrs.get('href')
            self.label = [attrs.get('title') or '', attrs.get('aria-label') or '']
        elif tag in ('iframe', 'embed', 'object'):
            href = attrs.get('src') or attrs.get('data')
            if href:
                self.links.append((href, attrs.get('title') or ''))
        elif tag == 'img' and self.href:
            self.label.append(attrs.get('alt') or '')
    def handle_data(self, data):
        if self.href:
            self.label.append(data)
    def handle_endtag(self, tag):
        if tag == 'a' and self.href:
            self.links.append((self.href, ' '.join(self.label)))
            self.href = None

def clean_url(url):
    url = urldefrag(url)[0]
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.netloc:
        raise ValueError('Not an HTTP(S) URL')
    return parts._replace(path=quote(parts.path, safe="/%:@!$&'()*+,;=-._~")).geturl()

def request(url):
    return urlopen(Request(clean_url(url), headers={'User-Agent':'SurvivalLLM-PDF-Downloader/1.0', 'Accept-Encoding':'identity'}), timeout=90)

def read_links(url):
    with request(url) as res:
        parser = Links()
        raw = res.read(8 * 1024 * 1024)
        if b'%PDF-' in raw[:1024]:
            return [(res.geturl(), 'Direct PDF')]
        html = raw.decode(res.headers.get_content_charset() or 'utf-8', errors='replace')
        parser.feed(html)
        # Publisher sites sometimes expose downloads in embedded JSON instead of anchors.
        if 'openstax.org' in urlsplit(url).netloc:
            for match in re.findall(r'https?://[^\s\"<>]+?\.pdf(?:\?[^\s\"<>]*)?', html.replace(r'\/', '/'), re.I):
                parser.links.append((match, 'PDF download'))
        result = []
        for href, label in parser.links:
            try:
                result.append((clean_url(urljoin(res.geturl(), href)), label))
            except ValueError:
                pass
        return result

def filename(url):
    return unquote(urlsplit(url).path.rsplit('/',1)[-1])

def safe_name(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .')[:180]

def pdf_ok(path):
    try:
        with path.open('rb') as f:
            if b'%PDF-' not in f.read(1024):
                return False
            f.seek(max(0, path.stat().st_size - 65536))
            return b'%%EOF' in f.read()
    except OSError:
        return False

def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def fetch_pdf(url, dest, attempts):
    if pdf_ok(dest):
        return 'SKIP', url
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.pdf.part')
    for i in range(attempts):
        try:
            with request(url) as res, tmp.open('wb') as out:
                first = res.read(1024)
                if b'%PDF-' not in first:
                    raise ValueError('Response is not a PDF (HTML/login/error page?)')
                out.write(first)
                total = len(first)
                for chunk in iter(lambda: res.read(256 * 1024), b''):
                    out.write(chunk)
                    total += len(chunk)
                length = res.headers.get('Content-Length')
                if length and total != int(length):
                    raise IOError(f'Incomplete transfer: {total}/{length} bytes')
                actual_url = res.geturl()
            if not pdf_ok(tmp):
                raise ValueError('PDF end marker missing')
            tmp.replace(dest)
            return 'OK', actual_url
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            if i + 1 == attempts:
                raise
            time.sleep(2 ** i)

def discover_original(args):
    jobs = [(cat, title, url, '') for cat,title,url in DIRECT]
    if args.original_only: jobs.append(('13_Crisis_Preparedness','Poradnik bezpieczenstwa 2025 - PL','https://www.gov.pl/attachment/7e0e1e44-4599-429d-8282-c6d42fba6e95',''))
    cache = {}
    def links(page):
        if page not in cache:
            cache[page] = read_links(page)
        return cache[page]
    for cat,title,page,pattern in PAGES:
        try:
            url = next(url for url,label in links(page) if re.search(pattern,label,re.I))
            jobs.append((cat,title,url,''))
        except Exception as e:
            jobs.append((cat,title,page,f'Link discovery: {e!r}'))
    for directory, stem, title in VOLUMES:
        page = urljoin(CIRCUITS, directory + '/')
        fallback = urljoin(page, stem + '.pdf')
        try:
            candidates = [u for u,l in links(page) if filename(u).lower().endswith('.pdf')]
            url = next((u for u in candidates if filename(u).lower() == stem.lower()+'.pdf'), fallback)
        except Exception:
            url = fallback
        jobs.append(('07_Electronics','Lessons in Electric Circuits - '+title,url,''))
    # Use the actual directory links, not guessed filenames.
    found = set()
    try:
        seen = set()
        for url,label in links(ATL):
            name = filename(url)
            if not name.lower().endswith('.pdf') or url in seen:
                continue
            if not url.startswith(ATL):
                continue
            seen.add(url)
            match = re.match(r'MF\d+-\d+(?=\s|_|\.|$)',name)
            code = match.group(0) if match else ''
            if code in SELECTED:
                found.add(code)
                jobs.append((SELECTED[code],name[:-4],url,''))
            elif args.full_atl:
                jobs.append(('14_ATL_Additional',name[:-4],url,''))
        for code in sorted(set(SELECTED)-found):
            jobs.append((SELECTED[code],code,ATL,'Selected document not found in directory'))
    except Exception as e:
        for code,cat in SELECTED.items():
            jobs.append((cat,code,ATL,f'ATL directory unavailable: {e!r}'))
    return jobs


def pdf_candidate(url, label=''):
    path = unquote(urlsplit(url).path).lower()
    return (re.search(r'\.pdf(?:/view)?$', path) is not None
            or '/attachment/' in path or '/bitstream/' in path
            or '/bitstreams/' in path or '/server/api/core/bitstreams/' in path
            or label == 'Direct PDF'
            or bool(re.search(r'\bpdf\b', label, re.I) and re.search(r'download|/files/|/view|/content', path)))


def same_site(a, b):
    return (urlsplit(a).hostname or '').removeprefix('www.') == (urlsplit(b).hostname or '').removeprefix('www.')


def book_matches(title, url, label):
    words = set(re.findall(r'[\w]+', title.lower())) - {'the','a','and','for','of','pdf','openstax','who','msf','en','pl','do','i','w','na','–'}
    text = unquote(url + ' ' + label).lower()
    return sum(word in text for word in words)


def discover_additional(args):
    jobs = []
    cache = {}
    def links(page):
        if page not in cache:
            cache[page] = read_links(page)
        return cache[page]
    for cat, title, source, kind in (LATEST if args.new_only else ADDITIONAL):
        if kind == 'existing' and args.additional_only:
            directory = urlsplit(source).path.split('/')[-2]
            for d,stem,t in VOLUMES:
                if d == directory:
                    fallback = urljoin(CIRCUITS,d+'/'+stem+'.pdf')
                    try:
                        url = next((u for u,l in links(source) if filename(u).lower() == stem.lower()+'.pdf'),fallback)
                    except Exception:
                        url = fallback
                    jobs.append(('07_Electronics','Lessons in Electric Circuits - '+t,url,''))
            continue
        if kind in ('reference', 'existing') or (kind == 'zip' and not args.include_zip):
            continue
        if kind == 'direct':
            if 'gov.pl/attachment/7e0e1e44' in source: title = 'Poradnik bezpieczenstwa 2025 - PL'
            jobs.append((cat, title, source, ''))
            continue
        print(f'Resolving: {title}', flush=True)
        try:
            # Some publisher URLs are document endpoints even without a .pdf suffix.
            if kind == 'page' and pdf_candidate(source):
                jobs.append((cat,title,source,'')); continue
            queue = deque([(source, 0)])
            visited, candidates = set(), {}
            while queue and len(visited) < args.max_pages:
                page, depth = queue.popleft()
                if page in visited: continue
                visited.add(page)
                try:
                    found = links(page)
                except Exception:
                    if page == source: raise
                    continue
                for url, label in found:
                    if kind == 'zip':
                        if urlsplit(url).path.lower().endswith('.zip') or re.search(r'\bzip\b', label, re.I):
                            candidates.setdefault(url, label)
                        continue
                    if pdf_candidate(url,label):
                        # Avoid unrelated books from the shared Hesperian index.
                        if 'hesperian.org' in source and not re.search(r'no.?doctor|no.?dentist|wtnd|wtind|wtn[dD]|dentist', unquote(url+' '+label), re.I):
                            continue
                        candidates.setdefault(url,label)
                    elif depth < args.depth and same_site(source,url) and url not in visited:
                        # Bounded traversal of relevant publication/download links, not site-wide crawling.
                        if re.search(r'pdf|download|pobierz|technical.brief|guideline|handbook|metodyk|publication|/resource/|/record/', unquote(url+' '+label),re.I) and (kind == 'library' or book_matches(title,url,label) >= 1 or re.search(r'pdf|download|pobierz',label,re.I)):
                            queue.append((url,depth+1))
                if kind in ('page','zip') and candidates:
                    break
            if not candidates:
                raise ValueError('No matching document links found; open the source manually')
            if kind == 'page':
                # Prefer publication-specific matches and explicit PDF links. Retain all equally best matches.
                scored = [(book_matches(title,u,l), u,l) for u,l in candidates.items()]
                best = max(s[0] for s in scored)
                if best == 0 and len(scored) > 1:
                    raise ValueError('Multiple ambiguous PDF links; select manually')
                selected = [(u,l) for score,u,l in scored if score == best]
            else:
                selected = list(candidates.items())
            for i,(url,label) in enumerate(selected,1):
                name = title if len(selected) == 1 else title + ' - ' + (filename(url).removesuffix('.pdf') or label.strip() or str(i))
                # Number avoids collisions for library links ending in identical names.
                if len(selected) > 1: name = f'{title} - {i:03d} - {filename(url).removesuffix(".pdf") or label.strip()}'
                if 'victronenergy.pl/blog/' in source and len(selected)==1:
                    cat, name = '08_Energy_Storage', 'Wiring Unlimited - Victron'
                if kind == 'zip': name = 'ZIP: ' + name
                jobs.append((cat,name,url,''))
        except Exception as exc:
            jobs.append((cat,title,source,f'Link discovery: {exc}'))
    return jobs


def discover(args):
    jobs = [] if (args.additional_only or args.new_only) else discover_original(args)
    if not args.original_only:
        jobs += discover_additional(args)
    result = []
    seen = set()
    for job in jobs:
        # Do not suppress unresolved records with different titles.
        key = (job[2],job[1]) if job[3] else job[2]
        if key not in seen:
            seen.add(key); result.append(job)
    return result


def fetch_zip(url,dest,attempts):
    if dest.exists() and zipfile.is_zipfile(dest):
        return 'SKIP',url
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp = dest.with_suffix('.zip.part')
    for i in range(attempts):
        try:
            with request(url) as res,tmp.open('wb') as out:
                first=res.read(4)
                if first not in (b'PK\x03\x04', b'PK\x05\x06', b'PK\x07\x08'):
                    raise ValueError('Not a ZIP archive')
                out.write(first); shutil.copyfileobj(res,out,256*1024); out.flush()
                length=res.headers.get('Content-Length')
                if length and tmp.stat().st_size != int(length): raise IOError('Incomplete ZIP transfer')
                actual=res.geturl()
            if not zipfile.is_zipfile(tmp): raise ValueError('Invalid ZIP archive')
            tmp.replace(dest); return 'OK',actual
        except Exception:
            tmp.unlink(missing_ok=True)
            if i+1==attempts: raise
            time.sleep(2**i)


def write_sources(root,args):
    with (root/'additional_sources.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f); writer.writerow(['category','title','url','mode'])
        for cat,title,url,kind in ADDITIONAL:
            mode={'reference':'MANUAL_NON_PDF_OR_INDEX','existing':'ALREADY_IN_ORIGINAL','zip':'OPTIONAL_ZIP'}.get(kind,kind.upper())
            writer.writerow([cat,title,url,mode])

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=Path('SurvivalLLM/DIY_Engineering'))
    p.add_argument('--full-atl', action='store_true', help='Include all additional PDFs in the public ATL directory (several GB possible).')
    p.add_argument('--dry-run', action='store_true', help='Resolve and print links without downloading PDF files.')
    p.add_argument('--retries', type=int, default=3, help='Maximum attempts per PDF (default 3).')
    p.add_argument('--delay', type=float, default=1.0, help='Seconds between downloads (default 1).')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--additional-only', action='store_true', help='Only the sources in the new list, including its six circuit volumes.')
    mode.add_argument('--new-only', action='store_true', help='Only the five sources added in v2.1.')
    mode.add_argument('--original-only', action='store_true', help='Only the original DIY collection.')
    p.add_argument('--include-zip', action='store_true', help='Also download the Last Light ZIP archive, without extracting it.')
    p.add_argument('--max-pages', type=int, default=20, help='Maximum HTML pages per new source (default 20).')
    p.add_argument('--depth', type=int, default=1, help='Maximum relevant same-site link depth (default 1).')
    p.add_argument('--list-sources', action='store_true', help='Print all new source URLs without network access.')
    args = p.parse_args()
    if args.list_sources:
        for cat,title,url,kind in ADDITIONAL: print(f'{kind}\t{cat}\t{title}\t{url}')
        return 0
    if args.max_pages < 1 or args.depth < 0: p.error('max-pages must be >= 1 and depth >= 0')
    if args.retries < 1 or args.delay < 0:
        p.error('retries must be >= 1 and delay must be >= 0')
    print('Resolving source links...', flush=True)
    jobs = discover(args)
    print(f'{len(jobs)} documents scheduled.', flush=True)
    if args.dry_run:
        for cat,title,url,error in jobs:
            print(f'{cat}/{title}\t{url}\t{error}')
        return int(any(job[3] for job in jobs))
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if not args.original_only: write_sources(root,args)
    report = root / ('download_report_v2_1_new.csv' if args.new_only else 'download_report.csv')
    counts = {'OK':0,'SKIP':0,'ERROR':0}
    with report.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['status','category','title','path','source_url','final_url','bytes','sha256','error'])
        for n,(cat,title,url,error) in enumerate(jobs, 1):
            is_zip = title.startswith('ZIP: ')
            dest = root / cat / (safe_name(title.removeprefix('ZIP: '))+('.zip' if is_zip else '.pdf'))
            try:
                if error and not (pdf_ok(dest) if not is_zip else zipfile.is_zipfile(dest)):
                    raise RuntimeError(error)
                status,final_url = (fetch_zip if is_zip else fetch_pdf)(url,dest,args.retries)
                writer.writerow([status,cat,title,str(dest.relative_to(root)),url,final_url,dest.stat().st_size,sha256(dest),''])
                print(f'[{n}/{len(jobs)}] {status} {title} ({dest.stat().st_size/1048576:.1f} MiB)',flush=True)
            except Exception as e:
                status = 'ERROR'
                writer.writerow([status,cat,title,str(dest.relative_to(root)),url,'','','',str(e)])
                print(f'[{n}/{len(jobs)}] ERROR {title}: {e}',file=sys.stderr,flush=True)
            counts[status] += 1
            f.flush()
            if status != 'SKIP':
                time.sleep(args.delay)
    print(f'\n{counts}\nReport: {report}')
    return int(counts['ERROR'] > 0)

if __name__ == '__main__':
    sys.exit(main())
